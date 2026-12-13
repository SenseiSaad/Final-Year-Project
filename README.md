# DocuTrust AI

A multi-tenant workplace assistant for small companies. Staff ask questions about their own company's documents in
English or Roman Urdu and get answers with sources. The assistant also drafts emails, letters and leave forms filled
with the person's profile, books meetings (Google Calendar and email confirmations), tracks attendance with a QR code,
runs team chat, and keeps a tamper-evident audit log.

This is an independent academic prototype, not affiliated with any commercial product.

## Repository layout

| Folder | What it holds |
|---|---|
| [`backend/`](backend) | Django API: accounts and roles, documents and search (BM25 + vectors), AI chat, forms, meetings, attendance, team chat, audit log. Dockerfile and tests. |
| [`web/`](web) | Next.js 16 website and workspace UI. Dockerfile. |
| [`infra/`](infra) | Terraform for AWS: VPC, ECR, ECS Fargate, load balancer, HTTPS, S3, SSM, IAM, CloudWatch. |
| [`.github/`](.github/workflows) | GitHub Actions: CI, deploy to AWS, Terraform plan/apply. Dependabot. |
| [`scripts/`](scripts) | Launch helpers and AWS operations (deploy, secrets, pause). |
| [`eval/`](eval) | Evaluation data, results and usability questionnaire for the research questions. |
| [`docs/`](docs) | Proposal, theory, meeting notes, pitch deck, business model, auth and deploy notes, sample documents. |
| [`legacy/`](legacy) | The first Streamlit prototype, kept for the record. Not used by the app. |

The root keeps only what starting the app needs: `run.sh` / `run.bat`, `docker-compose.yml` and `.env.example`.

## Run it (one command)

Install [Docker](https://www.docker.com/products/docker-desktop/) (and optionally [Ollama](https://ollama.com/download)
for the private local model). Then:

```bash
git clone git@github.com:SenseiSaad/Final-Year-Project.git && cd Final-Year-Project
./run.sh            # Linux and macOS
run.bat             # Windows
```

The first start creates `.env`, fills in its secrets, builds the images and opens <http://localhost:3100>.
The API and Django admin are at <http://localhost:8300/admin/> (login: `DOCUTRUST_ADMIN_USERNAME` /
`DOCUTRUST_ADMIN_PASSWORD` in `.env`).

Other commands: `./run.sh stop | logs | status | update | reset`. For hot reload without Docker:
`./run.sh native` (Python 3.11+, Node 20.9+, SQLite).

### Your own keys

Add them to `.env` and run `./run.sh` again. Everything is explained in [`.env.example`](.env.example).

| Feature | Settings |
|---|---|
| Gemini answers, emails and forms | `DOCUTRUST_GEMINI_API_KEY`, `DOCUTRUST_AI_MODE=cloud` |
| Roman Urdu search (vectors) | `DOCUTRUST_EMBED_MODEL=gemini:` |
| Sending email (Gmail) | `DOCUTRUST_EMAIL_HOST=smtp.gmail.com`, `DOCUTRUST_EMAIL_USER`, `DOCUTRUST_EMAIL_PASSWORD` (app password), `DOCUTRUST_EMAIL_FROM` |
| Google Calendar | `DOCUTRUST_GCAL_CLIENT_ID`, `DOCUTRUST_GCAL_CLIENT_SECRET`, then `python backend/manage.py calendar_connect` |

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest -q        # unit and API tests
../.venv/bin/python manage.py e2e_check               # every feature end to end with your .env (real models)
../.venv/bin/python manage.py request_demo --cloud    # an employee asks for an email, a leave form and a meeting
../.venv/bin/python manage.py eval_run                # the proposal's evaluation (see eval/README.md)
cd ../web && npm run lint && npm run build
```

## Deploy to AWS

See [`infra/README.md`](infra/README.md): one-time bootstrap, `terraform apply`, secrets, then every push to `main`
deploys through GitHub Actions. The database is Neon (Postgres); the old Vercel setup still works as a fallback
([`docs/DEPLOY.md`](docs/DEPLOY.md)).

## CI/CD

| Workflow | When | What |
|---|---|---|
| `ci.yml` | Every pull request and branch push | API tests, website lint and build, image build and Trivy scan, Terraform fmt/validate and Checkov |
| `deploy.yml` | Push to `main` | CI, then ARM64 images to ECR, migrations, rolling deploy to ECS, live health check |
| `terraform.yml` | Pull request touching `infra/`, or by hand | Plan with a read-only role; apply only after approval |
