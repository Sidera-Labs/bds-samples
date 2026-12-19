"""Beehive Dance Studio registration prototype: a small web app with no third-party packages.

Parent side (English and Spanish): registration with live class capacity and waitlists, signed waiver and
photo release, a simulated checkout, a private family page, and free-week requests.
Staff side (/app/admin): dashboard, rosters and attendance, waitlists, families, monthly billing, late fees.

TEST MODE ONLY: payments are simulated and entries from the website are deleted after 7 days.

Configuration (environment variables):
  BDS_SITE_DIR      folder of the built Sample 6 site (classes-data.js and page frame)   default /site/full
  BDS_DATA_DIR      writable folder for the SQLite database                              default /data
  BDS_ORIGINS       comma-separated origins allowed to POST (CSRF check)                 required
  BDS_ADMIN_USER    staff username                                                       default owner
  BDS_ADMIN_HASH    pbkdf2_sha256:<iterations>:<salt hex>:<hash hex> of the staff password (see hashpw.py)
  PORT              default 8081
"""
import collections
import csv
import datetime as dt
import hashlib
import hmac
import http.cookies
import io
import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import store as S   # noqa: E402
import views as V   # noqa: E402
from seed import seed   # noqa: E402

SITE = os.environ.get('BDS_SITE_DIR', '/site/full')
DATA = os.environ.get('BDS_DATA_DIR', '/data')
ORIGINS = {o.strip().rstrip('/') for o in os.environ.get('BDS_ORIGINS', '').split(',') if o.strip()}
ADMIN_USER = os.environ.get('BDS_ADMIN_USER', 'owner')
ADMIN_HASH = os.environ.get('BDS_ADMIN_HASH', '')
PORT = int(os.environ.get('PORT', '8081'))
MAX_BODY = 32 * 1024
COOKIE = 'bds_staff'

CAT = S.Catalogue(SITE)
DB = S.Store(os.path.join(DATA, 'registrations.db'), CAT)
SHELL = V.Shell(SITE)
ADMIN_CSS = open(os.path.join(HERE, 'static', 'admin.css'), 'rb').read()


# ---------------------------------------------------------------- helpers
def check_password(user, pw):
    """Constant-time check against the PBKDF2 hash from the environment. Always does the hashing work."""
    try:
        algo, iters, salt, want = ADMIN_HASH.split(':')
        assert algo == 'pbkdf2_sha256'
        got = hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), int(iters)).hex()
    except Exception:
        hashlib.pbkdf2_hmac('sha256', pw.encode(), b'x' * 16, 200000)
        return False
    return hmac.compare_digest(user.encode(), ADMIN_USER.encode()) & hmac.compare_digest(got, want)


class Limiter:
    """Sliding-window rate limits per client and bucket (in memory)."""

    def __init__(self):
        self.hits = collections.defaultdict(collections.deque)
        self.lock = threading.Lock()

    def ok(self, key, limit, window):
        t = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < t - window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(t)
            if len(self.hits) > 20000:
                self.hits.clear()
            return True


LIMIT = Limiter()
CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
EMAIL = re.compile(r'^[^@\s<>"]{1,64}@[A-Za-z0-9.-]{1,180}\.[A-Za-z]{2,24}$')


def clean(v, n):
    return CTRL.sub('', (v or '').strip())[:n]


MSG = {
    'en': {'parent': 'Enter the parent or guardian’s name.', 'email': 'Enter a valid email address.', 'phone': 'Enter a phone number.',
           'emer': 'Enter an emergency contact.', 'emerphone': 'Enter the emergency contact’s phone number.', 'dancer': 'Enter the dancer’s name.',
           'dob': 'Enter the dancer’s date of birth.', 'age': 'Our classes are for ages 2 to 18.', 'cls': 'Choose at least one class (up to 8).',
           'badcls': 'One of the classes you chose doesn’t fit your dancer’s age. Please choose again.', 'agree': 'Please accept the tuition & policies.',
           'waiver': 'Please accept the liability waiver.', 'photo': 'Choose a photo & video option.', 'sign': 'Type your full name to sign.'},
    'es': {'parent': 'Escriba el nombre del padre, madre o tutor.', 'email': 'Escriba un correo electrónico válido.', 'phone': 'Escriba un número de teléfono.',
           'emer': 'Escriba un contacto de emergencia.', 'emerphone': 'Escriba el teléfono del contacto de emergencia.', 'dancer': 'Escriba el nombre del bailarín.',
           'dob': 'Escriba la fecha de nacimiento del bailarín.', 'age': 'Nuestras clases son para edades de 2 a 18 años.', 'cls': 'Elija al menos una clase (hasta 8).',
           'badcls': 'Una de las clases que eligió no es para la edad de su bailarín. Por favor elija de nuevo.', 'agree': 'Por favor acepte la matrícula y las políticas.',
           'waiver': 'Por favor acepte la exención de responsabilidad.', 'photo': 'Elija una opción de fotos y video.', 'sign': 'Escriba su nombre completo para firmar.'},
}


def _phone_ok(p):
    return 7 <= len(re.sub(r'\D', '', p)) <= 15


def _classes(form, age, errs, m):
    try:
        ids = sorted({int(x) for x in form.get('cls', [])})
    except ValueError:
        ids = []
    if not 1 <= len(ids) <= 8:
        errs.append(m['cls'])
        return []
    for i in ids:
        c = CAT.get(i)
        if not c or (age is not None and not CAT.fits(c, age)):
            errs.append(m['badcls'])
            return []
    return ids


def validate_registration(form, lang):
    m = MSG[lang]
    g = lambda k, n=120: clean((form.get(k) or [''])[0], n)
    f = {k: g(k) for k in ('parent', 'email', 'phone', 'emer', 'emerphone', 'dancer', 'sign')}
    f['medical'] = g('medical', 600)
    f['photo'] = g('photo', 10)
    errs = []
    for k in ('parent', 'emer', 'dancer', 'sign'):
        if len(f[k]) < 2:
            errs.append(m[k])
    if not EMAIL.match(f['email']):
        errs.append(m['email'])
    for k in ('phone', 'emerphone'):
        if not _phone_ok(f[k]):
            errs.append(m[k])
    age = None
    try:
        dob = dt.date.fromisoformat(g('dob', 10))
        age = S.age_on(dob)
        f['dob'] = dob.isoformat()
        if not 2 <= age <= 18:
            errs.append(m['age'])
            age = None
    except ValueError:
        errs.append(m['dob'])
    f['classes'] = _classes(form, age, errs, m)
    if g('agree', 5) != 'on':
        errs.append(m['agree'])
    if g('waiver', 5) != 'on':
        errs.append(m['waiver'])
    if f['photo'] not in S.PHOTO_CHOICES:
        errs.append(m['photo'])
    return f, errs


def validate_trial(form, lang):
    m = MSG[lang]
    g = lambda k, n=120: clean((form.get(k) or [''])[0], n)
    f = {'parent': g('parent'), 'email': g('email'), 'phone': g('phone', 30), 'dancer': g('dancer'), 'notes': g('notes', 600), 'week': g('week', 10)}
    errs = []
    if len(f['parent']) < 2:
        errs.append(m['parent'])
    if not EMAIL.match(f['email']):
        errs.append(m['email'])
    if f['phone'] and not _phone_ok(f['phone']):
        errs.append(m['phone'])
    if len(f['dancer']) < 2:
        errs.append(m['dancer'])
    try:
        f['age'] = int(g('age', 3))
        assert 2 <= f['age'] <= 18
    except (ValueError, AssertionError):
        f['age'] = None
        errs.append(m['age'])
    if f['week']:
        try:
            dt.date.fromisoformat(f['week'])
        except ValueError:
            f['week'] = ''
    f['classes'] = _classes(form, f['age'], errs, m)
    return f, errs


def csv_bytes(rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    for r in rows:
        # neutralise spreadsheet formulas (CSV injection)
        w.writerow([("'" + str(v)) if str(v)[:1] in ('=', '+', '-', '@', '\t', '\r') else v for v in r])
    return buf.getvalue().encode('utf-8-sig')


# ---------------------------------------------------------------- request handler
class Handler(BaseHTTPRequestHandler):
    server_version = 'bds'
    sys_version = ''
    timeout = 20

    # ----- plumbing
    def log_message(self, fmt, *args):      # no client data in logs (paths can hold private tokens)
        pass

    def client(self):
        return self.headers.get('X-Real-Ip') or self.client_address[0]

    def send(self, code, body=b'', ctype='text/html; charset=utf-8', headers=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.send_header('Referrer-Policy', 'same-origin')
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def redirect(self, to, headers=None):
        h = {'Location': to}
        h.update(headers or {})
        self.send(303, b'', headers=h)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n > MAX_BODY:
            raise ValueError('too large')
        if not (self.headers.get('Content-Type') or '').startswith('application/x-www-form-urlencoded'):
            raise ValueError('bad type')
        return urllib.parse.parse_qs(self.rfile.read(n).decode('utf-8', 'replace'), keep_blank_values=True, max_num_fields=200)

    def same_origin(self):
        o = self.headers.get('Origin')
        if o:
            return o.rstrip('/') in ORIGINS
        ref = self.headers.get('Referer') or ''
        return any(ref.startswith(x + '/') for x in ORIGINS)

    def cookie(self):
        c = http.cookies.SimpleCookie()
        try:
            c.load(self.headers.get('Cookie') or '')
        except http.cookies.CookieError:
            return None
        return c[COOKIE].value if COOKIE in c else None

    def staff(self):
        return DB.session(self.cookie())

    # ----- dispatch
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self.route('GET')

    def do_POST(self):
        self.route('POST')

    def route(self, method):
        try:
            u = urllib.parse.urlsplit(self.path)
            path = u.path.rstrip('/') or '/'
            q = urllib.parse.parse_qs(u.query)
            if not path.startswith('/app'):
                return self.send(404, 'Not found', 'text/plain')
            if method == 'POST':
                if not self.same_origin():
                    return self.send(403, 'Forbidden', 'text/plain')
                if not LIMIT.ok(('post', self.client()), 60, 600):
                    return self.send(429, 'Too many requests. Please wait a few minutes.', 'text/plain', {'Retry-After': '600'})
            if path.startswith('/app/admin'):
                return self.admin_route(method, path, q)
            return self.parent_route(method, path, q)
        except ValueError:
            return self.send(400, 'Bad request', 'text/plain')
        except Exception:
            traceback.print_exc()
            return self.send(500, 'Something went wrong. Please call (480) 543-8759.', 'text/plain')

    # ----- parent pages
    def parent_route(self, method, path, q):
        if path == '/app/static/admin.css' and method == 'GET':
            return self.send(200, ADMIN_CSS, 'text/css; charset=utf-8', {'Cache-Control': 'max-age=3600'})
        if path == '/app/api/availability' and method == 'GET':
            return self.send(200, json.dumps(DB.availability()), 'application/json')
        if path == '/app/health':
            return self.send(200, 'ok', 'text/plain')
        m = re.fullmatch(r'/app/(en|es)/(register|trial|pay|done|family)(?:/([A-Za-z0-9_-]{20,64}))?', path)
        if not m:
            return self.send(404, SHELL.render('en', 'Not found', V.not_found_page('en'), '/es/'))
        lang, what, token = m.groups()
        olang = 'es' if lang == 'en' else 'en'
        site_page = {'register': 'register-online.html', 'trial': 'free-week.html'}

        def other(p):
            # register/trial only accept POST, so their result pages switch language to the site form instead
            if what in site_page and not token:
                return ('/es/' if olang == 'es' else '/') + site_page[what]
            return p.replace('/app/%s/' % lang, '/app/%s/' % olang, 1)
        page = lambda title, body, code=200: self.send(code, SHELL.render(lang, title, body, other(path)))

        if what == 'register' and method == 'POST' and not token:
            if not LIMIT.ok(('register', self.client()), 12, 3600):
                return self.send(429, 'Too many registrations from this connection. Please call (480) 543-8759.', 'text/plain')
            f, errs = validate_registration(self.body(), lang)
            if errs:
                return page(V.T[lang]['err_h'], V.error_page(lang, errs), 422)
            ftoken, itoken, placed = DB.register(f, lang)
            return self.redirect('/app/%s/pay/%s' % (lang, itoken))
        if what == 'trial' and method == 'POST' and not token:
            if not LIMIT.ok(('trial', self.client()), 12, 3600):
                return self.send(429, 'Too many requests from this connection. Please call (480) 543-8759.', 'text/plain')
            f, errs = validate_trial(self.body(), lang)
            if errs:
                return page(V.T[lang]['err_h'], V.error_page(lang, errs), 422)
            DB.add_trial(f, lang)
            return page(V.T[lang]['trial_h'], V.trial_page(CAT, lang, f))
        if what == 'pay' and token:
            inv, lines = DB.invoice_by_token(token)
            if not inv:
                return page(V.T[lang]['nf_h'], V.not_found_page(lang), 404)
            if method == 'POST':
                form = self.body()
                ok = (form.get('result') or [''])[0] == 'ok'
                ftoken = DB.settle(token, ok, autopay=(form.get('autopay') or [''])[0] == '1')
                if not ok:
                    return self.redirect('/app/%s/pay/%s?declined=1' % (lang, token))
                return self.redirect('/app/%s/%s/%s' % (lang, 'done' if inv['kind'] == 'registration' else 'family', ftoken))
            fam = DB.family_by_id(inv['family_id'])
            return page(V.T[lang]['pay_h'], V.pay_page(CAT, lang, inv, lines, fam, declined='declined' in q))
        if what in ('done', 'family') and token and method == 'GET':
            fam = DB.family_by_token(token)
            if not fam:
                return page(V.T[lang]['nf_h'], V.not_found_page(lang), 404)
            if what == 'done':
                return page(V.T[lang]['done_h'], V.done_page(CAT, lang, fam))
            return page(V.T[lang]['fam_h'], V.family_page(CAT, lang, fam))
        return self.send(405 if method == 'POST' else 404, 'Not found', 'text/plain')

    # ----- staff pages
    def admin_route(self, method, path, q):
        if path == '/app/admin/login':
            if method == 'GET':
                return self.send(200, V.login_page())
            form = self.body()
            if not LIMIT.ok(('login', self.client()), 8, 900):
                return self.send(429, V.login_page('Too many tries. Wait 15 minutes and try again.'))
            user = clean((form.get('user') or [''])[0], 40)
            if not check_password(user, (form.get('password') or [''])[0][:200]):
                time.sleep(0.5)
                return self.send(401, V.login_page('That username and password don’t match.'))
            token = DB.new_session(user)
            with DB.db() as c:
                DB.log(c, user, 'sign in')
            secure = '; Secure' if any(o.startswith('https://') for o in ORIGINS) else ''
            return self.redirect('/app/admin', {'Set-Cookie': '%s=%s; Path=/app; HttpOnly; SameSite=Strict; Max-Age=28800%s' % (COOKIE, token, secure)})

        sess = self.staff()
        if not sess:
            if method == 'GET':
                return self.redirect('/app/admin/login')
            return self.send(403, 'Please sign in again.', 'text/plain')
        csrf, user = sess['csrf'], sess['user']
        if method == 'POST':
            form = self.body()
            if not hmac.compare_digest((form.get('csrf') or [''])[0], csrf):
                return self.send(403, 'This form expired. Go back, reload the page and try again.', 'text/plain')
            return self.admin_post(path, form, user)

        flash = V.flash({'reset': 'Demo data reset.', 'att': 'Attendance saved.', 'promoted': 'Moved into the class.', 'full': 'The class is full.',
                         'dropped': 'Removed.', 'paid': 'Marked as paid.'}.get((q.get('m') or [''])[0], ''),
                        (q.get('m') or [''])[0] != 'full')
        if path == '/app/admin':
            return self.send(200, V.dashboard(DB.dashboard(), csrf, user, flash))
        if path == '/app/admin/classes':
            return self.send(200, V.classes_page(CAT, DB.counts(), csrf, user))
        m = re.fullmatch(r'/app/admin/class/(\d+)', path)
        if m and CAT.get(int(m.group(1))):
            c = CAT.get(int(m.group(1)))
            day = (q.get('day') or [''])[0]
            try:
                day = dt.date.fromisoformat(day).isoformat()
            except ValueError:
                day = self.next_class_day(c).isoformat()
            enrolled, waiting = DB.roster(c['id'])
            return self.send(200, V.roster_page(CAT, c, enrolled, waiting, day, DB.attendance(c['id'], day), csrf, user, flash))
        if path == '/app/admin/families':
            return self.send(200, V.families_page(DB.families(), csrf, user))
        m = re.fullmatch(r'/app/admin/family/(\d+)', path)
        if m:
            fam = DB.family_by_id(int(m.group(1)))
            if fam:
                return self.send(200, V.family_admin_page(CAT, fam, csrf, user))
        if path == '/app/admin/billing':
            period = (q.get('period') or [''])[0]
            if not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', period):
                period = S.now().strftime('%Y-%m')
            msg = {'run': 'Tuition created.', 'late': 'Late fees added.', 'paid': 'Marked as paid.'}.get((q.get('m') or [''])[0], '')
            extra = (q.get('n') or [''])[0]
            return self.send(200, V.billing_page(period, DB.invoices(period), csrf, user, V.flash((msg + ' ' + extra).strip())))
        if path == '/app/admin/trials':
            return self.send(200, V.trials_page(CAT, DB.trials(), csrf, user))
        if path == '/app/admin/settings':
            return self.send(200, V.settings_page(csrf, user))
        if path == '/app/admin/export/families.csv':
            rows = [['Number', 'Parent', 'Email', 'Phone', 'Emergency contact', 'Emergency phone', 'Language', 'Autopay', 'Owes']]
            rows += [[V.reg_no(r['id']), r['parent'], r['email'], r['phone'], r['emer'], r['emerphone'], r['lang'], 'yes' if r['autopay'] else 'no', S.money(r['owed'])] for r in DB.families()]
            with DB.db() as c:
                DB.log(c, user, 'export', 'families.csv')
            return self.send(200, csv_bytes(rows), 'text/csv; charset=utf-8', {'Content-Disposition': 'attachment; filename="families.csv"'})
        m = re.fullmatch(r'/app/admin/export/class-(\d+)\.csv', path)
        if m and CAT.get(int(m.group(1))):
            c = CAT.get(int(m.group(1)))
            enrolled, waiting = DB.roster(c['id'])
            rows = [['Status', 'Dancer', 'Born', 'Medical', 'Photos', 'Parent', 'Phone', 'Emergency contact', 'Emergency phone']]
            rows += [[r['status'], r['name'], r['dob'], r['medical'], r['photo'], r['parent'], r['phone'], r['emer'], r['emerphone']] for r in enrolled + waiting]
            with DB.db() as cx:
                DB.log(cx, user, 'export', 'class %d roster' % c['id'])
            return self.send(200, csv_bytes(rows), 'text/csv; charset=utf-8', {'Content-Disposition': 'attachment; filename="class-%d.csv"' % c['id']})
        return self.send(404, V.admin('Not found', '<h1>Not found</h1>', path, csrf, user))

    def admin_post(self, path, form, user):
        g = lambda k: (form.get(k) or [''])[0]
        if path == '/app/admin/logout':
            DB.end_session(self.cookie() or '')
            return self.redirect('/app/admin/login', {'Set-Cookie': '%s=; Path=/app; Max-Age=0; HttpOnly; SameSite=Strict' % COOKIE})
        if path == '/app/admin/reset' and g('confirm') == 'yes':
            DB.reset(user)
            seed(DB)
            return self.redirect('/app/admin?m=reset')
        m = re.fullmatch(r'/app/admin/class/(\d+)/(attendance|promote|drop)', path)
        if m and CAT.get(int(m.group(1))):
            cid, act = int(m.group(1)), m.group(2)
            if act == 'attendance':
                day = dt.date.fromisoformat(g('day')).isoformat()
                ids = {int(x) for x in form.get('present', []) if x.isdigit()}
                DB.save_attendance(cid, day, ids, user)
                return self.redirect('/app/admin/class/%d?day=%s&m=att' % (cid, day))
            did = int(g('dancer'))
            if act == 'promote':
                return self.redirect('/app/admin/class/%d?m=%s' % (cid, 'promoted' if DB.promote(cid, did, user) else 'full'))
            DB.drop(cid, did, user)
            return self.redirect('/app/admin/class/%d?m=dropped' % cid)
        if path in ('/app/admin/billing/run', '/app/admin/billing/late'):
            period = g('period')
            if not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', period):
                raise ValueError
            if path.endswith('run'):
                made, charged = DB.run_billing(period, user)
                note = '%d invoices, %d paid by autopay.' % (made, charged)
                return self.redirect('/app/admin/billing?period=%s&m=run&n=%s' % (period, urllib.parse.quote(note)))
            n = DB.apply_late_fees(period, user)
            return self.redirect('/app/admin/billing?period=%s&m=late&n=%s' % (period, urllib.parse.quote('%d invoices.' % n)))
        m = re.fullmatch(r'/app/admin/invoice/(\d+)/paid', path)
        if m:
            DB.mark_paid(int(m.group(1)), g('method'), user)
            back = g('back')
            if not re.fullmatch(r'/app/admin/(family/\d+|billing\?period=20\d\d-\d\d)', back):
                back = '/app/admin/billing'
            return self.redirect(back + ('&' if '?' in back else '?') + 'm=paid')
        m = re.fullmatch(r'/app/admin/trial/(\d+)', path)
        if m:
            DB.trial_status(int(m.group(1)), g('status'), user)
            return self.redirect('/app/admin/trials')
        return self.send(404, 'Not found', 'text/plain')

    @staticmethod
    def next_class_day(c):
        want = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'].index(c['day'])
        d = dt.date.today()
        return d + dt.timedelta(days=(want - d.weekday()) % 7)


def housekeeping():
    while True:
        try:
            DB.purge_old()
        except Exception:
            traceback.print_exc()
        time.sleep(3600)


def main():
    if not ORIGINS:
        sys.exit('BDS_ORIGINS must be set (the site origin, e.g. https://bds-full.example)')
    if not ADMIN_HASH:
        print('warning: BDS_ADMIN_HASH is not set; staff sign-in is disabled', file=sys.stderr)
    seed(DB)
    threading.Thread(target=housekeeping, daemon=True).start()
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    srv.daemon_threads = True
    print('registration prototype listening on %d' % PORT, file=sys.stderr)
    srv.serve_forever()


if __name__ == '__main__':
    main()
