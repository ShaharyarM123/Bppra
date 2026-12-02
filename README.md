# BPPRA Tracker (HireLoom)

Government job aur BPPRA tender/notice tracking — ek hi repo me do hisse:

| Folder | Kya hai |
| --- | --- |
| `bppra-agent/` | Python agent — scrapers, SQLite storage, local API, notifications |
| `webapp/` | React + Vite site — Jobs, Notices aur Live Scraping tabs |

## 1. Agent chalayein (`bppra-agent/`)

```bash
cd bppra-agent
pip install -r requirements.txt
python api_server.py      # local API -> http://127.0.0.1:8787
```

Data refresh:

```bash
python main.py              # ek dafa sab sources scrape
python main.py --notices    # sirf BPPRA tenders/notices
python main.py --watch      # har 30 min jobs + notices auto refresh
```

## 2. Website chalayein (`webapp/`)

```bash
cd webapp
npm install
npm run dev                 # http://localhost:5173
```

Vite `/api` ko `http://127.0.0.1:8787` par proxy karta hai, is liye API pehle chal rahi honi chahiye.

## Pages

- `/jobs/` — government jobs, search + source + category filter (Software / IT bhi)
- `/notices/` — BPPRA Tenders, EOI, RFP, PreQualification — har link ki definition aur direct document URL ke saath
- `/live-scraping/` — agent console, start button aur live discovered job cards

## Notes

- `bppra-agent/data/*.db` (SQLite) aur `*.pem` (web-push private key) **repo me track nahi hote** — pehli baar chalane par apne aap ban jate hain.
- Notices feed `bppra-agent/data/bppra_notices.json` me cache hoti hai.

## Production build

```bash
cd webapp && npm run build   # output -> webapp/dist/
```
