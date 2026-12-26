# CommCare Indicator Dashboard Server Template

A small server that reads weekly indicator reports from CommCare HQ, totals them against targets by site, and serves a one-page dashboard to staff. The CommCare key stays on the server; the browser only sees summaries. Data quality problems are listed next to the figures so they can be corrected at source. The template ships with fictional reports so it can be tried without a CommCare account.

## What it shows

- Progress against target for each indicator, broken down for women, girls, men and boys, for all sites or one site.
- Weekly achievement for any indicator, placed in the project calendar (project week, month and quarter counted from the project start date).
- Data quality flags: report dates missing, before the project start or in the future; sites not in the targets file; more than one report for a site in the same project week; totals that do not match the sum of the groups; negative values.

Only reports with a valid date and a known site are counted. When a site reports twice for one week, the latest report is used so totals are not doubled.

## Try it offline

Python 3.9 or later:

```
pip install -r requirements.txt
python make-fixtures.py
DASHBOARD_OFFLINE=true DASHBOARD_TODAY=2026-03-01 python server.py
```

Then open http://127.0.0.1:8080. The fictional reports contain four planted problems for the data quality panel.

## Connect to CommCare

1. Copy `.env.example` to `.env`, fill in the project space, account, a dedicated API key and the XMLNS of your reporting form, and run `chmod 600 .env`.
2. Describe your indicators in `config/indicators.json`. Each entry gives the path to the question group in the form (for example `indicators/ind_01`) and whether it holds women, girls, men and boys counts (`wgmb`) or a single count (`count`).
3. Put targets by site in `config/targets.json`. Site keys must match the site values the form submits.
4. Run `python server.py` and open the page.

## Endpoints

| Endpoint | Returns |
| --- | --- |
| `/` | The dashboard page |
| `/api/health` | Whether the server is running, its mode and the age of the cache; nothing about the project space or account |
| `/api/indicators` | The indicator and target configuration |
| `/api/dashboard-data` | Progress, weekly series and data quality flags. `?refresh=1` skips the cache; `?start=YYYY-MM-DD&end=YYYY-MM-DD` limits the period |

If CommCare cannot be reached, the server keeps showing the last good data with a warning. Errors are written to the server log without response bodies.

## Deploy on a server

`deploy/install.sh` creates a `dashboard` service user with no login shell, installs the app in `/opt/indicator-dashboard`, runs it with gunicorn on the loopback address under systemd, and adds an nginx site. The nginx file asks for a password before anyone sees the page and sets basic security headers. After installing, set the host name, create the password file, check the configuration with `nginx -t` and add HTTPS with certbot.

## Security notes

- Keep the API key in `.env` only, readable by root and the service user. Never put it in the page or in a repository.
- If CommCare lets you, restrict the key to the server's IP address.
- Use HTTPS and the password prompt before sharing the address.
- Revoke and replace the key if it has ever been pasted into a chat, an email or a shared document.

## Licence and citation

Released under the MIT License. Citation details are in `CITATION.cff`.
