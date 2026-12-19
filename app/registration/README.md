# Beehive Dance Studio: registration prototype (test mode)

A working prototype of online registration for Sample 6 (`samples/6-full`), built so the owners can
try it before choosing between this approach and a paid studio system (Jackrabbit and others; see
`research/registration-software.md`).

**Test mode only.** Payments are simulated and no card details are ever requested. The database holds
made-up sample families. Anything a visitor enters is deleted after 7 days.

## What it does

Parents (English and Spanish, using the site's own page design):

- `register-online.html` posts to `/app/{en|es}/register`. Classes fill up for real: a full class puts
  the dancer on the waitlist.
- The checkout page shows the registration fee plus the first month's tuition, with "Pay (test)", a
  simulated declined card and an autopay checkbox.
- A confirmation page shows the registration number (BDS-000nn), with a private family page link.
- `free-week.html` posts to `/app/{en|es}/trial`, and the studio sees the request.
- The class lists show live "spots left" and "Full · Waitlist" labels (`/app/api/availability`).

Studio office (`/app/admin`, one staff login):

- A dashboard with totals, the newest families and recent activity.
- Classes & rosters: capacity, attendance by date, medical notes, photo consent, emergency contacts,
  moving dancers off the waitlist, and roster CSV export.
- Families: details, dancers, payments and a balance for each family.
- Billing: create a month's tuition (autopay families are charged automatically), add $15 late fees
  and mark cash or check payments.
- Free week requests, with a status for each.
- Settings: prices, capacities, waiver version and data retention, plus a demo-data reset.

## How it runs

Python 3 standard library only: `http.server`, `sqlite3` in WAL mode and `hashlib` PBKDF2. There are
no third-party packages to patch.

| File | Purpose |
|------|---------|
| `server.py` | HTTP routes, validation, rate limits, sessions, CSRF |
| `store.py` | SQLite schema, prices, capacity and waitlist, billing |
| `views.py` | HTML; parent pages reuse the site's `register-online.html` as the frame |
| `seed.py` | Made-up sample families (names like "Sample", "Ejemplo", phones 555-01xx, @example.com) |
| `hashpw.py` | Makes the `BDS_ADMIN_HASH` value from a password read from stdin |

Environment variables:

- `BDS_SITE_DIR`: the built Sample 6 folder.
- `BDS_DATA_DIR`: where the database lives.
- `BDS_ORIGINS`: the site's origin, required. Form posts from any other origin are refused.
- `BDS_ADMIN_USER`: the staff username, default `owner`.
- `BDS_ADMIN_HASH`: the staff password hash.
- `PORT`: default 8081.

On the VPS it runs as the `regapp` service of the `beehive-samples` compose project. Traefik sends
`/app/*` on the Sample 6 host to it. The container runs as nobody on a read-only file system with no
Linux capabilities, and the database is in the `regdata` volume. The password hash is passed in the
project's environment at deploy time and is never committed.

## Security measures in the prototype

- Every value is HTML-escaped. The strict Content Security Policy allows no inline scripts.
  CSV exports are protected against formula injection.
- Staff sessions use an HttpOnly, SameSite=Strict, Secure cookie scoped to `/app` and expire after
  8 hours. Only a SHA-256 of the session token is stored. Every staff action is CSRF-checked.
- Form posts are checked for Origin and Referer, limited to 32 KB, and accept only url-encoded forms.
- Rate limits apply to posts, registrations, free-week requests and sign-in attempts.
- Parent links use unguessable tokens. Responses are `no-store` and `noindex`, and request logging is
  off because tokens appear in URLs.

## What changes before real families use it

1. **Payments:** Stripe Checkout, hosted by Stripe so card data never touches this server (PCI SAQ A),
   with Stripe customer IDs for autopay and webhooks to confirm payment.
2. **Email:** confirmation, receipt and waitlist emails through a transactional provider.
3. **Accounts:** two-step sign-in for owners, separate front-desk and teacher logins (teachers see only
   their own classes), and parent sign-in by emailed link.
4. **Medical notes:** encrypted at rest. Arizona's breach law (A.R.S. §18-551) covers medical
   information.
5. **Operations:** nightly encrypted off-site backups, uptime alerts, a real domain, and a privacy
   policy and data-retention policy the owners approve.
6. **Owner decisions:** class capacities, tuition for 5+ classes, the waiver text (reviewed by their
   lawyer), and whether the studio number can receive texts.
