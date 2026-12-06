# backend: Django API

The server behind the workspace. The website (`../web`) talks to it through its `/api/workspace/` proxy.

| Folder or file | What it holds |
|---|---|
| `docutrust_site/` | Django project: settings, URLs, WSGI |
| `workspace/` | The app: accounts and roles, documents and search, AI chat, forms, meetings, attendance, team chat, audit log, model providers |
| `workspace/management/commands/` | `e2e_check`, `request_demo`, `eval_run`, `auth_selftest`, `calendar_connect`, `seed_demo_company`, `create_owner` |
| `accounts/` | The sign-in user model (workspace roles and departments live on `workspace.Membership`) |
| `site_pages/` | Early-access requests from the public website |
| `core/` | Shared config loader (`config.toml`, `texts.toml`, `prompts/`, `.env`) |
| `tests/` | pytest suite |
| `docker/` | gunicorn settings and the container entry point (migrations, admin user) |
| `Dockerfile` | The API image used by docker compose and AWS ECS |
| `api/`, `vercel.json` | Vercel fallback (project Root Directory = `backend`) |
| `requirements.txt` | Runtime packages; `requirements-dev.txt` adds the test tools |

Run it alone (from the repository root, after `./run.sh native` created `.venv`):

```bash
.venv/bin/python backend/manage.py migrate
.venv/bin/python backend/manage.py runserver 127.0.0.1:8300
```

Settings come from the environment, then `backend/.env`, then the repository's `.env` (see `../.env.example`).
