# DocuTrust AI

Private document Q&A for small teams: cited answers from your own files, role-scoped access, and a verifiable activity ledger.

## What runs where

- `web/` — Next.js 16 website, sign-in page and the responsive workspace UI (deployable to Vercel). Design rules are in `web/DESIGN.md`.
- `original-frontend/` — saved copy of the previous frontend (2026-11-26, git `c9461c0`). Not started by `run.sh`, not deployed.
- `workspace/` — Django app behind the workspace: documents and search, AI chat, team rooms, departments and roles, hash-chained audit log, and the Local / Gemini / Hosted provider adapters. Data lives in SQLite; uploads live on the Django host.
- `docutrust_site/`, `accounts/`, `site_pages/` — Django project, the early-access API and the admin.
- `core/`, `app.py`, `pages/` — the earlier Streamlit prototype and its retrieval helpers; kept intact and not used by the workspace.
- `tests/`, `eval/` — pytest suite and retrieval checks.

> **Public demo, open sign-in.** The workspace has no authentication. The sign-in page only starts a browser session, and everyone enters as the seeded Administrator with full control. Other roles still exist in the data and are enforced by the API (`X-Demo-User`), but this frontend has no way to switch to them. Use synthetic documents only. Do not store real employee or customer data. The audit hash chain exposes edits but is not externally anchored.

## Run locally (one click)

Install [Docker](https://www.docker.com/products/docker-desktop/) and [Ollama](https://ollama.com/download) once. No Python, Node or database setup is needed.

```bash
git clone <this repo> && cd <this repo>
./run.sh          # Linux and macOS
run.bat           # Windows (double-click it, or run it in a terminal)
```

The first start creates `.env` and fills the secrets for you, builds everything, and opens the site. Add your own keys (Gemini, email) to `.env` any time and run the same command again.

| Part | What runs | Address |
| --- | --- | --- |
| Website | Next.js production build | <http://localhost:3100> |
| API and admin | Django on gunicorn (4 workers, 8 threads each) | <http://localhost:8300/admin/> |
| Database | Postgres 17 in a volume | internal |
| Private AI | The Ollama installed on this computer (the launcher starts it) with the small `smollm2:135m` model, pulled once if missing. No model image is downloaded. | internal |

Admin login is `DOCUTRUST_ADMIN_USERNAME` / `DOCUTRUST_ADMIN_PASSWORD` in `.env`. Choose the model in AI chat, then Model provider, then Local. Set `OLLAMA_MODE=off` to use only the cloud (Gemini key). Other commands: `./run.sh stop | logs | status | update | reset` (`reset` deletes all data). Developers can still use hot reload with `./run.sh native` (Python 3.11+, Node 20.9+, SQLite).

The ports are open on this computer only. To share it on a network, put a reverse proxy with HTTPS in front of port 3100.

### Development mode (without Docker)


```bash
./run.sh native   # migrates, fills an empty workspace with sample data, then starts Django on 8300 and the site on 3100
```

- Website: <http://127.0.0.1:3100> · Sign in: <http://127.0.0.1:3100/login> · Workspace: <http://127.0.0.1:3100/workspace>
- Django admin / API: <http://127.0.0.1:8300/admin/> · `/api/workspace/`

Or step by step:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env                         # then edit provider settings below
.venv/bin/python manage.py migrate           # creates the tables
.venv/bin/python manage.py runserver 127.0.0.1:8300

cd web && npm install && cp .env.example .env.local
npm run dev -- --hostname 127.0.0.1 --port 3100
```

Create your account at http://127.0.0.1:3100/signup (you become the Owner of a new workspace), or create the permanent owner from the terminal:

```bash
OWNER_EMAIL=you@example.com OWNER_PASSWORD='a-long-password' .venv/bin/python manage.py create_owner
```

Invite and password-reset links print in the Django terminal while no mail server is set. See `docs/AUTH.md`.

### Model providers (server side only)

Set these in `.env` for Django. The browser never sees keys; the chat shows a clear message when a provider is not set up.

| Provider | Needs | Notes |
|---|---|---|
| Local | `ollama serve` and a pulled chat model. `DOCUTRUST_OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`) | Installed models are listed automatically. Nothing leaves the workspace server. |
| Gemini | `DOCUTRUST_GEMINI_API_KEY`, optional `DOCUTRUST_GEMINI_MODELS` | **No key is set in this repo.** Add yours to `.env`. Cloud provider. |
| Hosted | `DOCUTRUST_HOSTED_BASE_URL`, `DOCUTRUST_HOSTED_API_KEY`, `DOCUTRUST_HOSTED_MODELS` | Any OpenAI-compatible API. Cloud provider. |

`DOCUTRUST_AI_MODE` decides where jobs run (`workspace/router.py`). **`private`** (default locally): retrieved document passages are only ever sent to the Local model; Gemini and Hosted serve jobs that read text typed in the request, when an Owner allows it in AI settings and the text shows nothing sensitive. **`cloud`** (default on Vercel, the beta setting): Gemini handles everything, including document questions and team rooms with the AI assistant on; a local model is used only when installed. In both modes every cloud send is written to the audit log without its text, and an Owner can turn cloud models off. The chat defaults to **Auto**.

### Search, meetings and attendance settings

| Setting | What it does |
|---|---|
| `DOCUTRUST_EMBED_MODEL` | Ollama embedding model for vector search (for example `nomic-embed-text`, or `bge-m3` for Roman Urdu). Empty means keyword search only. After changing it, use Re-index all on the Documents page. |
| `DOCUTRUST_EMBED_MIN_COSINE` | Similarity below this counts as unrelated. Default `0.5`, measured with nomic-embed-text. |
| `DOCUTRUST_MEETING_TZ` | Time zone for meetings asked for in chat. Default `Asia/Karachi`. |
| `DOCUTRUST_GCAL_ACCESS_TOKEN`, `DOCUTRUST_GCAL_CALENDAR_ID` | When set, meetings are added to Google Calendar. Without them they are recorded here and no calendar event is made. Not tested against a live Google account. |

OCR for images and scanned PDFs needs `tesseract` on the server (`sudo apt install tesseract-ocr tesseract-ocr-urd`). Without it those uploads are refused with a clear message.

Evaluation data, scripts and results are in `eval/` (see `eval/README.md`): `python manage.py eval_run`.

### Workspace limits

Each workspace has its own allowance, shown on the Usage page for Owners and Admins. Defaults are set in `.env` and can be overridden per workspace in the Django admin.

| Setting | Default |
|---|---|
| `DOCUTRUST_LIMIT_DOCUMENTS` | 50 documents |
| `DOCUTRUST_LIMIT_STORAGE_MB` | 500 MB |
| `DOCUTRUST_LIMIT_QUESTIONS_PER_DAY` | 200 questions, resets at midnight UTC |

### Supported files and limits

PDF (with a text layer), DOCX, Markdown and TXT, up to `uploads.max_file_mb` in `config.toml` (10 MB; override with `DOCUTRUST_MAX_UPLOAD_BYTES`) and 500 documents in total (`DOCUTRUST_MAX_DOCUMENTS`). Scanned PDFs are not OCR'd.

### Tests

```bash
.venv/bin/python -m pytest -q          # or: .venv/bin/python manage.py test tests
cd web && npm run lint && npm run build
```

## Deploy

**Frontend (Vercel).** Import the repo, set **Root Directory** to `web`, then add:

- `NEXT_PUBLIC_WORKSPACE_API_URL` — public HTTPS URL of the Django service (inlined at build time, so redeploy after changing it).
- `DJANGO_API_URL` — the same URL, used by the early-access form on the server.

**Backend (a host with a persistent disk).** Django cannot run as a Vercel function: SQLite and uploaded files need a disk that survives restarts (a VM, Fly.io volume, Render disk, Railway volume…). Set:

- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=api.example.com`
- `DOCUTRUST_CORS_ALLOWED_ORIGINS=https://your-site.vercel.app` (exact origins; the API allows no cookies)
- `DOCUTRUST_DJANGO_DB` and `DOCUTRUST_MEDIA_ROOT` pointing at the persistent disk
- provider variables from the table above

Run `python manage.py migrate` on each deploy and serve with a WSGI server such as `gunicorn docutrust_site.wsgi` using **one worker** (SQLite writers and the audit chain are serialised by the database). Terminate HTTPS in front of it. Because there is no sign-in, treat the deployment as a public demo.

## Repository hygiene

- `.env` and `.env.local` are ignored; only `.env.example` files are tracked.
- `node_modules/`, `.next/`, `data/`, `.venv/` and local SQLite databases are ignored.
- No secrets belong in `web/`.

## Where to change common settings

| What to change | File |
|---|---|
| App name, models, chunk size, `top_k`, `min_score`, OKF boost/cap | `config.toml` |
| System prompt and refusal message | `prompts/answer.txt`, `prompts/refuse.txt` |
| Legacy Python UI wording | `texts.toml` |
| Local secrets (`DOCUTRUST_ADMIN_PASSWORD`, demo password) | `.env` (never committed; see `.env.example`) |
| Landing copy | `web/src/components/landing/` and `web/src/lib/faq.ts` |
| Colours, fonts, motion rules | `web/src/app/globals.css` and `web/DESIGN.md` |
| Workspace roles, departments and rooms | the workspace UI itself, or `workspace/seed.py` for the starting data |