# ShopSphere Rules

## Stack (Do Not Change Without Asking Me)

- **Frontend (`frontend/`):** React + Vite, JavaScript, Tailwind CSS, React Router, Axios, Recharts.
- **Backend (`backend/`):** Python 3.12, Flask app factory, Blueprints, SQLAlchemy, Flask-Migrate, Flask-JWT-Extended, Flask-Limiter, `python-dotenv`, `psycopg` 3, `gunicorn`, `pytest`.
- **Database:** PostgreSQL (Neon). Fast tests may use SQLite. Stock and checkout concurrency tests must use PostgreSQL.
- **Deploy (Phase 6 only):** One Docker web service on Render. Flask serves the built React app.

## Money and Orders

- Store all money as integer paise. Never use floating point for money.
- The server calculates every price, total, and discount. Never trust amounts from the browser.
- Order items keep a snapshot of product name and unit price.
- Stock must never go below zero. Checkout is one database transaction.
- Only the server changes order and payment status, using the allowed transitions in `docs/PLAN.md`.

## Security

- Never hardcode, print, log, or commit secrets. Read them from environment variables.
- Never ask me to paste secrets into chat. Use the `dev` branch for development and a disposable test database for tests. Never use the production database during development.
- Keep `.env` in `.gitignore`. Provide `.env.example` with placeholders only.
- Check login, role, and ownership on the server for every protected request. Hiding a button is not security.
- Public registration always creates a `User`. No request can set or change its own role.
- Validate all input. Never return password hashes or stack traces.
- Never store card numbers, CVV, or UPI PINs.

## Working Style

- Build only the phase I ask for. Do not start the next one.
- I am a student with basic Python and Java. Explain new concepts in simple English.
- After each phase: run tests, run the frontend build (once frontend exists), fix errors, update `docs/PROGRESS.md`, then list changed files and how I can test them.
  - `docs/PROGRESS.md` records what is done, what is unfinished, known problems, and the next step.
- Never claim something works unless you ran it. Say what you could not test.
- Never delete or weaken a test just to make it pass.
- Do not run `git push`. I will push myself.
- Windows 11 is the development machine. Shell scripts must use LF line endings.
