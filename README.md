# Hello World Platform

React site + FastAPI APIs with login, running on Cloudflare (Workers + D1), deployed from GitHub Actions.

```
backend/    FastAPI on a Cloudflare Python Worker, users stored in D1
frontend/   React (Vite) served as a Cloudflare Worker with static assets
.github/workflows/deploy.yml   test -> build -> deploy
```

## The APIs

| Endpoint | Access | Returns |
|---|---|---|
| `GET /api/hello` | public | Hello, World! |
| `GET /api/hello/greet/{name}` | public | Hello, {name}! |
| `GET /api/hello/me` | logged-in, verified user | personal greeting |
| `POST /api/hello/custom` | logged-in, verified user | `{greeting}, {you}!` |
| `GET /api/hello/admin` | admin role | admin greeting |
| `POST /api/auth/register` | public | creates user, issues verification token |
| `POST /api/auth/verify` | public | verifies email with the token |
| `POST /api/auth/resend-verification` | public | issues a fresh token |
| `POST /api/auth/login` | public | returns a 1-hour JWT bearer token |
| `GET /api/auth/me` | logged-in | current user |

Interactive docs are at `/docs` on the API Worker.

## Start a new project from this scaffold

`scripts/new_project.py` creates a Cloudflare API token and D1 database, copies this repo,
creates the new GitHub repo with its secrets, and pushes to deploy.

One-time setup, on your own computer:

1. Install Git, Python 3.8+ and the [GitHub CLI](https://cli.github.com).
2. `gh auth login`, then `gh auth refresh -s workflow`.
3. In Cloudflare: My Profile > API Tokens > Create Token > **Create Additional Tokens**. Note your account ID.
4. `python3 scripts/new_project.py --setup` checks both connections without creating a project.

Later, from the folder where you keep projects:

```bash
python3 path/to/hello-world-platform/scripts/new_project.py my-app
```

The Cloudflare token from step 3 can create other tokens. It is saved in
`~/.config/new-cf-project/`; never commit it or share it.

The steps below are for setting up this repo by hand.

## One-time Cloudflare setup

```bash
cd backend
npx wrangler login
npx wrangler d1 create hello-world-db          # copy the database_id into backend/wrangler.jsonc
npx wrangler d1 migrations apply hello-world-db --remote
npx wrangler secret put JWT_SECRET              # 32+ random chars, e.g. `openssl rand -base64 48`
```

Admins: put comma-separated emails in `ADMIN_EMAILS` (wrangler.jsonc `vars`); those
addresses get the admin role when they register.

## Run locally

```bash
# API  (needs uv: https://docs.astral.sh/uv)
cd backend
cp .dev.vars.example .dev.vars
npx wrangler d1 migrations apply hello-world-db --local
uv run pywrangler dev                           # http://localhost:8787

# Web (second terminal)
cd frontend
npm install
npm run dev                                     # http://localhost:5173, proxies /api
```

With `EXPOSE_VERIFICATION_TOKEN=true` (set in `.dev.vars.example`) the register page shows a
"verify this account now" link, so you can test without email.

Backend tests (use SQLite as a stand-in for D1): `cd backend && pip install fastapi pytest httpx && pytest`

## Deploy from GitHub

1. In the repo go to Settings > Secrets and variables > Actions and add:
   - Secrets: `CLOUDFLARE_API_TOKEN` (Workers Scripts:Edit + D1:Edit), `CLOUDFLARE_ACCOUNT_ID`, `JWT_SECRET`
   - Variable: `VITE_API_URL` (the deployed API URL; not a secret)
2. Create the D1 database and paste its id into `backend/wrangler.jsonc` (see setup above).
3. Pushes to `main` run the backend tests, build the site, apply D1 migrations, and deploy both
   Workers. Pull requests run the tests and build only.
4. After the first deploy, set `ALLOWED_ORIGIN` in `backend/wrangler.jsonc` to your site's URL
   (replacing `*`) and redeploy.

Order for the very first deploy: deploy the API, copy its URL into the `VITE_API_URL` variable,
then re-run the workflow so the site is built against it.

## Before going to production

- **Email**: Workers can't send SMTP. Implement `backend/src/app/email.py` with an HTTP email
  provider and keep `EXPOSE_VERIFICATION_TOKEN=false`. Until then nobody can verify in production.
- **Rate limiting**: add a Cloudflare rate-limiting rule on `/api/auth/*` to slow password guessing.
- **Token storage**: the site keeps the JWT in `localStorage` for simplicity. Moving to an
  HttpOnly cookie (same-site, via a custom domain) reduces XSS exposure.
- **Password hashing**: PBKDF2-SHA256 at 100k iterations (stdlib, runs inside Workers' CPU limits).
  Tune `pbkdf2_iterations` in `config.py` against your plan's CPU limit.
