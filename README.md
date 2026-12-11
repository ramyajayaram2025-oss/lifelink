# LifeLink – Emergency Blood Donor and Blood Supply Management System

**Every Drop Counts. Every Donor Matters.**

LifeLink connects verified hospitals with registered voluntary blood donors, using blood group and location matching. It is a college project built with Flask, SQLite and SQLAlchemy.

> LifeLink is not a medical service. A blood group match never confirms medical eligibility. Final compatibility and eligibility must always be confirmed by qualified healthcare professionals.

## Features

- **Donors:** register, log in, update availability, share an approximate location (optional), receive alerts, accept or decline requests, see badges and streaks.
- **Hospitals:** register, wait for administrator verification, post emergency requests, search donors, see responses, record donations.
- **Administrator:** verify hospitals, manage and flag accounts, view requests, verify donation records.
- **Recognition:** badges and streaks are calculated from **verified** donations only. Special recognition at 5 verified donations.

## Privacy and security

- Passwords are hashed. Sessions use secure cookies. Every form has a CSRF token.
- All inputs are validated on the server. Routes are protected by role.
- Only verified hospitals can post requests or search donors.
- Location sharing is optional and needs consent. Locations are rounded to about 1 km. Nothing is tracked continuously.
- Donor phone numbers are shown only to the hospital a donor has **accepted**. Search results show shortened names only.
- All demo data is fictional. Never enter real patient information.

## How location matching works

1. Blood group must match exactly.
2. Only donors marked available, with active unflagged accounts, are listed.
3. City and area are compared as text.
4. If a search location is added, donors who shared a location are filtered by distance. Others are kept only if they match by city or area.

## Run it on Windows (PowerShell)

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python init_db.py
python seed_demo.py
python app.py
```

Open http://127.0.0.1:5000

## Demo accounts (fictional)

| Role | Email | Password |
|---|---|---|
| Admin | admin@lifelink.test | Admin@12345 |
| Donor | donor1@lifelink.test (to donor8) | Donor@12345 |
| Hospital (verified) | hospital1@lifelink.test, hospital2@lifelink.test | Hospital@12345 |
| Hospital (pending) | hospital3@lifelink.test | Hospital@12345 |

Change these passwords before any real use.

## Run the tests

```powershell
pip install pytest
python -m pytest -q
```

## Future: real SMS alerts

Alerts are currently in-app, and `send_sms()` in `services/notification_service.py` only prints a masked demo message. To send real SMS: choose a provider, keep its API key in `.env`, call the provider inside `send_sms()`, and add an SMS opt-in checkbox for donors.

## Tech stack

Python, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, SQLite, HTML, CSS, JavaScript.