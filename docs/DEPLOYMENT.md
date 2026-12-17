# Deployment guide

> Free tiers change. The limits below were checked against the providers' own documentation in December 2026 — **re-verify before you rely on them.**

## Recommended low-cost setup
| Layer | Service | Verified caveats |
|---|---|---|
| Database | **Neon** Free | No expiry; 1 GB storage/project, 100 CU-hours/month, scales to zero after 5 min (first query after idle is slightly slower). Writes fail if storage exceeds 1 GB. |
| API | **Render** Free web service | Spins down after 15 min idle (~1 min cold start); **ephemeral filesystem** — uploaded receipts/avatars are lost on redeploy/restart/spin-down; 750 free instance hours/month. |
| Frontend | **Vercel** or **Netlify** free static hosting | Check their current bandwidth/build limits. SPA rewrites included (`vercel.json`, `public/_redirects`). |
| AI | **Ollama** (local) or a provider free tier | Local only works for local dev; hosted free tiers have rate limits that change often. |

Avoid Render's own free Postgres for anything you want to keep: it **expires 30 days after creation** and has no backups.
If receipt/avatar persistence matters, add S3-compatible storage (e.g. `django-storages`) or pay for a persistent disk.

## 1. Database (Neon)
Create a project, copy the connection string (`postgresql://…?sslmode=require`) → this is `DATABASE_URL`.

## 2. Backend (Render)
1. Push the repo to GitHub. In Render: *New → Blueprint* (uses `render.yaml`) or create a Python web service with root `backend`.
2. Build: `./build.sh` · Start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2`
3. Environment variables:

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | long random string (Render can generate) |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | your API host, e.g. `finwise-api.onrender.com` |
| `DATABASE_URL` | Neon connection string |
| `FRONTEND_URL` | `https://your-frontend.vercel.app` (used in reset emails) |
| `CORS_ALLOWED_ORIGINS` | same origin as the frontend |
| `CSRF_TRUSTED_ORIGINS` | frontend/API origins if you use the admin |
| `EMAIL_BACKEND` + `EMAIL_HOST…` | real SMTP for password reset (note: Render blocks outbound port 25; use 465/587 or an email API) |
| `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL` | optional |

`build.sh` runs `collectstatic` and `migrate`. Create an admin if you want one: `python manage.py createsuperuser`.
Do **not** run `seed_demo` in production unless you want a public demo user.

## 3. Frontend (Vercel/Netlify)
Root `frontend`, build `npm run build`, output `dist`, env `VITE_API_URL=https://<api-host>/api`.

## 4. Installable web app (PWA)
Once the site is served over **HTTPS** (Vercel/Netlify/Render all provide it), FinWise AI is installable:
- Desktop Edge/Chrome: *Install* icon in the address bar, the **Install app** button in the app header, or *Settings ▸ App*.
- Android Chrome: menu ▸ *Install app*. iPhone Safari: *Share ▸ Add to Home Screen*.
The app ships a web manifest, icons (incl. maskable), and a service worker (`frontend/public/sw.js`) that caches only the static shell so the app opens
instantly and shows an offline banner. **API responses are never cached** — financial data always comes live from the server.
Bump `VERSION` in `sw.js` to force clients to refresh their cached shell. Verify with Chrome DevTools ▸ Application ▸ Manifest / Lighthouse.

## 4b. Single-container alternative (same origin, simplest PWA)
The root `Dockerfile` builds the React app and serves it from Django (WhiteNoise) together with the API — no CORS, one URL:
```bash
docker build -t finwise .
docker run -p 8000:8000 -e DJANGO_SECRET_KEY=... -e DJANGO_DEBUG=False -e DJANGO_ALLOWED_HOSTS=localhost \
  -e DJANGO_SSL_REDIRECT=False -e DATABASE_URL=postgres://... finwise
```
On Render choose *Web Service ▸ Docker*; set the same variables (`DJANGO_SSL_REDIRECT` stays `True` behind Render's HTTPS proxy).
This Dockerfile could not be built in the development sandbox (no Docker available); the same Django-serves-React setup was verified through the desktop bundle.

## 5. Production checklist
`python manage.py check --deploy` (HSTS preload is the only advisory) · HTTPS only · secrets only in env · restrict `CORS_ALLOWED_ORIGINS` · back up the database · schedule `python manage.py process_recurring` daily (recurring items are also generated whenever a user opens the dashboard).

## GitHub setup
```bash
git init && git add . && git commit -m "FinWise AI"
git branch -M main && git remote add origin https://github.com/<you>/finwise-ai.git && git push -u origin main
```
`.gitignore` already excludes `.env`, `node_modules`, media, and build output. CI (`.github/workflows/ci.yml`) runs both test suites.
