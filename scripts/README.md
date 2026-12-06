# scripts

| File | What it does |
|---|---|
| `run-native.sh` | `./run.sh native`: Django and Next.js dev servers with hot reload, no Docker |
| `run.ps1` | The Windows launcher behind `run.bat` |
| `smoke.py` | End-to-end check of a running deployment: `python scripts/smoke.py https://your-site` |
| `aws/deploy.sh` | Roll an image tag out to ECS: migrations once, then API and website (used by the Deploy workflow) |
| `aws/set-secrets.sh` | Store Neon URLs, model keys and other secrets in SSM Parameter Store (hidden prompts) |
| `aws/scale.sh` | Pause (`0`) or resume (`1`) the AWS services to save money between demos |

A `*.desktop` launcher kept here is for one machine only (it holds that machine's path), so Git ignores it.
