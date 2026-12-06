# GitHub Actions

| Workflow | Trigger | Jobs |
|---|---|---|
| `ci.yml` | Pull requests, pushes to branches other than `main`, and called by `deploy.yml` | API tests (pytest, Django checks, missing migrations), website lint and build, both images built and scanned with Trivy, Terraform fmt/validate and Checkov |
| `deploy.yml` | Push to `main`, or by hand | Runs CI, then signs in to AWS with OIDC, builds ARM64 images, pushes them to ECR, runs `scripts/aws/deploy.sh` (migrations, rolling deploy), checks the live health endpoint |
| `terraform.yml` | Pull requests touching `infra/`, or by hand | Plan with a read-only role (summary in the run); apply in the `infra` environment after approval |

The AWS jobs skip themselves until the repository variables from `infra/README.md` exist, so forks and fresh clones
stay green. No AWS keys are stored in GitHub: each job gets short-lived credentials for one role.
