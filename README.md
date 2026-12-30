<h2 align="center">
  IdeaForge: Software Idea Evaluator
  <img src="./assets/logo.png" alt="project logo">
</h2>

## Table of Contents
- [Overview](#overview)
- [Project Structure](#project-structure)
- [Prerequisites & Setup](#prerequisites--setup)
- [Running Locally](#running-locally)
- [How to Use (Step-by-Step)](#how-to-use-step-by-step)
- [Running Tests](#running-tests)
- [Configuration Reference](#configuration-reference)
- [Database Management](#database-management)
- [AI Integration](#ai-integration)
- [Troubleshooting](#troubleshooting)
- [License](#license)
- [Acknowledgements](#acknowledgements)

## Overview
**IdeaForgeAI** is a Flask web app built for developers, founders, and students who want quick, structured feedback on their software project ideas. You type in a title and a description, the app checks that it is actually a software idea, runs it through the Groq LLM API to score it across eight criteria, and outputs a **POML** (Prompt Orchestration Markup Language) JSON file. You can copy that JSON straight into your favorite AI coding tool to kickstart your MVP.

Here is what is inside:
- **User accounts:** Sign up with email verification, log in, log out via POST, hashed passwords (Werkzeug/scrypt), server-side sessions, and case-insensitive unique usernames and emails.
- **Idea validation:** Length checks, repetition filters, keyword checks, non-software filters, and optional AI checks.
- **Scoring:** Rates 8 factors from 0 to 10 (innovation, market demand, feasibility, scalability, monetization potential, team/resource availability, time to market, and future trends).
- **POML generation:** Outputs structured JSON that you can inspect and copy from the POML page.
- **Dashboard:** Shows your recent ideas, totals, averages, and highest score, plus pages to list, view, and delete entries.
- **Favorites:** Star or unstar ideas via AJAX and browse them on their own page.
- **Comparison:** Put 2 to 4 ideas side by side and see which one comes out on top.
- **Statistics:** Breaks down your average, highest, and lowest scores, averages per factor, best/worst ideas, and a full ranked list.
- **Security:** Email verification before login, hashed single-use tokens, CSRF protection on state-changing requests, autoescaped Jinja2 templates, HttpOnly/SameSite cookies, session rotation on login, rate limiting on auth/evaluation/verification routes, security headers, and debug mode off by default. Check [SECURITY.md](SECURITY.md) for details.
- **UI:** Dark "aurora glass" styling with a floating top nav, serif display headings, animated score rings, responsive cards and tables, toast notifications, and a custom CSS design system (Bootstrap Icons + Google Fonts).

## Project Structure
```
IdeaForgeAI/
├── app.py                       # Flask app: routes, DB helpers, validation, AI calls, scoring
├── conftest.py                  # Pytest fixtures (temp SQLite DB, test client, CSRF helpers)
├── requirements.txt             # Pinned runtime dependencies
├── requirements-dev.txt         # Runtime deps + pytest
├── .env.example                 # Template for environment variables (copy to .env)
├── .gitignore                   # Ignores .venv, .env, __pycache__, *.db, caches, etc.
├── LICENSE                      # MIT License
├── README.md                    # This file
├── SECURITY.md                  # Security review findings, fixes, and reproduction steps
├── Contributing.md              # Contribution guidelines
├── Prompt                       # Prompt template to feed generated POML into an AI agent
├── assets/
│   └── logo.png                 # Project logo used in README
├── static/
│   ├── css/premium.css          # Custom design system (layout, components, responsive rules)
│   └── js/premium.js            # Nav, password reveal, compare, favorite, POML copy, toasts
├── templates/
│   ├── base.html                # Top-nav layout, flash toasts, CSRF meta tag, asset includes
│   ├── index.html               # Landing page
│   ├── login.html               # Login form
│   ├── register.html            # Registration form
│   ├── verify_email_sent.html   # Check-your-email page + resend form
│   ├── dashboard.html           # Dashboard summary + recent ideas
│   ├── evaluate.html            # Idea submission form
│   ├── my_ideas.html            # Idea list with compare + delete actions
│   ├── view_idea.html           # Idea detail, factor scores, favorite toggle, delete
│   ├── view_poml.html           # POML viewer + copy-to-clipboard
│   ├── favorites.html           # Favorited ideas list
│   ├── compare.html             # Side-by-side comparison
│   ├── statistics.html          # Analytics dashboard
│   ├── 400.html                 # Bad request error page
│   ├── 404.html                 # Not found error page
│   ├── 413.html                 # Payload too large error page
│   └── 500.html                 # Server error page
└── tests/
    ├── test_routes.py           # Route/status/rendering tests
    ├── test_scoring.py          # Normalization, scoring, validation tests
    ├── test_poml.py             # JSON extraction, POML generation, persistence tests
    ├── test_security.py         # CSRF, headers, XSS escaping, config tests
    └── test_email_verification.py # Email verification, tokens, SMTP, migration tests
```

The SQLite database `idea_evaluator.db` is created next to `app.py` the first time you run the app. It is already listed in `.gitignore`.

## Prerequisites & Setup
- **Python 3.10 or higher** (tested on Python 3.15)
- **pip** and the standard **venv** module
- A **Groq API key** (free tier at [console.groq.com](https://console.groq.com)). You need this for scoring and POML generation. The app will still boot without it, but evaluations won't run.

### 1. Clone the repository
```bash
git clone https://github.com/CyberForgeEx/IdeaForgeAI.git
cd IdeaForgeAI
```

### 2. Create and activate a virtual environment
Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```
If you plan to run the test suite, install the dev requirements instead:
```bash
pip install -r requirements-dev.txt
```

### 4. Configure environment variables
Copy the example file and add your own keys:
```bash
cp .env.example .env        # Windows: copy .env.example .env
```
Edit `.env`:
```dotenv
FLASK_SECRET_KEY=<long random string>   # generate: python -c "import secrets; print(secrets.token_hex(32))"
APP_BASE_URL=http://127.0.0.1:5000      # public base URL used in verification emails
GROQ_API_KEY=<your Groq API key>
FLASK_DEBUG=0                           # set to 1 only while developing
SESSION_COOKIE_SECURE=0                 # set to 1 when serving over HTTPS
```
Never commit `.env` to git. If you leave `FLASK_SECRET_KEY` blank, the app makes up a temporary key on startup and logs a warning (meaning active sessions reset whenever you restart).

### 5. Configure email delivery (required for registration)
To send verification emails, you need one provider configured. Free HTTPS API providers are the easiest choice, especially on free PythonAnywhere accounts where outbound SMTP to non-Gmail hosts is blocked:

- **Brevo** (free tier, recommended): Sign up at brevo.com, verify a sender address under **Senders, Domains & Dedicated IPs → Senders**, and create an API v3 key (starts with `xkeysib-`) under **SMTP & API → API Keys**.
  Add these to `.env`:
  ```dotenv
  BREVO_API_KEY=xkeysib-...
  MAIL_FROM=your-verified-sender@example.com
  MAIL_FROM_NAME=IdeaForge AI
  ```
  Note: The Brevo **SMTP key** (`xsmtpsib-...`) and SMTP login do not work with the v3 API endpoint.
- **Resend**: `RESEND_API_KEY=re_...` + `MAIL_FROM=...`
- **Mailjet**: `MAILJET_API_KEY=...`, `MAILJET_API_SECRET=...` + `MAIL_FROM=...`
- **Mailgun**: `MAILGUN_API_KEY=...`, `MAILGUN_DOMAIN=...` + `MAIL_FROM=...`
- **SendGrid / Elastic Email / Mailtrap / Postmark**: Check `.env.example` for the exact variable names.
- **SMTP** (local dev or paid PythonAnywhere accounts): `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_SENDER`, `MAIL_USE_TLS`.

Check which provider is active and send yourself a test email:
```bash
flask --app app mail-status
flask --app app send-test-email you@example.com
```

## Running Locally
```bash
python app.py
```
Head to **http://127.0.0.1:5000/** in your browser.

You can also use the Flask CLI:
```bash
flask --app app run
```
Debug mode is **off by default**. Turn it on locally with `FLASK_DEBUG=1` (or `flask --app app --debug run`).

## How to Use (Step-by-Step)

1. **Sign up and verify your email.**
   Go to `/register`, pick a username (3 to 30 characters; letters, numbers, `.`, `_`, `-`), enter a real email, and set a password (at least 10 characters with at least one letter and one number). Check your inbox for the verification link and open `/verify-email/<token>` to activate your account. You cannot log in at `/login` until you verify. If the email didn't arrive, request another one at `/verify-email`.

2. **Submit an idea.**
   Open **Evaluate Idea** (`/evaluate`) and fill in:
   - **Idea Title:** At least 10 characters.
   - **Idea Description:** 50 to 3000 characters explaining the problem, target users, and main features.

3. **Validation.**
   The app checks that your submission sounds like a real software or tech project. It flags inputs that are too short, too long, repetitive, missing tech terms, or describing a non-software business (like a bakery). If it has suggestions for fixing your submission, they show up as a flash message.

4. **How scoring works.**
   Each of the eight factors gets a score from **0 to 10**: innovation, market demand, feasibility, scalability, monetization potential, team/resource availability, time to market, and future trends. Every factor comes with a brief explanation. The **overall score** is the average of all eight scores rounded to one decimal place. Values are clamped between 0 and 10 before saving.

5. **Check your results.**
   After scoring finishes, you land on `/idea/<id>`, where you can read the overall score, your original description, and the breakdown table for all eight factors.

6. **View, copy, and use the POML.**
   When POML generation works, click **View POML** to open `/poml/<id>` and see the formatted JSON. Hit **Copy to Clipboard** to grab it. To turn that JSON into working code, paste the repo's [`Prompt`](Prompt) file as the system prompt in an AI coding agent (such as [EMERGENT](https://app.emergent.sh/home)) and provide your POML JSON when prompted.

7. **Manage your ideas.**
   - **My Ideas** (`/ideas`): Browse and delete entries, or pick 2 to 4 to compare.
   - **Favorites** (`/favorites`): Star ideas directly from their detail page.
   - **Compare** (`/compare?ids=1&ids=2`): Put ideas side by side and compare every factor.
   - **Statistics** (`/statistics`): Check your average, highest, and lowest scores, per-factor averages, best/worst ideas, and a full ranked list.

## Running Tests
Install the dev dependencies and run pytest:
```bash
pip install -r requirements-dev.txt
pytest
```
Or point directly to the virtual environment's Python:
```bash
.\.venv\Scripts\python.exe -m pytest        # Windows
.venv/bin/python -m pytest                  # macOS / Linux
```
Each test spins up its own temporary SQLite database and mocks the Groq API, so you don't need network access or real API keys. The suite covers routes, bad/empty payloads, scoring math, validation rules, POML JSON extraction, CSRF checks, XSS escaping, error pages, and the email verification flow (hashed single-use tokens, expiry, resends, blocking unverified logins, SMTP delivery, and legacy DB migrations).

## Configuration Reference
| Variable | Required | Description |
| :--- | :---: | :--- |
| `FLASK_SECRET_KEY` | Recommended | Session signing key. Falls back to a random key per process if missing. |
| `APP_BASE_URL` | For email links | Public base URL used in verification emails (never read from the Host header). |
| `BREVO_API_KEY` / `RESEND_API_KEY` / `MAILJET_API_KEY`+`MAILJET_API_SECRET` / `MAILGUN_API_KEY`+`MAILGUN_DOMAIN` / `SENDGRID_API_KEY` / `ELASTICEMAIL_API_KEY` / `MAILTRAP_API_TOKEN` / `POSTMARK_SERVER_TOKEN` | For email verification | HTTPS email provider. Set up just one; the app detects it automatically. |
| `MAIL_FROM` / `MAIL_FROM_NAME` | For API providers | Verified sender address and display name for outgoing emails. |
| `MAIL_PROVIDER` | No | Explicitly pick a provider (`brevo`, `resend`, `mailjet`, `mailgun`, `sendgrid`, `elasticemail`, `mailtrap`, `postmark`, `smtp`). |
| `MAIL_SERVER` | For SMTP | SMTP host address. |
| `MAIL_PORT` | No | SMTP port (defaults to `587`). |
| `MAIL_USE_TLS` / `MAIL_USE_SSL` | No | TLS/SSL toggles (defaults to `1` / `0`). |
| `MAIL_USERNAME` / `MAIL_PASSWORD` / `MAIL_SENDER` | No | SMTP login credentials and From address. |
| `TRUSTED_HOSTS` | Recommended in production | Comma-separated list of allowed Host headers. |
| `EMAIL_VERIFICATION_TTL_HOURS` | No | Hours before a verification token expires (defaults to `24`). |
| `GROQ_API_KEY` | For AI features | Groq API key for validation, scoring, and POML output. |
| `FLASK_DEBUG` | No | Set to `1` to enable the Flask debugger. Off by default. |
| `SESSION_COOKIE_SECURE` | No | Set to `1` to mark session cookies Secure (use this behind HTTPS). |

You can also tweak these constants inside `app.py`: `GROQ_MODEL` (defaults to `openai/gpt-oss-20b`), `GROQ_API_URL`, `TIMEZONE_OFFSET` (defaults to UTC+4), and `DATABASE`.

## Database Management
The SQLite database lives at `idea_evaluator.db` and initializes on startup with these tables:
- `users`: id, username (unique), email (unique, case-insensitive), password_hash, created_at, last_login, email_verified, verification_token_hash (SHA-256; raw tokens are never saved), verification_token_expires, email_verified_at.
- `ideas`: id, user_id, title, description, overall_score, evaluation_data (JSON), poml_data (JSON), created_at, updated_at.
- `evaluation_factors`: id, idea_id, factor_name, score, analysis (normalized copy of factor scores).
- `favorites`: id, user_id, idea_id, created_at (unique per user/idea).

Foreign keys are enforced (`PRAGMA foreign_keys = ON`), so deleting an idea automatically removes its factor rows and favorites.

## AI Integration
- **Validation** (`validate_idea_with_ai`): Asks Groq if the submission is a genuine software project. Skipped if `GROQ_API_KEY` is missing or the request fails (basic keyword validation still runs).
- **Evaluation** (`evaluate_idea_with_ai`): Pulls back the eight factor scores and short analyses, then normalizes and clamps the values.
- **POML generation** (`generate_poml_with_ai`): Generates a JSON POML document (authored as "IDEAFORGE").
- **Error handling**: Fenced or messy JSON gets cleaned up and validated. Failed API calls show a clear flash message and are never saved as valid POML.

## Troubleshooting
- **"Groq API key not configured"**: Add `GROQ_API_KEY` to `.env` and restart the server.
- **Evaluation fails with an API error**: Double-check your key, Groq quota/credits, and internet connection. The exact error shows up in the flash message.
- **"Please verify your email address before logging in"**: Click the link sent when you signed up, or request a fresh one at `/verify-email`.
- **No verification email arrives**: Run `flask --app app mail-status` to make sure a provider is active, then check your app logs (on PythonAnywhere: `/var/log/<domain>.error.log`). If needed, print a link manually with `flask --app app verify-link user@example.com` or verify the account directly with `flask --app app verify-user user@example.com`.
- **Verification link invalid or expired**: Links last 24 hours and only work once. Ask for a new one at `/verify-email`.
- **Sessions reset on restart**: Set a fixed `FLASK_SECRET_KEY` in `.env`.
- **`ModuleNotFoundError`**: Make sure your virtual environment is active and run `pip install -r requirements.txt`.
- **`python: command not found`**: Try `python3` or use the full path to your Python binary.
- **Port 5000 already in use**: Run `flask --app app run --port 5001` or stop whatever is currently using port 5000.
- **CSRF 400 errors**: The form was sent without a valid session token. Refresh the page and try again (tokens are added automatically to forms and the favorite AJAX call).
- **Database errors after schema changes**: Delete `idea_evaluator.db` and restart so the tables rebuild cleanly.

## License
This project uses the **MIT License**. See [LICENSE](LICENSE) for details.
Copyright (c) 2025 Vasan Dilaksan.

## Acknowledgements
- [Flask](https://flask.palletsprojects.com/) for the web framework.
- [Groq](https://groq.com/) for the LLM API.
- [Bootstrap Icons](https://icons.getbootstrap.com/) and [Google Fonts](https://fonts.google.com/) (Manrope, Instrument Serif) for the UI.
- The [Python](https://www.python.org/) community for the ecosystem.

Thanks for using IdeaForge!
