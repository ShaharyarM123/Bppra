# 📋 BPPRA + Government Jobs Tracker

**100% FREE** — BPPRA aur Pakistan ki major government job websites track karne
wala auto-agent. Nayi job miltay hi **desktop popup + mobile push** (+
optional WhatsApp group alert).

## ✨ Features

- **9 sources** (har source par **uniform 3 retries**):
  | Source | Type | Status |
  |---|---|---|
  | FPSC (fpsc.gov.pk) | Free JSON API — federal jobs, **[Balochistan Quota]** direct | ✅ |
  | NJP (njp.gov.pk) | National Job Portal — `Quota= Balochistan` field | ✅ |
  | PPSC (ppsc.gop.pk) | Punjab jobs — ad PDF se **domicile/quota** check | ✅ |
  | BPSC (bpsc.gob.pk) | Balochistan PSC — ad se eligibility verify | ✅ |
  | KPPSC (kppsc.gov.pk) | KPK ads — sirf open/All-Pakistan quota wale | ✅ |
  | BPPRA official | bppra.gob.pk (site abhi partial down — 3 retries + fallback) | ⚠️ |
  | JobsCenter | jobscenter.pk/bppra-jobs (BPPRA backup) | ✅ |
  | Google News RSS + DuckDuckGo | Free APIs — BPPRA news/ads | ✅ |

- **Balochistan eligibility filter** — Punjab/KPK ke ads me sirf wo posts
  dikhte hain jo Balochistan walon ke liye apply-able hon
  (explicit nationwide eligibility / Balochistan quota). Unclear quota wali
  jobs bhi website aur alerts mein `Quota verify karein` ke saath aati hain.
- **Date range filter** — default last 7 days, custom from-to config me
- **Category tags** — IT, Finance, Admin/HR, Engineering, Support, Management
- **Contact auto-extract** — phone number + relevant person ka naam
- **Dedup (SQLite)** — distinct vacancy links keep hote hain
- **Notification cap** — ek run me zyada jobs = ek summary alert (spam nahi)

## 🚀 Setup (ek dafa)

```bat
install.bat          :: pip install (sab free packages)
run.bat              :: pehla run = baseline (purani jobs save, koi alert nahi)
install_schedule.bat :: har 30 minute auto-check (Task Scheduler)
```

## 🔔 Notifications

### 🖥️ Desktop popup
Config me `desktop: true` — bas. (Windows 10/11 toast)

### 📱 Mobile popup (ntfy.sh — free)
1. Phone par **ntfy** app install karein (Play Store / App Store)
2. App me topic subscribe karein: `bppra-gov-jobs-7a9f2k`
   (apna unique topic `config.yaml` me badlein — jo topic likha ho wahi)
3. Ab har nayi job ka push phone par aayega

### 💬 WhatsApp group (optional, free best-effort)
```bat
python main.py --wa-login    :: ek baar QR scan karein
```
Phir `config.yaml` me:
```yaml
whatsapp:
  enabled: true
  group_name: "Exact Group Name"
```
⚠️ Unofficial WhatsApp Web automation hai — rare case par restriction ho
sakti hai. Desktop + ntfy hamesha reliable rehte hain.

## Website alerts (Web Push)

1. Dependencies install karein aur agent ke folder mein `python -m notify.web_push init`
   chalayein. Yeh `data/web_push_vapid.pem` mein stable private key banata hai.
   Is file ko private rakhein aur redeploy par preserve karein.
2. `python api_server.py` se API start karein. Saath wale `webapp` folder mein
   `npm run dev` se site [http://localhost:5173](http://localhost:5173/) par chalegi.
3. Jobs feed mein **Enable job alerts** select karein. Supported browser par alert
   HireLoom tab band hone par bhi aa sakta hai. iOS/iPadOS 16.4+ par website ko
   Home Screen par add karke usi app se alerts enable karein.

Scraper ka pehla baseline run alerts skip karta hai. Baad mein 8 tak nayi jobs
par individual alerts aur 9 ya zyada par ek summary per enabled destination
send hoti hai. Transient delivery failures SQLite mein queue hote hain aur
agle runs par retry hote hain. Browser subscription se pehle save hui jobs
us browser ko push nahi hoti hain.

### Public deployment

- `webapp` mein `npm run build` chalayein aur `dist` HTTPS par serve karein.
  `/hireloom-sw.js` aur manifest site ke root par available hone chahiye.
- Usi public site par `/api/` ko Python API port `8787` par proxy karein.
  API `/api/` prefix accept karti hai. Same-origin proxy original `Host` header
  forward kare, ya API ko `HIRELOOM_WEB_ORIGIN=https://your-domain` dein.
  Separate HTTPS API ho to frontend build par `VITE_API_URL` aur backend
  par matching website origin `HIRELOOM_WEB_ORIGIN` set karein.
- API aur scheduled scraper ko same persistent SQLite file dein.
  `HIRELOOM_DB_PATH` se location set ki ja sakti hai. Production private key
  `HIRELOOM_VAPID_KEY_FILE` se set karein aur `HIRELOOM_VAPID_SUBJECT` ko
  apne real contact par rakhein, jaise `mailto:alerts@your-domain`.
- Ek persistent scheduler se `python main.py --watch` ya har 30 minutes
  `python main.py --run` chalayein. Linux host par `desktop: false` rakhein
  jab Windows toast ki zarurat na ho. Public HTTPS reverse proxy par
  subscription requests rate-limit karein.

## ⚙️ Config (config.yaml)

```yaml
filters:
  date_from: "2026-11-01"     # custom range (ya khali = last 7 days)
  date_to: "2026-11-26"
  balochistan_eligible_only: true   # sirf Balochistan-eligible posts
retries: 3                     # HAR source par 3 tries
schedule:
  interval_minutes: 30
```

## 📂 Commands

```bat
python main.py --run      :: ek full check (default)
python main.py --show     :: saved jobs ki list
python main.py --test     :: test notification bhejo
python main.py --wa-login :: WhatsApp QR login
```

## 🆓 Free of Cost — Summary

| Item | Cost |
|---|---|
| Python + sab libraries | ₹0 (open source) |
| FPSC/NJP/PPSC/BPSC/KPPSC official APIs/sites | ₹0 |
| Google News RSS / DuckDuckGo | ₹0 |
| ntfy.sh mobile push | ₹0 |
| Windows Task Scheduler | ₹0 (built-in) |
| Desktop toast (winotify) | ₹0 |
| WhatsApp Web automation | ₹0 |
| **Total** | **₹0** |

Koi paid API ❌ Koi hosting ❌ Koi database server ❌ Koi subscription ❌

## 📁 Structure

```
bppra-agent/
├── config.yaml           # Sab settings (dates, categories, notifications)
├── main.py               # Orchestrator
├── filters.py            # Date + category + Balochistan quota filter
├── storage.py            # SQLite dedup
├── scraper/
│   ├── retry.py          # Uniform 3-retry policy (sab sources par)
│   ├── extractor.py      # Contact number + person name
│   ├── bppra.py          # BPPRA sources
│   └── gov.py            # FPSC/NJP/PPSC/BPSC/KPPSC
├── notify/
│   ├── desktop.py        # Windows toast
│   ├── mobile.py         # ntfy.sh push
│   └── whatsapp.py       # WhatsApp group (optional)
├── install.bat           # Dependencies
├── run.bat               # Manual check
├── install_schedule.bat  # Har 30 minute auto
└── scheduled_run.bat     # Scheduler entry point
```
