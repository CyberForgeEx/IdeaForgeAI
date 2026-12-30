<h2 align="center">
  IdeaForge: AI-Powered Software Idea Evaluator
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
**IdeaForgeAI** is a Python/Flask/Jinja2 web application that helps entrepreneurs,
developers, and students evaluate software project ideas. You submit an idea
(title + description); the app validates that it is a genuine software/technology
idea, evaluates it with the Groq LLM API across eight scoring factors, and
generates a **POML** (Prompt Orchestration Markup Language) JSON document that you
can copy into AI coding platforms to start building the MVP.

The app includes:
- **User accounts** — registration with email verification, login, POST logout, hashed passwords (Werkzeug/scrypt), server-side sessions, case-insensitive unique usernames/emails.
- **Idea validation** — length checks, repetition detection, keyword checks, non-software filters, and optional AI validation.
- **AI evaluation** — 8 factors scored 0–10: innovation, market demand, feasibility, scalability, monetization potential, team/resource availability, time to market, future trends.
- **POML generation** — structured JSON produced by the AI and viewable/copyable from the POML page.
- **Dashboard & management** — recent ideas, totals, averages, best score; list, view, delete ideas.
- **Favorites** — star/unstar ideas via AJAX and view them on a dedicated page.
- **Comparison** — compare 2–4 ideas side by side, with a highest-scoring winner card.
- **Statistics** — average/highest/lowest scores, per-factor averages, best/worst idea, ranked list.
- **Security** — email verification required before login, hashed single-use verification tokens, CSRF protection on state-changing requests, autoescaped Jinja2 templates, HttpOnly/SameSite session cookies, session rotation on login, login/registration/evaluation/verification rate limiting, security headers, debug mode off by default. See [SECURITY.md](SECURITY.md) for the review and reproduction guide.
- **UI** — premium dark "aurora glass" interface: floating top navigation, editorial serif display type, animated score rings, responsive card/table views, toast notifications, and a custom CSS design system (Bootstrap Icons + Google Fonts).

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
│   ├── css/premium.css          # Custom premium design system (layout, components, responsive rules)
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

The SQLite database `idea_evaluator.db` is created automatically next to
`app.py` on first run and is git-ignored.

## Prerequisites & Setup
- **Python 3.10 or higher** (tested on Python 3.15)
- **pip** and the standard **venv** module
- A **Groq API key** (free tier available at [console.groq.com](https://console.groq.com)) — required for AI evaluation and POML generation. Without it the app runs, but evaluation cannot complete.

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
For running tests, install the dev requirements instead:
```bash
pip install -r requirements-dev.txt
```

### 4. Configure environment variables
Copy the example file and fill in your values:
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
`.env` is git-ignored — never commit it. If `FLASK_SECRET_KEY` is unset, the app
generates a random per-process key and logs a warning (sessions reset on restart).

### 5. Configure email delivery (required for registration)
Email verification needs one provider. Pick a free HTTPS API provider — these work
on PythonAnywhere free accounts, where outbound SMTP to non-Gmail hosts is blocked:

- **Brevo** (free tier, recommended): create an account at brevo.com, verify a
  sender address under **Senders, Domains & Dedicated IPs → Senders**, then under
  **SMTP & API → API Keys** generate an API v3 key (starts with `xkeysib-`).
  Add to `.env`:
  ```dotenv
  BREVO_API_KEY=xkeysib-...
  MAIL_FROM=your-verified-sender@example.com
  MAIL_FROM_NAME=IdeaForge AI
  ```
  The Brevo **SMTP key** (`xsmtpsib-...`) and SMTP login are not accepted by the
  API v3 endpoint, and PythonAnywhere free accounts block outbound SMTP anyway.
- **Resend**: `RESEND_API_KEY=re_...` + `MAIL_FROM=...`
- **Mailjet**: `MAILJET_API_KEY=...`, `MAILJET_API_SECRET=...` + `MAIL_FROM=...`
- **Mailgun**: `MAILGUN_API_KEY=...`, `MAILGUN_DOMAIN=...` + `MAIL_FROM=...`
- **SendGrid / Elastic Email / Mailtrap / Postmark**: see `.env.example`.
- **SMTP** (paid PythonAnywhere accounts or local development): `MAIL_SERVER`,
  `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_SENDER`, `MAIL_USE_TLS`.

Check the active provider and send a test message:
```bash
flask --app app mail-status
flask --app app send-test-email you@example.com
```

## Running Locally
```bash
python app.py
```
Open **http://127.0.0.1:5000/** in your browser.

Alternatively use the Flask CLI:
```bash
flask --app app run
```
The debugger is **off by default**; enable it only for local development with
`FLASK_DEBUG=1` (or `flask --app app --debug run`).

## How to Use (Step-by-Step)

1. **Create an account and verify your email.**
   Open `/register`, choose a username (3–30 characters; letters, numbers, `.`, `_`, `-`),
   a valid email, and a password of at least 10 characters containing at least one letter
   and one number. After submitting, a verification link is emailed to you. Open
   `/verify-email/<token>` to activate the account, then log in at `/login`. Unverified
   accounts cannot log in; use `/verify-email` to resend a link.

2. **Submit an idea.**
   Go to **Evaluate Idea** (`/evaluate`). Enter:
   - **Idea Title** — at least 10 characters.
   - **Idea Description** — 50–3000 characters describing the problem, target users, and key features.

3. **Validation.**
   The idea must look like a software/technology project. You will be told if the
   title/description is too short or long, overly repetitive, missing technology
   keywords, or appears to be a non-software business (e.g., a bakery). If
   suggestions are available, they are shown as a flash message.

4. **Understand the scoring.**
   The AI scores each of eight factors from **0 to 10**:
   innovation, market demand, feasibility, scalability, monetization potential,
   team/resource availability, time to market, and future trends. Each factor has a
   short analysis. The **overall score** is the mean of the factor scores, rounded
   to one decimal place (0–10). Scores are validated and clamped to 0–10 before
   being stored.

5. **Review the result.**
   After evaluation you are redirected to `/idea/<id>`, which shows the overall
   score, the description, and a table of factor scores with analyses.

6. **Generate, copy, and use POML.**
   If POML generation succeeds, a **View POML** button opens `/poml/<id>`, showing
   pretty-printed JSON. Click **Copy to Clipboard** to copy it. To turn the POML into
   code, use the repository's [`Prompt`](Prompt) file as the system prompt in an AI
   coding agent (for example [EMERGENT](https://app.emergent.sh/home)) and paste the
   POML JSON when asked.

7. **Manage ideas.**
   - **My Ideas** (`/ideas`): view and delete ideas; select 2–4 and compare.
   - **Favorites** (`/favorites`): star ideas from the idea detail page.
   - **Compare** (`/compare?ids=1&ids=2`): side-by-side scores and factor breakdown.
   - **Statistics** (`/statistics`): average/highest/lowest scores, factor averages,
     best/worst idea, and a ranked list.

## Running Tests
Install dev dependencies, then run:
```bash
pip install -r requirements-dev.txt
pytest
```
or with the virtual environment interpreter directly:
```bash
.\.venv\Scripts\python.exe -m pytest        # Windows
.venv/bin/python -m pytest                  # macOS / Linux
```
The suite uses an isolated temporary SQLite database per test and mocks the Groq
API — no real API calls or network access are needed. It covers all routes,
invalid/empty payloads, scoring normalization and rounding, validation rules,
POML JSON extraction and generation, CSRF protection, XSS escaping, error pages,
and the email-verification flow (hashed single-use tokens, expiry, resend,
unverified-login blocking, SMTP sending, and legacy DB migration).

## Configuration Reference
| Variable | Required | Description |
| :--- | :---: | :--- |
| `FLASK_SECRET_KEY` | Recommended | Session signing key. Random per-process key is used if unset. |
| `APP_BASE_URL` | For email links | Public base URL used in verification emails (never derived from Host). |
| `BREVO_API_KEY` / `RESEND_API_KEY` / `MAILJET_API_KEY`+`MAILJET_API_SECRET` / `MAILGUN_API_KEY`+`MAILGUN_DOMAIN` / `SENDGRID_API_KEY` / `ELASTICEMAIL_API_KEY` / `MAILTRAP_API_TOKEN` / `POSTMARK_SERVER_TOKEN` | For email verification | HTTPS email provider. Configure exactly one; provider is auto-detected. |
| `MAIL_FROM` / `MAIL_FROM_NAME` | For API providers | Verified sender address and display name used in verification emails. |
| `MAIL_PROVIDER` | No | Force a provider instead of auto-detecting (`brevo`, `resend`, `mailjet`, `mailgun`, `sendgrid`, `elasticemail`, `mailtrap`, `postmark`, `smtp`). |
| `MAIL_SERVER` | For SMTP | SMTP host. |
| `MAIL_PORT` | No | SMTP port (default `587`). |
| `MAIL_USE_TLS` / `MAIL_USE_SSL` | No | TLS/SSL toggles (defaults `1` / `0`). |
| `MAIL_USERNAME` / `MAIL_PASSWORD` / `MAIL_SENDER` | No | SMTP credentials and From address (for SMTP). |
| `TRUSTED_HOSTS` | Recommended in production | Comma-separated allowed Host headers. |
| `EMAIL_VERIFICATION_TTL_HOURS` | No | Verification token lifetime in hours (default `24`). |
| `GROQ_API_KEY` | For AI features | Groq API key for validation, evaluation, and POML generation. |
| `FLASK_DEBUG` | No | `1` enables the Flask debugger. Default off. |
| `SESSION_COOKIE_SECURE` | No | `1` marks the session cookie Secure (use behind HTTPS). |

Constants in `app.py` you may adjust: `GROQ_MODEL` (default `openai/gpt-oss-20b`),
`GROQ_API_URL`, `TIMEZONE_OFFSET` (default UTC+4), and `DATABASE`.

## Database Management
SQLite database at `idea_evaluator.db` (created on startup). Tables:
- `users` — id, username (unique), email (unique, case-insensitive), password_hash, created_at, last_login, email_verified, verification_token_hash (SHA-256; raw token never stored), verification_token_expires, email_verified_at.
- `ideas` — id, user_id, title, description, overall_score, evaluation_data (JSON), poml_data (JSON), created_at, updated_at.
- `evaluation_factors` — id, idea_id, factor_name, score, analysis (normalized copy of factor scores).
- `favorites` — id, user_id, idea_id, created_at (unique per user/idea).

Foreign key enforcement is enabled (`PRAGMA foreign_keys = ON`) so deleting an
idea cascades to its factors and favorites.

## AI Integration
- **Validation** (`validate_idea_with_ai`): asks Groq whether the idea is a legitimate software project; skipped when `GROQ_API_KEY` is unset or on request failure (keyword validation still applies).
- **Evaluation** (`evaluate_idea_with_ai`): requests the eight factor scores and analyses, then normalizes and clamps them.
- **POML generation** (`generate_poml_with_ai`): requests a JSON POML document (authored as "IDEAFORGE").
- **Resilience**: malformed or fenced JSON responses are extracted and validated; API failures surface as user-friendly flash messages and are never stored as if they were valid POML.

## Troubleshooting
- **"Groq API key not configured"** — add `GROQ_API_KEY` to `.env` and restart the server.
- **Evaluation fails with an API error** — check your key, Groq quota/credits, and network connectivity. The error text is shown in the flash message.
- **"Please verify your email address before logging in"** — open the link sent at registration, or resend it from `/verify-email`.
- **No verification email arrives** — run `flask --app app mail-status` to confirm a provider is configured, then check the app log (PythonAnywhere: `/var/log/<domain>.error.log`). Configure a provider from the list above. As an admin fallback you can print a link with `flask --app app verify-link user@example.com` or mark the account verified with `flask --app app verify-user user@example.com`.
- **Verification link invalid/expired** — links expire after 24 hours and work once; request a new one from `/verify-email`.
- **Sessions reset on every restart** — set a persistent `FLASK_SECRET_KEY` in `.env`.
- **`ModuleNotFoundError`** — activate the virtual environment and run `pip install -r requirements.txt`.
- **`python: command not found`** — try `python3` or the full path to your Python executable.
- **Port 5000 already in use** — start with `flask --app app run --port 5001` or stop the process using port 5000.
- **CSRF 400 errors** — the page was submitted without a valid session token; reload the page and try again (the token is included in forms and the favorite AJAX request automatically).
- **Database errors after schema changes** — delete `idea_evaluator.db` and restart to recreate the tables.

## License
This project is licensed under the **MIT License** — see [LICENSE](LICENSE).
Copyright (c) 2025 Vasan Dilaksan.

## Acknowledgements
- [Flask](https://flask.palletsprojects.com/) for the lightweight web framework.
- [Groq](https://groq.com/) for AI API integration.
- [Bootstrap Icons](https://icons.getbootstrap.com/) and [Google Fonts](https://fonts.google.com/) (Manrope, Instrument Serif) for the UI.
- The [Python](https://www.python.org/) community for robust libraries.

Thank you for using IdeaForge! 🚀
