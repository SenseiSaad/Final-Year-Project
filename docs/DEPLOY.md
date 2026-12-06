# Deploying DocuTrust AI on Vercel and Neon (fallback)

> The main deployment is AWS (ECS Fargate, ALB, S3): see [infra/README.md](../infra/README.md). This page keeps the
> free Vercel setup working as a fallback. The API project's **Root Directory is now `backend`**.

Two Vercel projects from this one repository, and one Neon database.

```
Browser ──► Vercel project "web"  (Next.js, folder web/)
                 │  src/proxy.ts forwards /api/workspace/* and adds the shared secret
                 ▼
            Vercel project "api"  (Django as one Python function, backend/api/index.py)
                 │
                 ▼
            Neon Postgres  (accounts, documents, search index, audit log, uploaded files)
```

The browser only talks to the website, so sign-in cookies are first-party and there is no CORS to configure.

## 1. Neon

1. Create a project at neon.tech and a database (the default `neondb` is fine).
2. Copy two connection strings from **Connect**:
   - **Pooled** (host contains `-pooler`) goes to the API as `DATABASE_URL`.
   - **Direct** (no `-pooler`) is for migrations.
3. Create the tables, from your own machine, with the **direct** string:

```bash
DATABASE_URL='postgresql://…direct…?sslmode=require' .venv/bin/python backend/manage.py migrate
```

Run this again after any release that adds a migration. Vercel never runs it for you.

Free-plan limits that matter:

| Limit | What it means here |
| --- | --- |
| 0.5 GB of storage | Database-stored uploads count against it. At the 4 MB upload cap that is roughly 100 documents; move uploads to a bucket (below) when you need more. |
| Compute suspends when idle | The first request after a quiet period takes a second or two. `connect_timeout` is 15 s, which covers the wake-up. |
| Connections go through the pooler | Keep the `-pooler` host in `DATABASE_URL`; the direct host is only for migrations. |

## 2. The API project

New Project → import the repository.

| Setting | Value |
| --- | --- |
| Root Directory | `backend` |
| Framework Preset | Other |

Environment variables:

| Name | Value |
| --- | --- |
| `DJANGO_SECRET_KEY` | a long random string (`openssl rand -base64 48`) |
| `DJANGO_DEBUG` | `0` |
| `DATABASE_URL` | the **pooled** Neon string |
| `DOCUTRUST_ORIGIN_SECRET` | a random string (`openssl rand -hex 32`), the same in both projects |
| `DOCUTRUST_MAX_UPLOAD_BYTES` | `4000000` |
| `DOCUTRUST_SITE_URL` | the website's public address, for example `https://docutrust.vercel.app` |
| `DOCUTRUST_GEMINI_API_KEY` | optional; see "Models" below. In the beta it also turns on Gemini embeddings (meaning-based search) |
| `DOCUTRUST_GEMINI_EMBED_MODEL` | optional, default `gemini-embedding-001`; `DOCUTRUST_EMBED_PROVIDER=off` keeps keyword search only |
| `DOCUTRUST_EMBED_MIN_COSINE` | optional, default `0.5`; raise it if unrelated passages show up as sources |
| `DOCUTRUST_RATE_LIMITS` | leave unset in production; `off` only for load tests |
| `DOCUTRUST_LIMIT_<NAME>` | optional override of a plan limit for every workspace, e.g. `DOCUTRUST_LIMIT_MEMBERS` |
| `DOCUTRUST_EMAIL_HOST`, `_PORT`, `_USER`, `_PASSWORD`, `_FROM` | optional; without them, invitation and reset emails only reach the function log |

`VERCEL_URL` and the production domain are added to the allowed hosts automatically. If you attach your own domain to
this project, also set `DJANGO_ALLOWED_HOSTS=api.yourdomain.com`.

Deploy, then open `https://<api-project>.vercel.app/api/workspace/health/`. It should answer `{"status": "ok"}`.

## 3. The website project

New Project → import the same repository.

| Setting | Value |
| --- | --- |
| Root Directory | `web` |
| Framework Preset | Next.js |

| Name | Value |
| --- | --- |
| `DJANGO_API_URL` | the API project's address, for example `https://docutrust-api.vercel.app` |
| `DOCUTRUST_ORIGIN_SECRET` | the same secret as above |
| `DOCUTRUST_MAX_FILE_MB` | `4` (so the pages quote the real upload limit) |
| `NEXT_PUBLIC_SITE_URL` | this project's public address |

Do not set `NEXT_PUBLIC_WORKSPACE_API_URL`; the website's own address is used.

If the API project answers 401 to the website, turn off **Deployment Protection** for it (Settings → Deployment
Protection), because the website is not a signed-in Vercel user.

## 4. Check it

From any machine, against the website's address:

```bash
python scripts/smoke.py https://<web-project>.vercel.app
```

It creates a throwaway solo account, uploads and downloads a file, searches, verifies the audit chain, asks one question over
the streaming endpoint and deletes the workspace. Every line should say `ok`.

## What changes on Vercel

- **Uploads are limited to about 4 MB.** A Vercel function accepts at most 4.5 MB per request. For larger files, host the API
  on a normal server (the `Dockerfile` does that) or set `DOCUTRUST_STORAGE=s3` there. Uploaded files are stored in Neon.
- **Uploads can live in a bucket instead of Neon.** By default Vercel has no disk, so files go into the database (Neon's
  0.5 GB). To keep the database small, set on the API project:

  | Name | Value |
  | --- | --- |
  | `DOCUTRUST_STORAGE` | `s3` |
  | `DOCUTRUST_S3_BUCKET` | the bucket name |
  | `DOCUTRUST_S3_ENDPOINT` | for Cloudflare R2: `https://<account-id>.r2.cloudflarestorage.com` |
  | `DOCUTRUST_S3_REGION` | `auto` for R2, otherwise the bucket's region |
  | `DOCUTRUST_S3_PREFIX` | optional, defaults to `documents` |
  | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | the bucket's credentials |

  Cloudflare R2's free plan (10 GB) fits a real demo; Backblaze B2 and S3 work the same way. `django-storages` is already in
  `requirements.txt`, and files are still only served through the API, never by public URL.
- **Missing `DATABASE_URL` fails at startup.** The function raises a clear error instead of quietly trying to write SQLite to a
  read-only disk. (For a local `vercel dev` rehearsal without Neon, `DOCUTRUST_ALLOW_SQLITE_ON_VERCEL=1` opts out.)
- **Gemini for everything (beta).** Ollama cannot run on Vercel, so `DOCUTRUST_AI_MODE` defaults to `cloud` there: Gemini answers
  document questions, drafts forms and letters, and reads team rooms with the AI assistant on (booking agreed meetings and
  answering `@assistant`). Set `DOCUTRUST_GEMINI_API_KEY`, ideally on a paid key. A local model is used only if
  `DOCUTRUST_OLLAMA_BASE_URL` reaches an installed Ollama and the Owner picks "privacy first". Every send is in the audit log;
  an Owner can turn cloud models off for the workspace. Set `DOCUTRUST_AI_MODE=private` to keep document passages on a model
  you run (the router then never sends them to Gemini or a hosted API).
- **No OCR.** Scanned PDFs and images need Tesseract, which Vercel does not have. Text-layer PDFs, Word, PowerPoint, Markdown and
  text work.
- **Answers are limited to 60 seconds** (`maxDuration` in `vercel.json`).
- **Cold starts.** The first request after a quiet period takes a moment, and Neon's free plan also suspends an idle database.
- **Streaming.** The API sends answers as a stream; if a platform buffers it, the answer still arrives, only all at once.

## Local development is unchanged

With no `DATABASE_URL` the API uses a SQLite file, and uploads go to the `media/` folder. To try Postgres locally, set
`DATABASE_URL` in `.env` and run `python backend/manage.py migrate`.

## Self-hosting

The repository also has a `Dockerfile` (gunicorn, Tesseract for OCR, migrations on start) for running the API on any server.
Set the same variables as above; use `DOCUTRUST_STORAGE=s3` or a mounted disk for uploads, and `DOCUTRUST_TRUSTED_PROXY_HOPS`
when a proxy sits in front.
