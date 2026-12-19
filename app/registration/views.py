"""HTML for the registration prototype. Every value from the database or a form goes through e()."""
import datetime as dt
import html
import json
import os
import re

from store import money, age_on, DAYS, PHOTO_CHOICES, WAIVER_TEXT, TUITION, EXTRA_CLASS, REG_FEE, LATE_FEE, TEST_DATA_DAYS


def e(v):
    return html.escape('' if v is None else str(v), quote=True)


# ====================================================================== parent pages (site look)
class Shell:
    """Uses the live website's register-online page (header, menus, footer) as the frame for app pages,
    so parents never feel they left the studio's site."""

    def __init__(self, site_dir):
        self.parts = {}
        for lang, path, other in (('en', 'register-online.html', 'es/register-online.html'),
                                  ('es', 'es/register-online.html', '../register-online.html')):
            t = open(os.path.join(site_dir, path), encoding='utf-8').read()
            t = re.sub(r'\n?<!-- seo -->[\s\S]*?<!-- /seo -->', '', t)
            t = t.replace('<head>', '<head>\n<base href="%s">' % ('/' if lang == 'en' else '/es/'), 1)
            t = t.replace('<meta name="viewport"', '<meta name="robots" content="noindex, nofollow">\n<meta name="viewport"', 1)
            t = t.replace('href="%s"' % other, 'href="{{OTHER}}"')
            t = re.sub(r'(Sample 6 · Full features · )[^<]+', r'\g<1>Registration prototype (test mode) ', t, count=1)
            t = re.sub(r'(Muestra 6 · Todas las funciones · )[^<]+', r'\g<1>Prototipo de inscripción (modo de prueba) ', t, count=1)
            i = t.index('</header>') + len('</header>')
            j = t.index('<footer')
            side = re.search(r'<nav class="side-tabs"[\s\S]*?</nav>', t[i:j])
            self.parts[lang] = (t[:i], t[j:], side.group(0) if side else '')

    def render(self, lang, title, body, other_url):
        head, foot, side = self.parts[lang]
        head = re.sub(r'<title>[^<]*</title>', '<title>%s · Beehive Dance Studio</title>' % e(title), head, count=1)
        out = head + '\n' + body + '\n' + side + '\n' + foot
        return out.replace('{{OTHER}}', e(other_url))


T = {
    'en': {
        'test': 'Test mode', 'testmsg': 'This registration prototype saves entries to a test system the studio can see. '
                'Payments are simulated and no card details are ever asked for. Please use made-up information. '
                'Test entries are deleted after %d days.' % TEST_DATA_DAYS,
        'pay_h': 'Pay and finish', 'pay_lead': 'Review what is due today, then pay to finish registering.',
        'placed': 'Your classes', 'enrolled': 'Enrolled', 'waitlist': 'Waitlist: we will call you when a spot opens',
        'due': 'Due today', 'autopay': 'Save this payment method for monthly autopay on the 1st (test)',
        'pay_btn': 'Pay %s (test)', 'decline_btn': 'Simulate a declined card',
        'stripe': 'On the live site, this button opens Stripe’s secure checkout page, so card numbers never touch the studio’s server.',
        'declined': 'The card was declined (test). Try again, or call (480) 543-8759 to pay at the front desk.',
        'paid_already': 'This invoice is already paid.',
        'done_h': 'You’re registered!', 'done_lead': 'Thank you, %s. Your registration number is %s.',
        'portal': 'Your family page', 'portal_msg': 'Bookmark this private link to see your classes and pay tuition. Don’t share it.',
        'open_portal': 'Open your family page', 'next': 'What’s next',
        'next1': 'We’ll email you to welcome you and confirm your classes.', 'next2': 'Read <a class="tl" href="first-day.html">what to expect on your first day</a>.',
        'next3': 'Get dressed for class with our <a class="tl" href="dress-code.html">dress code</a>.',
        'fam_h': 'Family page', 'dancers': 'Dancers', 'invoices': 'Payments', 'balance': 'Balance due',
        'paid': 'Paid', 'open': 'Due', 'failed': 'Declined', 'pay_now': 'Pay now (test)', 'autopay_on': 'Autopay is on (test).',
        'autopay_off': 'Autopay is off. You can pay each month here.', 'nothing_due': 'Nothing is due right now.',
        'photo': {'yes': 'Photos and video may be shared', 'group': 'Group photos only', 'no': 'No photos or video'},
        'err_h': 'Please check your form', 'err_lead': 'A few things need fixing. Use your browser’s back button to return to the form; what you typed is still there.',
        'trial_h': 'Free week requested!', 'trial_lead': 'Thank you, %s. We’ll call or email you within one business day to confirm %s’s free week.',
        'trial_cls': 'Classes you picked', 'trial_next': 'While you wait, read <a class="tl" href="first-day.html">what to expect on the first day</a>.',
        'nf_h': 'Page not found', 'nf': 'This link isn’t valid or has expired. Test entries are deleted after %d days.' % TEST_DATA_DAYS,
        'dob': 'Born', 'age': 'age', 'total': 'Total', 'reg_no': 'Registration', 'kind': {'registration': 'Registration', 'monthly': 'Monthly tuition', 'late': 'Late fee'},
    },
    'es': {
        'test': 'Modo de prueba', 'testmsg': 'Este prototipo de inscripción guarda los datos en un sistema de prueba que el estudio puede ver. '
                'Los pagos son simulados y nunca se piden datos de tarjeta. Por favor use información inventada. '
                'Los datos de prueba se borran después de %d días.' % TEST_DATA_DAYS,
        'pay_h': 'Pague y termine', 'pay_lead': 'Revise lo que debe pagar hoy y luego pague para terminar la inscripción.',
        'placed': 'Sus clases', 'enrolled': 'Inscrito', 'waitlist': 'Lista de espera: le llamaremos cuando haya lugar',
        'due': 'A pagar hoy', 'autopay': 'Guardar este método de pago para el pago automático mensual el día 1 (prueba)',
        'pay_btn': 'Pagar %s (prueba)', 'decline_btn': 'Simular una tarjeta rechazada',
        'stripe': 'En el sitio real, este botón abre la página de pago segura de Stripe, así que los números de tarjeta nunca pasan por el servidor del estudio.',
        'declined': 'La tarjeta fue rechazada (prueba). Intente de nuevo o llame al (480) 543-8759 para pagar en la recepción.',
        'paid_already': 'Esta factura ya está pagada.',
        'done_h': '¡Ya está inscrito!', 'done_lead': 'Gracias, %s. Su número de inscripción es %s.',
        'portal': 'Página de su familia', 'portal_msg': 'Guarde este enlace privado para ver sus clases y pagar la colegiatura. No lo comparta.',
        'open_portal': 'Abrir la página de su familia', 'next': 'Lo que sigue',
        'next1': 'Le enviaremos un correo de bienvenida para confirmar sus clases.', 'next2': 'Lea <a class="tl" href="first-day.html">qué esperar en su primer día</a>.',
        'next3': 'Prepárese con nuestro <a class="tl" href="dress-code.html">código de vestimenta</a>.',
        'fam_h': 'Página de la familia', 'dancers': 'Bailarines', 'invoices': 'Pagos', 'balance': 'Saldo pendiente',
        'paid': 'Pagado', 'open': 'Pendiente', 'failed': 'Rechazado', 'pay_now': 'Pagar ahora (prueba)', 'autopay_on': 'El pago automático está activado (prueba).',
        'autopay_off': 'El pago automático está desactivado. Puede pagar cada mes aquí.', 'nothing_due': 'No hay nada pendiente.',
        'photo': {'yes': 'Se pueden compartir fotos y video', 'group': 'Solo fotos de grupo', 'no': 'Sin fotos ni video'},
        'err_h': 'Revise su formulario', 'err_lead': 'Hay que corregir algunas cosas. Use el botón de regresar de su navegador para volver al formulario; lo que escribió sigue ahí.',
        'trial_h': '¡Semana gratis solicitada!', 'trial_lead': 'Gracias, %s. Le llamaremos o escribiremos en un día hábil para confirmar la semana gratis de %s.',
        'trial_cls': 'Clases que eligió', 'trial_next': 'Mientras tanto, lea <a class="tl" href="first-day.html">qué esperar en el primer día</a>.',
        'nf_h': 'Página no encontrada', 'nf': 'Este enlace no es válido o ya venció. Los datos de prueba se borran después de %d días.' % TEST_DATA_DAYS,
        'dob': 'Nació', 'age': 'edad', 'total': 'Total', 'reg_no': 'Inscripción', 'kind': {'registration': 'Inscripción', 'monthly': 'Colegiatura mensual', 'late': 'Recargo'},
    },
}


_LINES_ES = [
    (re.compile(r'^Annual registration fee \(per family\)$'), 'Cuota de inscripción anual (por familia)'),
    (re.compile(r'^First month tuition: (.+), (\d+) class(?:es)?/week$'), lambda m: 'Colegiatura del primer mes: %s, %s clase%s por semana' % (m.group(1), m.group(2), '' if m.group(2) == '1' else 's')),
    (re.compile(r'^Tuition (\d{4}-\d\d): (.+), (\d+) class(?:es)?/week$'), lambda m: 'Colegiatura %s: %s, %s clase%s por semana' % (m.group(1), m.group(2), m.group(3), '' if m.group(3) == '1' else 's')),
    (re.compile(r'^Late fee \(after the 10th\)$'), 'Recargo por pago tardío (después del día 10)'),
]


def line_text(desc, lang):
    """Invoice lines are stored in English (the studio's books); Spanish-speaking parents see them translated."""
    if lang == 'es':
        for rx, rep in _LINES_ES:
            if rx.match(desc):
                return rx.sub(rep, desc)
    return desc


def reg_no(fid):
    return 'BDS-%05d' % fid


def _frame(lang, inner, wide=False):
    t = T[lang]
    return ('<main><section class="sec light"><div class="wrap" style="max-width:%dpx">'
            '<p class="demo-note"><b>%s</b><span>%s</span></p>'
            '<div class="pform" style="margin-top:22px">%s</div></div></section></main>'
            % (980 if wide else 900, e(t['test']), e(t['testmsg']), inner))


def _class_list(cat, lang, placed):
    t = T[lang]
    rows = []
    for cl, status in placed:
        rows.append('<div class="rg-line"><span>%s</span><b>%s</b></div>' % (
            e(cat.label(cl, lang)), e(t['enrolled']) if status == 'enrolled' else '<span style="color:#a83a8b">%s</span>' % e(t['waitlist'])))
    return ''.join(rows)


def pay_page(cat, lang, inv, lines, fam, declined=False):
    t = T[lang]
    total = sum(l['amount'] for l in lines)
    placed = []
    for d in fam['dancers']:
        for en in d['enrollments']:
            placed.append((cat.get(en['class_id']), en['status']))
    body = ['<h1 style="font-size:clamp(34px,5vw,52px)">%s</h1><p class="lead">%s</p>' % (e(t['pay_h']), e(t['pay_lead']))]
    if declined:
        body.append('<p class="form-err" role="alert">%s</p>' % e(t['declined']))
    if placed and inv['kind'] == 'registration':
        body.append('<h2 style="font-size:24px;margin-top:10px">%s</h2><div>%s</div>' % (e(t['placed']), _class_list(cat, lang, placed)))
    body.append('<h2 style="font-size:24px;margin-top:10px">%s</h2><div>' % e(t['due']))
    for l in lines:
        body.append('<div class="rg-line"><span>%s</span><b>%s</b></div>' % (e(line_text(l['description'], lang)), money(l['amount'])))
    body.append('<div class="rg-line total"><span>%s</span><b>%s</b></div></div>' % (e(t['total']), money(total)))
    if inv['status'] == 'paid':
        body.append('<p class="form-ok">%s <a class="tl" href="/app/%s/family/%s">%s</a></p>' % (e(t['paid_already']), lang, e(fam['row']['token']), e(t['open_portal'])))
    else:
        body.append('<form method="post" action="/app/%s/pay/%s" class="stack">' % (lang, e(inv['token'])))
        body.append('<label class="rg-check"><input type="checkbox" name="autopay" value="1"%s><span>%s</span></label>' % (
            ' checked' if inv['kind'] == 'registration' else '', e(t['autopay'])))
        body.append('<div class="row"><button class="btn btn-line-d" type="submit" name="result" value="decline">%s</button>'
                    '<button class="btn btn-dark" type="submit" name="result" value="ok">%s</button></div>' % (e(t['decline_btn']), e(t['pay_btn'] % money(total))))
        body.append('<p class="hint">%s</p></form>' % e(t['stripe']))
    return _frame(lang, ''.join(body))


def done_page(cat, lang, fam):
    t = T[lang]
    f = fam['row']
    placed = [(cat.get(en['class_id']), en['status']) for d in fam['dancers'] for en in d['enrollments']]
    portal = '/app/%s/family/%s' % (lang, f['token'])
    body = ('<h1 style="font-size:clamp(34px,5vw,52px)">%s</h1><p class="lead">%s</p>' % (e(t['done_h']), e(t['done_lead'] % (f['parent'].split()[0], reg_no(f['id']))))
            + '<h2 style="font-size:24px">%s</h2><div>%s</div>' % (e(t['placed']), _class_list(cat, lang, placed))
            + '<div class="form-ok"><p style="margin:0 0 8px"><b>%s.</b> %s</p><p style="margin:0"><a class="btn btn-dark" href="%s">%s</a></p></div>'
            % (e(t['portal']), e(t['portal_msg']), e(portal), e(t['open_portal']))
            + '<h2 style="font-size:24px">%s</h2><ul style="margin:0;padding-left:20px;line-height:1.9"><li>%s</li><li>%s</li><li>%s</li></ul>'
            % (e(t['next']), e(t['next1']), t['next2'], t['next3']))
    return _frame(lang, body)


def family_page(cat, lang, fam):
    t = T[lang]
    f = fam['row']
    body = ['<h1 style="font-size:clamp(34px,5vw,52px)">%s</h1><p class="lead">%s · %s %s</p>' % (
        e(t['fam_h']), e(f['parent']), e(t['reg_no']), reg_no(f['id']))]
    body.append('<h2 style="font-size:24px">%s</h2>' % e(t['dancers']))
    for d in fam['dancers']:
        r = d['row']
        age = age_on(dt.date.fromisoformat(r['dob']))
        body.append('<div class="rg-line" style="border-bottom:0"><span><b>%s</b> · %s %d · %s</span></div>' % (
            e(r['name']), e(t['age']), age, e(t['photo'].get(r['photo'], r['photo']))))
        body.append(_class_list(cat, lang, [(cat.get(en['class_id']), en['status']) for en in d['enrollments']]))
    body.append('<h2 style="font-size:24px;margin-top:8px">%s</h2>' % e(t['invoices']))
    body.append('<p class="hint" style="margin:0">%s</p>' % e(t['autopay_on'] if f['autopay'] else t['autopay_off']))
    for i in fam['invoices']:
        r = i['row']
        st = r['status']
        badge = {'paid': ('#eef7e6', '#2c4a12'), 'open': ('#fff8e6', '#5e4a10'), 'failed': ('#fbeaea', '#7a2318')}[st]
        action = '' if st == 'paid' else ' <a class="btn btn-dark" style="padding:8px 16px;font-size:12px" href="/app/%s/pay/%s">%s</a>' % (lang, e(r['token']), e(t['pay_now']))
        body.append('<div class="rg-line"><span>%s · %s<br><small style="color:#5d626c">%s</small></span><b>%s <span style="background:%s;color:%s;padding:2px 8px;font-size:12px;font-weight:600">%s</span>%s</b></div>' % (
            e(t['kind'].get(r['kind'], r['kind'])), e(r['period']), e('; '.join(line_text(l['description'], lang) for l in i['lines'])), money(i['total']),
            badge[0], badge[1], e(t[st]), action))
    body.append('<div class="rg-line total"><span>%s</span><b>%s</b></div>' % (e(t['balance']), money(fam['balance'])))
    if not fam['balance']:
        body.append('<p class="hint">%s</p>' % e(t['nothing_due']))
    return _frame(lang, ''.join(body))


def error_page(lang, errors):
    t = T[lang]
    items = ''.join('<li>%s</li>' % e(x) for x in errors)
    return _frame(lang, '<h1 style="font-size:clamp(30px,4.5vw,46px)">%s</h1><p class="form-err" role="alert">%s</p><ul>%s</ul>' % (
        e(t['err_h']), e(t['err_lead']), items))


def trial_page(cat, lang, f):
    t = T[lang]
    rows = ''.join('<div class="rg-line"><span>%s</span></div>' % e(cat.label(cat.get(cid), lang)) for cid in f['classes'])
    return _frame(lang, '<h1 style="font-size:clamp(34px,5vw,52px)">%s</h1><p class="lead">%s</p><h2 style="font-size:24px">%s</h2><div>%s</div><p>%s</p>' % (
        e(t['trial_h']), e(t['trial_lead'] % (f['parent'].split()[0], f['dancer'])), e(t['trial_cls']), rows, t['trial_next']))


def not_found_page(lang):
    t = T[lang]
    return _frame(lang, '<h1 style="font-size:clamp(30px,4.5vw,46px)">%s</h1><p>%s</p>' % (e(t['nf_h']), e(t['nf'])))


# ====================================================================== staff pages
NAV = [('/app/admin', 'Dashboard'), ('/app/admin/classes', 'Classes & rosters'), ('/app/admin/families', 'Families'),
       ('/app/admin/billing', 'Billing'), ('/app/admin/trials', 'Free week requests'), ('/app/admin/settings', 'Settings')]


def admin(title, body, path, csrf=None, user=None):
    nav = ''.join('<a href="%s"%s>%s</a>' % (h, ' aria-current="page"' if path == h or (h != '/app/admin' and path.startswith(h)) else '', e(n)) for h, n in NAV)
    out = ('<form method="post" action="/app/admin/logout"><input type="hidden" name="csrf" value="%s"><button class="lnk" type="submit">Sign out %s</button></form>' % (e(csrf), e(user))) if csrf else ''
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex, nofollow"><title>%s · BDS Studio Office</title>'
            '<link rel="stylesheet" href="/fonts.css"><link rel="stylesheet" href="/app/static/admin.css"><link rel="icon" href="/favicon.ico"></head><body>'
            '<header class="top"><a class="brand" href="/app/admin"><img src="/photos/bds-logo.svg" alt="" width="34" height="34"><span>Studio Office<small>Beehive Dance Studio</small></span></a>'
            '<nav aria-label="Studio office">%s</nav>%s</header>'
            '<aside class="testbar" aria-label="Test mode"><b>Test mode</b> Made-up data only. Payments are simulated. Entries from the website are deleted after %d days. '
            '<a href="/">Back to the website</a></aside><main>%s</main></body></html>'
            % (e(title), nav if csrf else '', out, TEST_DATA_DAYS, body))


def login_page(error=None, nxt='/app/admin'):
    err = '<p class="err" role="alert">%s</p>' % e(error) if error else ''
    return admin('Sign in', '<div class="card narrow"><h1>Studio office sign-in</h1>%s'
                 '<form method="post" action="/app/admin/login" class="stack"><input type="hidden" name="next" value="%s">'
                 '<label>Username<input name="user" autocomplete="username" required maxlength="40"></label>'
                 '<label>Password<input type="password" name="password" autocomplete="current-password" required maxlength="200"></label>'
                 '<button class="btn" type="submit">Sign in</button></form>'
                 '<p class="muted">For the owners and front desk. The live version adds a second sign-in step and separate teacher accounts '
                 'that only see their own classes.</p></div>' % (err, e(nxt)), '/app/admin/login')


def _hidden(csrf):
    return '<input type="hidden" name="csrf" value="%s">' % e(csrf)


def dashboard(d, csrf, user, flash=''):
    tiles = [('Families', d['families']), ('Dancers', d['dancers']), ('Class spots filled', d['enrolled']),
             ('On waitlists', d['waitlist']), ('New free-week requests', d['trials_new']), ('Unpaid', money(d['open'])),
             ('Families on autopay', d['autopay'])]
    t = ''.join('<div class="tile"><b>%s</b><span>%s</span></div>' % (e(v), e(k)) for k, v in tiles)
    recent = ''.join('<tr><td><a href="/app/admin/family/%d">%s</a></td><td>%d</td><td>%s</td><td>%s</td></tr>' % (
        r['id'], e(r['parent']), r['nd'], e(r['lang'].upper()), e(r['created'][:10])) for r in d['recent'])
    audit = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        e(a['at'][:16].replace('T', ' ')), e(a['actor']), e(a['action']), e(a['detail'])) for a in d['audit'])
    body = ('%s<h1>Dashboard</h1><div class="tiles">%s</div>'
            '<div class="cols"><section class="card"><h2>Newest families</h2><table><thead><tr><th>Parent</th><th>Dancers</th><th>Language</th><th>Joined</th></tr></thead><tbody>%s</tbody></table></section>'
            '<section class="card"><h2>Recent activity</h2><table><thead><tr><th>When (UTC)</th><th>Who</th><th>What</th><th>Detail</th></tr></thead><tbody>%s</tbody></table></section></div>'
            '<section class="card"><h2>Try it</h2><ol><li>Open <a href="/register-online.html">Register online</a> on the website (or the <a href="/es/register-online.html">Spanish version</a>) and register a made-up dancer.</li>'
            '<li>Come back here: the family, the class spot and the payment show up right away.</li>'
            '<li>On <a href="/app/admin/billing">Billing</a>, create next month\'s tuition. Families on autopay are charged automatically; then add late fees to the rest.</li>'
            '<li>Open a class in <a href="/app/admin/classes">Classes &amp; rosters</a> to take attendance or move someone off the waitlist.</li></ol></section>'
            '<section class="card"><h2>Start over</h2><form method="post" action="/app/admin/reset" class="row">%s'
            '<label class="chk"><input type="checkbox" name="confirm" value="yes" required> Delete everything and reload the made-up sample families</label>'
            '<button class="btn ghost" type="submit">Reset demo data</button></form></section>'
            % (flash, t, recent, audit, _hidden(csrf)))
    return admin('Dashboard', body, '/app/admin', csrf, user)


def classes_page(cat, counts, csrf, user):
    rows = []
    for day in ('mon', 'tue', 'wed', 'thu', 'fri', 'sat'):
        rows.append('<tr class="day"><th colspan="6" scope="colgroup">%s</th></tr>' % DAYS['en'][day])
        for c in [c for c in cat.classes if c['day'] == day]:
            n, w = counts[c['id']]
            cap = c['capacity']
            pct = min(100, round(100 * n / cap)) if not c['team'] else 0
            fill = ('<span class="team">Invitation only</span>' if c['team'] else
                    '<span class="bar" aria-hidden="true"><i style="width:%d%%" class="%s"></i></span> %d / %d' % (pct, 'full' if n >= cap else '', n, cap))
            rows.append('<tr><td>%s–%s</td><td><a href="/app/admin/class/%d">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                e(c['start']), e(c['end']), c['id'], e(c['en']['name']), e(c['en']['age'] or 'By level'), e(c['teacher']), fill,
                ('<b class="wl">%d waiting</b>' % w) if w else ''))
    body = ('<h1>Classes &amp; rosters</h1><p class="muted">Class sizes are placeholders until the owners set them: 14 a class, and 10 for Princess Combo and the classes the schedule shows as full.</p>'
            '<section class="card"><table><thead><tr><th>Time</th><th>Class</th><th>Ages</th><th>Teacher</th><th>Spots</th><th>Waitlist</th></tr></thead><tbody>%s</tbody></table></section>' % ''.join(rows))
    return admin('Classes', body, '/app/admin/classes', csrf, user)


def roster_page(cat, c, enrolled, waiting, day, present, csrf, user, flash=''):
    def row(r, att):
        age = age_on(dt.date.fromisoformat(r['dob']))
        med = '<span class="med" title="Medical note">%s</span>' % e(r['medical']) if r['medical'] else ''
        photo = {'yes': 'Photos OK', 'group': 'Group photos only', 'no': '<b class="nophoto">No photos</b>'}[r['photo']]
        chk = ('<td class="c"><input type="checkbox" name="present" value="%d" aria-label="%s present"%s></td>' % (
            r['dancer_id'], e(r['name']), ' checked' if present.get(r['dancer_id']) else '')) if att else ''
        return '<tr>%s<td><a href="/app/admin/family/%d">%s</a></td><td>%d</td><td>%s</td><td>%s</td><td>%s<br><small>%s</small></td><td>%s · %s</td></tr>' % (
            chk, r['family_id'], e(r['name']), age, med, photo, e(r['parent']), e(r['phone']), e(r['emer']), e(r['emerphone']))
    head = '<thead><tr>%s<th>Dancer</th><th>Age</th><th>Medical</th><th>Photos</th><th>Parent</th><th>Emergency contact</th></tr></thead>'
    full = len(enrolled) >= c['capacity']
    wl = []
    for r in waiting:
        wl.append('<tr><td>%s</td><td>%d</td><td>%s · %s</td><td>%s</td><td class="acts">'
                  '<form method="post" action="/app/admin/class/%d/promote">%s<input type="hidden" name="dancer" value="%d"><button class="btn sm" type="submit"%s>Move into class</button></form>'
                  '<form method="post" action="/app/admin/class/%d/drop">%s<input type="hidden" name="dancer" value="%d"><button class="btn sm ghost" type="submit">Remove</button></form></td></tr>' % (
                      e(r['name']), age_on(dt.date.fromisoformat(r['dob'])), e(r['parent']), e(r['phone']), e(r['created'][:10]),
                      c['id'], _hidden(csrf), r['dancer_id'], ' disabled title="The class is full"' if full else '', c['id'], _hidden(csrf), r['dancer_id']))
    body = ('%s<p class="crumb"><a href="/app/admin/classes">Classes</a> / %s</p><h1>%s</h1>'
            '<p class="muted">%s %s–%s · %s · %s · %s · %d of %d spots filled</p>'
            '<form method="get" action="/app/admin/class/%d" class="row"><label>Class date <input type="date" name="day" value="%s"></label><button class="btn ghost" type="submit">Show</button>'
            '<a class="btn ghost" href="/app/admin/export/class-%d.csv">Download roster (CSV)</a></form>'
            '<section class="card"><h2>Attendance for %s</h2><form method="post" action="/app/admin/class/%d/attendance">%s<input type="hidden" name="day" value="%s">'
            '<table>%s<tbody>%s</tbody></table><p><button class="btn" type="submit">Save attendance</button></p></form></section>'
            '<section class="card"><h2>Waitlist (%d)</h2>%s</section>'
            % (flash, e(c['en']['name']), e(c['en']['name']), DAYS['en'][c['day']], e(c['start']), e(c['end']), e(c['en']['studio']), e(c['en']['age'] or 'By level'),
               e(c['teacher']), len(enrolled), c['capacity'], c['id'], e(day), c['id'], e(day), c['id'], _hidden(csrf), e(day),
               head % '<th class="c">Here</th>', ''.join(row(r, True) for r in enrolled) or '<tr><td colspan="7">No dancers yet.</td></tr>',
               len(waiting), ('<table><thead><tr><th>Dancer</th><th>Age</th><th>Parent</th><th>Waiting since</th><th><span class="vh">Actions</span></th></tr></thead><tbody>%s</tbody></table>' % ''.join(wl)) if wl else '<p class="muted">Nobody is waiting.</p>'))
    return admin(c['en']['name'], body, '/app/admin/classes', csrf, user)


def families_page(rows, csrf, user):
    trs = ''.join('<tr><td><a href="/app/admin/family/%d">%s</a></td><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        r['id'], e(r['parent']), reg_no(r['id']), r['nd'], e(r['email']), e(r['phone']), 'On' if r['autopay'] else '—',
        ('<b class="owed">%s</b>' % money(r['owed'])) if r['owed'] else '—') for r in rows)
    body = ('<h1>Families</h1><p class="row"><a class="btn ghost" href="/app/admin/export/families.csv">Download families (CSV)</a></p>'
            '<section class="card"><table><thead><tr><th>Parent</th><th>Number</th><th>Dancers</th><th>Email</th><th>Phone</th><th>Autopay</th><th>Owes</th></tr></thead><tbody>%s</tbody></table></section>' % trs)
    return admin('Families', body, '/app/admin/families', csrf, user)


def family_admin_page(cat, fam, csrf, user):
    f = fam['row']
    parts = ['<p class="crumb"><a href="/app/admin/families">Families</a> / %s</p><h1>%s</h1>' % (e(f['parent']), e(f['parent'])),
             '<p class="muted">%s · %s · %s · prefers %s · joined %s · autopay %s · <a href="/app/%s/family/%s">open the parent\'s page</a></p>' % (
                 reg_no(f['id']), e(f['email']), e(f['phone']), 'Spanish' if f['lang'] == 'es' else 'English', e(f['created'][:10]),
                 'on' if f['autopay'] else 'off', e(f['lang']), e(f['token'])),
             '<p class="muted">Emergency contact: %s · %s</p>' % (e(f['emer']), e(f['emerphone']))]
    for d in fam['dancers']:
        r = d['row']
        w = d['waiver']
        cls = ''.join('<li><a href="/app/admin/class/%d">%s</a>%s</li>' % (en['class_id'], e(cat.label(cat.get(en['class_id']))),
                      ' <b class="wl">waitlist</b>' if en['status'] == 'waitlist' else '') for en in d['enrollments'])
        parts.append('<section class="card"><h2>%s</h2><p>Born %s (age %d) · Photos: %s</p>%s<ul>%s</ul>%s</section>' % (
            e(r['name']), e(r['dob']), age_on(dt.date.fromisoformat(r['dob'])), e(r['photo']),
            ('<p class="med">Medical: %s</p>' % e(r['medical'])) if r['medical'] else '<p class="muted">No medical notes.</p>', cls,
            ('<p class="muted">Policies and waiver accepted (version %s), signed "%s" on %s.</p>' % (e(w['version']), e(w['signature']), e(w['signed_at'][:16].replace('T', ' ')))) if w else ''))
    inv = []
    for i in fam['invoices']:
        r = i['row']
        pay = '' if r['status'] == 'paid' else ''.join(
            '<form method="post" action="/app/admin/invoice/%d/paid">%s<input type="hidden" name="method" value="%s"><input type="hidden" name="back" value="/app/admin/family/%d"><button class="btn sm ghost" type="submit">Paid by %s</button></form>' % (
                r['id'], _hidden(csrf), m, f['id'], m) for m in ('cash', 'check'))
        inv.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><span class="st %s">%s</span></td><td>%s</td><td class="acts">%s</td></tr>' % (
            e(r['period']), e(r['kind']), e('; '.join(l['description'] for l in i['lines'])), money(i['total']), e(r['status']), e(r['status']),
            e(r['method'] or ''), pay))
    parts.append('<section class="card"><h2>Payments · balance %s</h2><table><thead><tr><th>Month</th><th>Type</th><th>Items</th><th>Total</th><th>Status</th><th>Paid by</th><th><span class="vh">Actions</span></th></tr></thead><tbody>%s</tbody></table></section>' % (
        money(fam['balance']), ''.join(inv)))
    return admin(f['parent'], ''.join(parts), '/app/admin/families', csrf, user)


def billing_page(period, invoices, csrf, user, flash=''):
    billed = sum(i['total'] for i in invoices)
    paid = sum(i['total'] for i in invoices if i['status'] == 'paid')
    trs = ''.join('<tr><td><a href="/app/admin/family/%d">%s</a></td><td>%s</td><td>%s</td><td><span class="st %s">%s</span></td><td>%s</td><td class="acts">%s</td></tr>' % (
        i['family_id'], e(i['parent']), e(i['kind']), money(i['total']), e(i['status']), e(i['status']), e(i['method'] or ('autopay on' if i['autopay'] else '')),
        '' if i['status'] == 'paid' else ''.join(
            '<form method="post" action="/app/admin/invoice/%d/paid">%s<input type="hidden" name="method" value="%s"><input type="hidden" name="back" value="/app/admin/billing?period=%s"><button class="btn sm ghost" type="submit">%s</button></form>' % (
                i['id'], _hidden(csrf), m, e(period), lbl) for m, lbl in (('cash', 'Paid cash'), ('check', 'Paid check')))) for i in invoices)
    body = ('%s<h1>Billing</h1>'
            '<form method="get" action="/app/admin/billing" class="row"><label>Month <input type="month" name="period" value="%s"></label><button class="btn ghost" type="submit">Show</button></form>'
            '<div class="tiles"><div class="tile"><b>%s</b><span>Billed</span></div><div class="tile"><b>%s</b><span>Collected</span></div><div class="tile"><b>%s</b><span>Unpaid</span></div></div>'
            '<section class="card"><h2>Monthly steps</h2><div class="row">'
            '<form method="post" action="/app/admin/billing/run">%s<input type="hidden" name="period" value="%s"><button class="btn" type="submit">1. Create tuition for %s</button></form>'
            '<form method="post" action="/app/admin/billing/late">%s<input type="hidden" name="period" value="%s"><button class="btn ghost" type="submit">2. Add $15 late fees to unpaid (after the 10th)</button></form></div>'
            '<p class="muted">Step 1 bills every enrolled dancer by classes per week ($40 / $75 / $105 / $135) and charges families on autopay right away (simulated). '
            'In the live version both steps run by themselves on the 1st and the 11th, and parents get an email receipt.</p></section>'
            '<section class="card"><h2>Invoices for %s</h2><table><thead><tr><th>Family</th><th>Type</th><th>Total</th><th>Status</th><th>Method</th><th><span class="vh">Actions</span></th></tr></thead><tbody>%s</tbody></table></section>'
            % (flash, e(period), money(billed), money(paid), money(billed - paid), _hidden(csrf), e(period), e(period), _hidden(csrf), e(period), e(period),
               trs or '<tr><td colspan="6">No invoices for this month yet.</td></tr>'))
    return admin('Billing', body, '/app/admin/billing', csrf, user)


def trials_page(cat, rows, csrf, user):
    trs = []
    for r in rows:
        cls = '<br>'.join(e(cat.label(cat.get(i))) for i in json.loads(r['classes']) if cat.get(i))
        opts = ''.join('<option%s>%s</option>' % (' selected' if s == r['status'] else '', s) for s in ('new', 'contacted', 'booked', 'registered', 'closed'))
        trs.append('<tr><td>%s<br><small>%s</small></td><td>%s<br><small>%s · %s</small></td><td>%s, %d</td><td><small>%s</small></td><td>%s</td>'
                   '<td><form method="post" action="/app/admin/trial/%d" class="row tight">%s<select name="status" aria-label="Status">%s</select><button class="btn sm ghost" type="submit">Save</button></form></td></tr>' % (
                       e(r['created'][:10]), e(r['lang'].upper()), e(r['parent']), e(r['email']), e(r['phone']), e(r['dancer']), r['age'], cls,
                       e(r['notes']), r['id'], _hidden(csrf), opts))
    body = ('<h1>Free week requests</h1><p class="muted">From the free-week finder on the website. Call or email each family, then update the status.</p>'
            '<section class="card"><table><thead><tr><th>Asked</th><th>Parent</th><th>Dancer, age</th><th>Classes</th><th>Notes</th><th>Status</th></tr></thead><tbody>%s</tbody></table></section>'
            % (''.join(trs) or '<tr><td colspan="6">No requests yet.</td></tr>'))
    return admin('Free week requests', body, '/app/admin/trials', csrf, user)


def settings_page(csrf, user):
    rows = ''.join('<tr><td>%d class%s a week</td><td>%s a month</td></tr>' % (n, '' if n == 1 else 'es', money(c)) for n, c in TUITION.items())
    body = ('<h1>Settings</h1><section class="card"><h2>Tuition (from the tuition page)</h2><table><tbody>%s'
            '<tr><td>5 or more classes</td><td>%s + %s per extra class <b class="wl">placeholder: owners to set</b></td></tr>'
            '<tr><td>Annual registration fee</td><td>%s per family</td></tr><tr><td>Late fee</td><td>%s after the 10th</td></tr></tbody></table></section>'
            '<section class="card"><h2>Policies &amp; waiver text parents sign</h2><p>%s</p><p class="muted">Sample wording. Every signature stores the version of this text it agreed to.</p></section>'
            '<section class="card"><h2>What changes for the live version</h2><ul>'
            '<li>Real payments through the studio\'s own Stripe account (Stripe Checkout, so card numbers never reach this server).</li>'
            '<li>Email receipts and reminders, sent from the studio\'s address.</li>'
            '<li>A second sign-in step for staff, and teacher accounts that only see their own classes.</li>'
            '<li>Medical notes encrypted in the database, nightly encrypted backups off the server.</li>'
            '<li>Owners set class sizes, tuition for 5+ classes, and the season dates.</li></ul></section>'
            % (rows, money(TUITION[4]), money(EXTRA_CLASS), money(REG_FEE), money(LATE_FEE), e(WAIVER_TEXT)))
    return admin('Settings', body, '/app/admin/settings', csrf, user)


def flash(msg, ok=True):
    return '<p class="%s" role="status">%s</p>' % ('ok' if ok else 'err', e(msg)) if msg else ''
