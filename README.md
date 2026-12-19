# Beehive Dance Studio: sample websites

Six complete sample websites for Beehive Dance Studio's new site, each in a
different design. Each folder in `sites/` is a standalone static site.

| Site | Folder | Address |
|------|--------|---------|
| Bella Ballet style | `sites/bella` | https://bds-bella.148-230-82-109.sslip.io |
| TDC Wilmington style | `sites/tdc` | https://bds-tdc.148-230-82-109.sslip.io |
| Miller Street style | `sites/miller` | https://bds-miller.148-230-82-109.sslip.io |
| DC Dance of LA style | `sites/dcla` | https://bds-dcla.148-230-82-109.sslip.io |
| Combined (owners' picks) | `sites/combo` | https://bds-combo.148-230-82-109.sslip.io |
| Full features | `sites/full` | https://bds-full.148-230-82-109.sslip.io |

These are drafts for the studio owners to review. Reviews, the owners' note,
the registration link and a few facts are labeled placeholders.

## How it runs

`docker-compose.yml` runs on a Hostinger VPS that already has Traefik. A
one-off `fetch` container clones this repo into a shared volume, and five
`nginx:alpine` containers each serve one site. Traefik routes each hostname to
its container and gets a Let's Encrypt certificate.

To publish changes: push to `main`, then redeploy (or "Update") the Docker
project in Hostinger so `fetch` runs again.

This repo is generated from the private source repo. Edit the sites there and
regenerate this copy rather than editing it by hand.
