# BPPRA Tracker (HireLoom)

Government job and BPPRA tender/notice tracking — one repo, two parts:

| Folder | What it is |
| --- | --- |
| `bppra-agent/` | Python agent — scrapers, SQLite storage, local API, notifications |
| `webapp/` | React + Vite site — Jobs, Notices and Live Scraping tabs |

## 1. Run the agent (`bppra-agent/`)

```bash
cd bppra-agent
pip install -r requirements.txt
python api_server.py      # local API -> http://127.0.0.1:8787
```

Refresh data:

```bash
python main.py              # scrape all sources once
python main.py --notices    # BPPRA tenders/notices only
python main.py --watch      # auto-refresh jobs + notices every 30 min
```

## 2. Run the website (`webapp/`)

```bash
cd webapp
npm install
npm run dev                 # http://localhost:5173
```

Vite proxies `/api` to `http://127.0.0.1:8787`, so the API server must be running first.

## Pages

- `/jobs/` — government jobs, search + source + category filter (Software / IT included)
- `/notices/` — BPPRA Tenders, EOI, RFP, PreQualification — definition for every link plus direct document URLs
- `/live-scraping/` — agent console, start button and live discovered job cards
- **🔔 Alerts tab** in the Jobs and Notices panels — create keyword rules (e.g. `software engineer, developer`); the moment the agent scrapes a matching new job/notice, an email goes out. Optional **Send to** field chooses the recipient (defaults to the site address). Jobs and Notices keep **separate** rules.
- Footer **📧 Job alerts on email** subscription box — a visitor enters their email and gets a digest on every new-jobs run (sent from your Gmail). Unsubscribe in one click.

## Gmail setup for alerts & email

Email is sent through Gmail SMTP (free, 500/day):

1. Turn on 2-Step Verification in your Google account
2. Create a 16-digit **App Password** at `myaccount.google.com/apppasswords`
3. Put it in `bppra-agent/.env` (template: `bppra-agent/.env.example`):
   `HIRELOOM_SMTP_USER=you@gmail.com` and `HIRELOOM_SMTP_PASSWORD=xxxxxxxx`
4. Alternatively set `bppra-agent/config.yaml` → `notifications.email.username`

Without SMTP the site still works: alerts are logged as *skipped* and the banner shows **Email not set**.

## Notes

- `bppra-agent/data/*.db` (SQLite) and `*.pem` (web-push private key) are **not tracked in the repo** — they are created automatically on first run.
- The notices feed is cached in `bppra-agent/data/bppra_notices.json`.

## Production build

```bash
cd webapp && npm run build   # output -> webapp/dist/
```
