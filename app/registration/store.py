"""Data layer for the Beehive registration prototype (SQLite, standard library only).

Everything that touches the database lives here: schema, class catalogue, capacity and
waitlists, tuition, invoices, attendance, the test-data purge and the audit log.
All queries use parameters; nothing is formatted into SQL.
"""
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading

# ---------------------------------------------------------------- settings
TUITION = {1: 4000, 2: 7500, 3: 10500, 4: 13500}   # cents per dancer per month, from the tuition page
EXTRA_CLASS = 3000        # 5+ classes: PLACEHOLDER rate (the studio hasn't published one)
REG_FEE = 4000            # annual registration fee per family
LATE_FEE = 1500           # added to unpaid monthly invoices after the 10th
DEFAULT_CAPACITY = 14
SMALL_CAPACITY = 10       # Princess Combo (ages 2-4) and classes already marked full
TEST_DATA_DAYS = 7        # test-mode entries are deleted after this many days

WAIVER_TEXT = (
    "Tuition & policies: Tuition is due on the 1st of each month; a $15 late fee is added after the 10th. "
    "Classes run June-May and tuition isn't prorated for holiday closures; missed classes can be made up in "
    "another class of the right age and level. To withdraw, turn in a withdrawal form 7 days before the 1st "
    "of the next month. Liability waiver: Dance is physical activity and carries a risk of injury. I agree "
    "that Beehive Dance Studio is not responsible for injury on the premises or at any sponsored event, and "
    "that I am responsible for my child's behavior and supervision when they are not in class."
)
WAIVER_VERSION = hashlib.sha256(WAIVER_TEXT.encode()).hexdigest()[:12]
PHOTO_CHOICES = ('yes', 'group', 'no')

_lock = threading.RLock()


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t=None):
    return (t or now()).isoformat()


def money(cents):
    d, c = divmod(int(cents), 100)
    return '${:,}.{:02d}'.format(d, c)


def tuition_for(n):
    """Monthly tuition in cents for a dancer taking n enrolled classes."""
    if n <= 0:
        return 0
    if n in TUITION:
        return TUITION[n]
    return TUITION[4] + (n - 4) * EXTRA_CLASS


# ---------------------------------------------------------------- classes (read from the website)
class Catalogue:
    """The 45 weekly classes, read from the site's classes-data.js so the site and app share one list."""

    def __init__(self, site_dir):
        raw = open(os.path.join(site_dir, 'classes-data.js'), encoding='utf-8').read()
        m = re.search(r'window\.BDS_CLASSES\s*=\s*(\[.*\])\s*;?\s*$', raw, re.S)
        self.classes = json.loads(m.group(1))
        self.by_id = {c['id']: c for c in self.classes}
        for c in self.classes:
            name = c['en']['name'].lower()
            # placeholders until the owners set real sizes; classes the schedule shows as full get a smaller size
            c['capacity'] = SMALL_CAPACITY if ('princess' in name or c['wait']) else DEFAULT_CAPACITY

    def get(self, cid):
        return self.by_id.get(cid)

    @staticmethod
    def fits(c, age):
        if c['team']:
            return False
        if c['min'] is None:          # level classes: the teacher places the dancer
            return age >= 5
        return c['min'] <= age <= c['max']

    def label(self, c, lang='en'):
        days = DAYS[lang]
        return '%s %s\u2013%s \u00b7 %s (%s)' % (days[c['day']], c['start'], c['end'], c[lang]['name'], c[lang]['studio'])


DAYS = {
    'en': {'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday', 'thu': 'Thursday', 'fri': 'Friday', 'sat': 'Saturday'},
    'es': {'mon': 'Lunes', 'tue': 'Martes', 'wed': 'Miércoles', 'thu': 'Jueves', 'fri': 'Viernes', 'sat': 'Sábado'},
}


def age_on(dob, today=None):
    today = today or dt.date.today()
    a = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        a -= 1
    return a


# ---------------------------------------------------------------- database
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS families(
  id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, parent TEXT NOT NULL, email TEXT NOT NULL,
  phone TEXT NOT NULL, emer TEXT NOT NULL, emerphone TEXT NOT NULL, lang TEXT NOT NULL DEFAULT 'en',
  autopay INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, seed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS dancers(
  id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
  name TEXT NOT NULL, dob TEXT NOT NULL, medical TEXT NOT NULL DEFAULT '', photo TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS enrollments(
  id INTEGER PRIMARY KEY, dancer_id INTEGER NOT NULL REFERENCES dancers(id) ON DELETE CASCADE,
  class_id INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('enrolled','waitlist')), created TEXT NOT NULL,
  UNIQUE(dancer_id, class_id));
CREATE TABLE IF NOT EXISTS waivers(
  id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
  dancer_id INTEGER NOT NULL REFERENCES dancers(id) ON DELETE CASCADE, version TEXT NOT NULL,
  policies INTEGER NOT NULL, waiver INTEGER NOT NULL, photo TEXT NOT NULL, signature TEXT NOT NULL, signed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices(
  id INTEGER PRIMARY KEY, family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
  token TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, period TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('open','paid','failed')), late_fee INTEGER NOT NULL DEFAULT 0,
  created TEXT NOT NULL, paid_at TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS invoice_lines(
  id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
  description TEXT NOT NULL, amount INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS attendance(
  class_id INTEGER NOT NULL, dancer_id INTEGER NOT NULL REFERENCES dancers(id) ON DELETE CASCADE,
  day TEXT NOT NULL, present INTEGER NOT NULL, PRIMARY KEY(class_id, dancer_id, day));
CREATE TABLE IF NOT EXISTS trials(
  id INTEGER PRIMARY KEY, parent TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '',
  dancer TEXT NOT NULL, age INTEGER NOT NULL, week TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
  classes TEXT NOT NULL, lang TEXT NOT NULL, created TEXT NOT NULL, seed INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'new');
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, csrf TEXT NOT NULL, user TEXT NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
"""


class Store:
    def __init__(self, path, catalogue):
        self.path = path
        self.cat = catalogue
        with self.db() as c:
            c.executescript(SCHEMA)

    def db(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        return _Conn(c)

    # ------------------------------------------------ audit
    def log(self, c, actor, action, detail=''):
        c.execute('INSERT INTO audit(at,actor,action,detail) VALUES(?,?,?,?)', (iso(), actor, action, detail[:500]))

    # ------------------------------------------------ availability
    def counts(self, c=None):
        """{class_id: (enrolled, waitlist)} for every class."""
        own = c is None
        c = c or self.db()
        try:
            out = {cl['id']: [0, 0] for cl in self.cat.classes}
            for r in c.execute("SELECT class_id, status, COUNT(*) n FROM enrollments GROUP BY class_id, status"):
                if r['class_id'] in out:
                    out[r['class_id']][0 if r['status'] == 'enrolled' else 1] = r['n']
            return out
        finally:
            if own:
                c.close()

    def availability(self):
        out = {}
        for cid, (n, w) in self.counts().items():
            cap = self.cat.get(cid)['capacity']
            out[cid] = {'capacity': cap, 'enrolled': n, 'waitlist': w, 'left': max(cap - n, 0)}
        return out

    # ------------------------------------------------ registration
    def register(self, f, lang, actor='parent'):
        """f: validated dict. Returns (family_token, invoice_token, [(class, status)]).
        Capacity is checked inside one write transaction so two parents can't take the last spot."""
        with _lock, self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                t = iso()
                ftoken = secrets.token_urlsafe(24)
                fid = c.execute('INSERT INTO families(token,parent,email,phone,emer,emerphone,lang,created) VALUES(?,?,?,?,?,?,?,?)',
                                (ftoken, f['parent'], f['email'], f['phone'], f['emer'], f['emerphone'], lang, t)).lastrowid
                did = c.execute('INSERT INTO dancers(family_id,name,dob,medical,photo,created) VALUES(?,?,?,?,?,?)',
                                (fid, f['dancer'], f['dob'], f['medical'], f['photo'], t)).lastrowid
                counts = self.counts(c)
                placed = []
                for cid in f['classes']:
                    cl = self.cat.get(cid)
                    status = 'enrolled' if counts[cid][0] < cl['capacity'] else 'waitlist'
                    c.execute('INSERT INTO enrollments(dancer_id,class_id,status,created) VALUES(?,?,?,?)', (did, cid, status, t))
                    placed.append((cl, status))
                c.execute('INSERT INTO waivers(family_id,dancer_id,version,policies,waiver,photo,signature,signed_at) VALUES(?,?,?,?,?,?,?,?)',
                          (fid, did, WAIVER_VERSION, 1, 1, f['photo'], f['sign'], t))
                n = sum(1 for _, s in placed if s == 'enrolled')
                lines = [('Annual registration fee (per family)', REG_FEE)]
                if n:
                    lines.append(('First month tuition: %s, %d class%s/week' % (f['dancer'], n, '' if n == 1 else 'es'), tuition_for(n)))
                itoken = self._invoice(c, fid, 'registration', now().strftime('%Y-%m'), lines)
                self.log(c, actor, 'register', 'family %d, dancer %d, %d enrolled, %d waitlisted' % (fid, did, n, len(placed) - n))
                c.execute('COMMIT')
            except Exception:
                c.execute('ROLLBACK')
                raise
        return ftoken, itoken, placed

    def _invoice(self, c, fid, kind, period, lines):
        token = secrets.token_urlsafe(24)
        iid = c.execute('INSERT INTO invoices(family_id,token,kind,period,status,created) VALUES(?,?,?,?,?,?)',
                        (fid, token, kind, period, 'open', iso())).lastrowid
        for d, a in lines:
            c.execute('INSERT INTO invoice_lines(invoice_id,description,amount) VALUES(?,?,?)', (iid, d, a))
        return token

    # ------------------------------------------------ payments (test mode)
    def invoice_by_token(self, token):
        with self.db() as c:
            inv = c.execute('SELECT * FROM invoices WHERE token=?', (token,)).fetchone()
            if not inv:
                return None, []
            lines = c.execute('SELECT * FROM invoice_lines WHERE invoice_id=? ORDER BY id', (inv['id'],)).fetchall()
            return inv, lines

    def invoice_total(self, c, iid):
        return c.execute('SELECT COALESCE(SUM(amount),0) FROM invoice_lines WHERE invoice_id=?', (iid,)).fetchone()[0]

    def settle(self, token, ok, autopay=None, method='test card', actor='parent'):
        """Record the result of a (simulated) payment. Returns the family token."""
        with _lock, self.db() as c:
            inv = c.execute('SELECT * FROM invoices WHERE token=?', (token,)).fetchone()
            if not inv:
                return None
            fam = c.execute('SELECT * FROM families WHERE id=?', (inv['family_id'],)).fetchone()
            if inv['status'] != 'paid':
                if ok:
                    c.execute("UPDATE invoices SET status='paid', paid_at=?, method=? WHERE id=?", (iso(), method, inv['id']))
                else:
                    c.execute("UPDATE invoices SET status='failed' WHERE id=?", (inv['id'],))
                self.log(c, actor, 'payment ' + ('ok' if ok else 'declined'), 'invoice %d %s' % (inv['id'], money(self.invoice_total(c, inv['id']))))
            if autopay is not None and ok:
                c.execute('UPDATE families SET autopay=? WHERE id=?', (1 if autopay else 0, fam['id']))
            return fam['token']

    # ------------------------------------------------ family portal
    def family_by_token(self, token):
        with self.db() as c:
            return self._family(c, c.execute('SELECT * FROM families WHERE token=?', (token,)).fetchone())

    def family_by_id(self, fid):
        with self.db() as c:
            return self._family(c, c.execute('SELECT * FROM families WHERE id=?', (fid,)).fetchone())

    def _family(self, c, fam):
        if not fam:
            return None
        dancers = []
        for d in c.execute('SELECT * FROM dancers WHERE family_id=? ORDER BY id', (fam['id'],)):
            ens = c.execute('SELECT * FROM enrollments WHERE dancer_id=? ORDER BY class_id', (d['id'],)).fetchall()
            w = c.execute('SELECT * FROM waivers WHERE dancer_id=? ORDER BY id DESC', (d['id'],)).fetchone()
            dancers.append({'row': d, 'enrollments': ens, 'waiver': w})
        invoices = []
        for i in c.execute('SELECT * FROM invoices WHERE family_id=? ORDER BY id DESC', (fam['id'],)):
            invoices.append({'row': i, 'lines': c.execute('SELECT * FROM invoice_lines WHERE invoice_id=? ORDER BY id', (i['id'],)).fetchall(),
                             'total': self.invoice_total(c, i['id'])})
        return {'row': fam, 'dancers': dancers, 'invoices': invoices,
                'balance': sum(i['total'] for i in invoices if i['row']['status'] != 'paid')}

    # ------------------------------------------------ trials
    def add_trial(self, f, lang):
        with _lock, self.db() as c:
            tid = c.execute('INSERT INTO trials(parent,email,phone,dancer,age,week,notes,classes,lang,created) VALUES(?,?,?,?,?,?,?,?,?,?)',
                            (f['parent'], f['email'], f['phone'], f['dancer'], f['age'], f['week'], f['notes'],
                             json.dumps(f['classes']), lang, iso())).lastrowid
            self.log(c, 'parent', 'free week request', 'trial %d' % tid)
            return tid

    def trials(self):
        with self.db() as c:
            return c.execute('SELECT * FROM trials ORDER BY id DESC').fetchall()

    def trial_status(self, tid, status, actor):
        if status not in ('new', 'contacted', 'booked', 'registered', 'closed'):
            return
        with _lock, self.db() as c:
            c.execute('UPDATE trials SET status=? WHERE id=?', (status, tid))
            self.log(c, actor, 'trial status', 'trial %d -> %s' % (tid, status))

    # ------------------------------------------------ staff views
    def dashboard(self):
        with self.db() as c:
            q = lambda s, *a: c.execute(s, a).fetchone()[0]
            open_cents = q("SELECT COALESCE(SUM(l.amount),0) FROM invoice_lines l JOIN invoices i ON i.id=l.invoice_id WHERE i.status!='paid'")
            return {
                'families': q('SELECT COUNT(*) FROM families'),
                'dancers': q('SELECT COUNT(*) FROM dancers'),
                'enrolled': q("SELECT COUNT(*) FROM enrollments WHERE status='enrolled'"),
                'waitlist': q("SELECT COUNT(*) FROM enrollments WHERE status='waitlist'"),
                'trials_new': q("SELECT COUNT(*) FROM trials WHERE status='new'"),
                'open': open_cents,
                'autopay': q('SELECT COUNT(*) FROM families WHERE autopay=1'),
                'recent': c.execute('SELECT f.*, (SELECT COUNT(*) FROM dancers d WHERE d.family_id=f.id) nd FROM families f ORDER BY f.id DESC LIMIT 8').fetchall(),
                'audit': c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 12').fetchall(),
            }

    def families(self):
        with self.db() as c:
            rows = c.execute('''SELECT f.*, (SELECT COUNT(*) FROM dancers d WHERE d.family_id=f.id) nd,
              (SELECT COALESCE(SUM(l.amount),0) FROM invoice_lines l JOIN invoices i ON i.id=l.invoice_id
               WHERE i.family_id=f.id AND i.status!='paid') owed FROM families f ORDER BY f.parent''').fetchall()
            return rows

    def roster(self, cid):
        with self.db() as c:
            rows = c.execute('''SELECT e.status, e.created, d.id dancer_id, d.name, d.dob, d.medical, d.photo,
                f.id family_id, f.parent, f.phone, f.emer, f.emerphone FROM enrollments e JOIN dancers d ON d.id=e.dancer_id
                JOIN families f ON f.id=d.family_id WHERE e.class_id=? ORDER BY e.status, e.created, e.id''', (cid,)).fetchall()
            return [r for r in rows if r['status'] == 'enrolled'], [r for r in rows if r['status'] == 'waitlist']

    def attendance(self, cid, day):
        with self.db() as c:
            return {r['dancer_id']: r['present'] for r in c.execute('SELECT dancer_id, present FROM attendance WHERE class_id=? AND day=?', (cid, day))}

    def save_attendance(self, cid, day, present_ids, actor):
        enrolled, _ = self.roster(cid)
        with _lock, self.db() as c:
            for r in enrolled:
                c.execute('INSERT OR REPLACE INTO attendance(class_id,dancer_id,day,present) VALUES(?,?,?,?)',
                          (cid, r['dancer_id'], day, 1 if r['dancer_id'] in present_ids else 0))
            self.log(c, actor, 'attendance', 'class %d on %s: %d of %d present' % (cid, day, len(present_ids), len(enrolled)))

    def promote(self, cid, dancer_id, actor):
        """Move a dancer from the waitlist into the class if there is room."""
        with _lock, self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            n = self.counts(c)[cid][0]
            ok = n < self.cat.get(cid)['capacity']
            if ok:
                c.execute("UPDATE enrollments SET status='enrolled' WHERE class_id=? AND dancer_id=? AND status='waitlist'", (cid, dancer_id))
                self.log(c, actor, 'waitlist -> enrolled', 'class %d dancer %d' % (cid, dancer_id))
            c.execute('COMMIT')
            return ok

    def drop(self, cid, dancer_id, actor):
        with _lock, self.db() as c:
            c.execute('DELETE FROM enrollments WHERE class_id=? AND dancer_id=?', (cid, dancer_id))
            self.log(c, actor, 'drop from class', 'class %d dancer %d' % (cid, dancer_id))

    # ------------------------------------------------ billing
    def invoices(self, period=None):
        with self.db() as c:
            sql = '''SELECT i.*, f.parent, f.autopay, (SELECT COALESCE(SUM(amount),0) FROM invoice_lines l WHERE l.invoice_id=i.id) total
                     FROM invoices i JOIN families f ON f.id=i.family_id'''
            args = ()
            if period:
                sql += ' WHERE i.period=?'
                args = (period,)
            return c.execute(sql + ' ORDER BY i.id DESC', args).fetchall()

    def run_billing(self, period, actor):
        """Create monthly tuition invoices for `period` (YYYY-MM). Families on autopay are charged
        (simulated) right away. Families already invoiced for the period are skipped."""
        made = charged = 0
        with _lock, self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for fam in c.execute('SELECT * FROM families').fetchall():
                if c.execute("SELECT 1 FROM invoices WHERE family_id=? AND period=? AND kind IN ('registration','monthly')", (fam['id'], period)).fetchone():
                    continue
                lines = []
                for d in c.execute('SELECT * FROM dancers WHERE family_id=?', (fam['id'],)).fetchall():
                    n = c.execute("SELECT COUNT(*) FROM enrollments WHERE dancer_id=? AND status='enrolled'", (d['id'],)).fetchone()[0]
                    if n:
                        lines.append(('Tuition %s: %s, %d class%s/week' % (period, d['name'], n, '' if n == 1 else 'es'), tuition_for(n)))
                if not lines:
                    continue
                token = self._invoice(c, fam['id'], 'monthly', period, lines)
                made += 1
                if fam['autopay']:
                    c.execute("UPDATE invoices SET status='paid', paid_at=?, method='autopay (test)' WHERE token=?", (iso(), token))
                    charged += 1
            self.log(c, actor, 'run billing', '%s: %d invoices, %d paid by autopay' % (period, made, charged))
            c.execute('COMMIT')
        return made, charged

    def apply_late_fees(self, period, actor):
        n = 0
        with _lock, self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for inv in c.execute("SELECT * FROM invoices WHERE period=? AND kind='monthly' AND status!='paid' AND late_fee=0", (period,)).fetchall():
                c.execute('INSERT INTO invoice_lines(invoice_id,description,amount) VALUES(?,?,?)', (inv['id'], 'Late fee (after the 10th)', LATE_FEE))
                c.execute('UPDATE invoices SET late_fee=1 WHERE id=?', (inv['id'],))
                n += 1
            self.log(c, actor, 'late fees', '%s: %d invoices' % (period, n))
            c.execute('COMMIT')
        return n

    def mark_paid(self, iid, method, actor):
        if method not in ('cash', 'check', 'card at front desk'):
            return
        with _lock, self.db() as c:
            c.execute("UPDATE invoices SET status='paid', paid_at=?, method=? WHERE id=? AND status!='paid'", (iso(), method, iid))
            self.log(c, actor, 'mark paid', 'invoice %d (%s)' % (iid, method))

    # ------------------------------------------------ test data
    def purge_old(self):
        cutoff = iso(now() - dt.timedelta(days=TEST_DATA_DAYS))
        with _lock, self.db() as c:
            a = c.execute('DELETE FROM families WHERE seed=0 AND created<?', (cutoff,)).rowcount
            b = c.execute('DELETE FROM trials WHERE seed=0 AND created<?', (cutoff,)).rowcount
            c.execute('DELETE FROM audit WHERE at<?', (cutoff,))
            c.execute('DELETE FROM sessions WHERE expires<?', (iso(),))
            if a or b:
                self.log(c, 'system', 'purge test data', '%d families, %d free-week requests older than %d days' % (a, b, TEST_DATA_DAYS))

    def reset(self, actor):
        with _lock, self.db() as c:
            for t in ('attendance', 'invoice_lines', 'invoices', 'waivers', 'enrollments', 'dancers', 'families', 'trials', 'audit'):
                c.execute('DELETE FROM ' + t)
            self.log(c, actor, 'reset demo data')

    def meta(self, k, v=None):
        with self.db() as c:
            if v is None:
                r = c.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
                return r['v'] if r else None
            c.execute('INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)', (k, v))

    # ------------------------------------------------ staff sessions
    def new_session(self, user, hours=8):
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(24)
        with self.db() as c:
            c.execute('INSERT INTO sessions(token_hash,csrf,user,expires) VALUES(?,?,?,?)',
                      (hashlib.sha256(token.encode()).hexdigest(), csrf, user, iso(now() + dt.timedelta(hours=hours))))
        return token

    def session(self, token):
        if not token:
            return None
        with self.db() as c:
            r = c.execute('SELECT * FROM sessions WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
            if r and r['expires'] > iso():
                return r
            return None

    def end_session(self, token):
        with self.db() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (hashlib.sha256(token.encode()).hexdigest(),))


class _Conn:
    """sqlite3 connection that closes when the `with` block ends (sqlite3's own context manager doesn't)."""

    def __init__(self, c):
        self.c = c

    def __enter__(self):
        return self.c

    def __exit__(self, *a):
        self.c.close()

    def execute(self, *a):
        return self.c.execute(*a)

    def close(self):
        self.c.close()
