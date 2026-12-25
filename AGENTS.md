# AGENTS.md - db-hygiene-audit

## Process rules

- Work on a branch; never commit to `main`.
- Open a pull request; merge only when every job passed (green). Never merge red.
- Never weaken, skip or remove a check, a guard or the shared pre-push hook.
- Leave deploy workflows, other workflows and branch protection alone unless the task names them.
- This repository has no `plans/knowledge/ci-causes.md`. Record a CI cause for the shared hook, installer or workflow in `KingVacua/pre-push-audit` (`plans/knowledge/ci-causes.md`) in the same pass.
- `hooks/pre-push-audit.sh`, `install.sh`, `.pre-push-audit.conf.example` and `scripts/alert_guard.py` are shared copies; change the canonical file and every copy together (P57/P65).
- No bypass, no token in argv, no force-push, no `--no-verify` in CI, no `|| true` on a push.

## Local checks before push

- Audit gate: `./install.sh audit` (same gate as `bash hooks/pre-push-audit.sh --check`).
- Unit tests: `python3 -m unittest discover -s tests`.
- Canonical checker from `KingVacua/pre-push-audit`: `python3 scripts/check_all.py ../db-hygiene-audit --repo-name KingVacua/db-hygiene-audit`.

## When a job fails

- Read the failing job log, then reproduce locally with the audit gate and unit tests above.
- Fix the cause; never silence or skip the job; push and wait for every job to pass.

## Required checks on main

- `audit` (`.github/workflows/pre-push-audit.yml`).
