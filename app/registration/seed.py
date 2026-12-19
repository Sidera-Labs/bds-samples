"""Made-up demo families so the staff screens aren't empty. Names are obviously fake,
phone numbers use the fictional 555-01xx range and emails use example.com."""
import datetime as dt
import json
import random
import secrets

from store import iso, now, tuition_for, REG_FEE, _lock, age_on

FIRST = ['Mia', 'Sofía', 'Olivia', 'Emma', 'Camila', 'Ava', 'Isabella', 'Lucía', 'Harper', 'Valentina', 'Ella', 'Aria',
         'Luna', 'Chloe', 'Zoe', 'Mateo', 'Liam', 'Nora', 'Grace', 'Ximena', 'Leah', 'Ruby', 'Elena', 'Ivy', 'Daniela',
         'Lily', 'Hazel', 'Victoria', 'Paisley', 'Abigail', 'Naomi', 'Jade']
PARENT = ['Ana', 'Laura', 'Maria', 'Jessica', 'Rosa', 'Sarah', 'Carmen', 'Megan', 'Patricia', 'Brittany', 'Gabriela', 'Ashley',
          'Diana', 'Kayla', 'Monica', 'Rachel', 'Claudia', 'Amber', 'Elisa', 'Tiffany', 'Paola', 'Crystal']
LAST = ['Sample', 'Ejemplo', 'Demo', 'Prueba', 'Testing', 'Placeholder', 'Muestra', 'Mock', 'Ficticio', 'Example', 'Modelo']


def seed(store):
    """Fill an empty database with ~22 fake families. Classes marked 'waitlist' on the schedule are filled."""
    rnd = random.Random(7)
    cat = store.cat
    today = dt.date.today()
    period = today.strftime('%Y-%m')
    with _lock, store.db() as c:
        if c.execute('SELECT COUNT(*) FROM families').fetchone()[0]:
            return
        c.execute('BEGIN IMMEDIATE')
        counts = {cl['id']: 0 for cl in cat.classes}
        # first fill the classes the schedule shows as full, so the waitlist demo works
        full_ids = [cl['id'] for cl in cat.classes if cl['wait'] and not cl['team']]
        fam_n = 0
        dancer_rows = []
        for i in range(22):
            fam_n += 1
            last = LAST[i % len(LAST)]
            parent = '%s %s' % (PARENT[i % len(PARENT)], last)
            created = iso(now() - dt.timedelta(days=rnd.randint(5, 150), hours=rnd.randint(0, 20)))
            autopay = 1 if rnd.random() < 0.6 else 0
            fid = c.execute('INSERT INTO families(token,parent,email,phone,emer,emerphone,lang,autopay,created,seed) VALUES(?,?,?,?,?,?,?,?,?,1)',
                            (secrets.token_urlsafe(24), parent, '%s.%s@example.com' % (PARENT[i % len(PARENT)].lower(), last.lower()),
                             '(480) 555-01%02d' % (i + 10), 'Emergency %s' % last, '(480) 555-01%02d' % (i + 50),
                             'es' if i % 3 == 0 else 'en', autopay, created)).lastrowid
            kids = 2 if rnd.random() < 0.3 else 1
            for k in range(kids):
                age = rnd.choice([2, 3, 3, 4, 4, 5, 6, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16])
                dob = today.replace(year=today.year - age) - dt.timedelta(days=rnd.randint(30, 330))
                name = '%s %s' % (FIRST[(i * 2 + k) % len(FIRST)], last)
                medical = rnd.choice(['', '', '', 'Peanut allergy: EpiPen in dance bag', 'Asthma: inhaler', 'Wears glasses'])
                did = c.execute('INSERT INTO dancers(family_id,name,dob,medical,photo,created) VALUES(?,?,?,?,?,?)',
                                (fid, name, dob.isoformat(), medical, rnd.choice(['yes', 'yes', 'group', 'no']), created)).lastrowid
                c.execute('INSERT INTO waivers(family_id,dancer_id,version,policies,waiver,photo,signature,signed_at) VALUES(?,?,?,?,?,?,?,?)',
                          (fid, did, 'sample', 1, 1, 'yes', parent, created))
                dancer_rows.append((fid, did, age_on(dob), created, name))
        # enroll each dancer in 1-3 classes that fit, preferring the full ones until they are full
        for fid, did, age, created, name in dancer_rows:
            fits = [cl for cl in cat.classes if cat.fits(cl, age)]
            rnd.shuffle(fits)
            fits.sort(key=lambda cl: (cl['id'] not in full_ids, counts[cl['id']] >= cl['capacity']))
            want = rnd.choice([1, 1, 2, 2, 3])
            for cl in fits[:want]:
                status = 'enrolled' if counts[cl['id']] < cl['capacity'] else 'waitlist'
                c.execute('INSERT INTO enrollments(dancer_id,class_id,status,created) VALUES(?,?,?,?)', (did, cl['id'], status, created))
                if status == 'enrolled':
                    counts[cl['id']] += 1
        # top up the classes the schedule shows as full with more made-up families, then add one waitlisted dancer each
        extra = 0
        for cid in full_ids:
            cl = cat.get(cid)
            age = cl['min'] if cl['min'] is not None else 8
            while counts[cid] < cl['capacity']:
                extra += 1
                last = LAST[(extra + 3) % len(LAST)]
                parent = '%s %s' % (PARENT[(extra + 5) % len(PARENT)], last)
                created = iso(now() - dt.timedelta(days=rnd.randint(5, 150)))
                fid = c.execute('INSERT INTO families(token,parent,email,phone,emer,emerphone,lang,autopay,created,seed) VALUES(?,?,?,?,?,?,?,?,?,1)',
                                (secrets.token_urlsafe(24), parent, 'family%d@example.com' % extra, '(480) 555-01%02d' % (extra % 40 + 10),
                                 'Emergency %s' % last, '(480) 555-01%02d' % (extra % 40 + 50), 'es' if extra % 3 == 0 else 'en', 1 if extra % 2 else 0, created)).lastrowid
                dob = today.replace(year=today.year - age) - dt.timedelta(days=rnd.randint(30, 300))
                name = '%s %s' % (FIRST[(extra * 3) % len(FIRST)], last)
                did = c.execute('INSERT INTO dancers(family_id,name,dob,medical,photo,created) VALUES(?,?,?,?,?,?)',
                                (fid, name, dob.isoformat(), '', rnd.choice(['yes', 'group', 'no']), created)).lastrowid
                c.execute('INSERT INTO waivers(family_id,dancer_id,version,policies,waiver,photo,signature,signed_at) VALUES(?,?,?,?,?,?,?,?)',
                          (fid, did, 'sample', 1, 1, 'yes', parent, created))
                c.execute('INSERT INTO enrollments(dancer_id,class_id,status,created) VALUES(?,?,?,?)', (did, cid, 'enrolled', created))
                counts[cid] += 1
                dancer_rows.append((fid, did, age_on(dob), created, name))
            for fid, did, age, created, name in dancer_rows[::-1]:
                if cat.fits(cl, age) and not c.execute('SELECT 1 FROM enrollments WHERE dancer_id=? AND class_id=?', (did, cid)).fetchone():
                    c.execute('INSERT INTO enrollments(dancer_id,class_id,status,created) VALUES(?,?,?,?)', (did, cid, 'waitlist', created))
                    break
        # this month's invoices: most paid, a few open
        for fam in c.execute('SELECT * FROM families').fetchall():
            lines = []
            for d in c.execute('SELECT * FROM dancers WHERE family_id=?', (fam['id'],)).fetchall():
                n = c.execute("SELECT COUNT(*) FROM enrollments WHERE dancer_id=? AND status='enrolled'", (d['id'],)).fetchone()[0]
                if n:
                    lines.append(('Tuition %s: %s, %d class%s/week' % (period, d['name'], n, '' if n == 1 else 'es'), tuition_for(n)))
            if not lines:
                continue
            paid = fam['autopay'] or rnd.random() < 0.6
            iid = c.execute('INSERT INTO invoices(family_id,token,kind,period,status,created,paid_at,method) VALUES(?,?,?,?,?,?,?,?)',
                            (fam['id'], secrets.token_urlsafe(24), 'monthly', period, 'paid' if paid else 'open', iso(),
                             iso() if paid else None, ('autopay (test)' if fam['autopay'] else 'card at front desk') if paid else None)).lastrowid
            for d, a in lines:
                c.execute('INSERT INTO invoice_lines(invoice_id,description,amount) VALUES(?,?,?)', (iid, d, a))
        # a few free-week requests
        for i, (p, d, age, cls) in enumerate([('Lorena Ejemplo', 'Sofi', 3, 'Princess Combo'), ('Kate Sample', 'June', 7, 'Ballet'),
                                               ('Rosa Muestra', 'Dani', 10, 'Hip Hop'), ('Amy Demo', 'Max', 5, 'Tap/Jazz/Tumbling')]):
            ids = [cl['id'] for cl in cat.classes if cat.fits(cl, age) and cls.split('/')[0].lower() in cl['en']['name'].lower()][:2]
            c.execute('INSERT INTO trials(parent,email,phone,dancer,age,week,notes,classes,lang,created,seed,status) VALUES(?,?,?,?,?,?,?,?,?,?,1,?)',
                      (p, p.split()[0].lower() + '@example.com', '(480) 555-01%02d' % (90 + i), d, age, '', '', json.dumps(ids),
                       'es' if 'Ejemplo' in p or 'Muestra' in p else 'en', iso(now() - dt.timedelta(days=i + 1)), 'new' if i < 2 else 'contacted'))
        c.execute("INSERT INTO audit(at,actor,action,detail) VALUES(?,?,?,?)", (iso(), 'system', 'load sample data', 'made-up families'))
        c.execute('COMMIT')
