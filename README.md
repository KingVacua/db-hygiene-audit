# db-hygiene-audit

This repository holds the shared VacuaInterval **pre-push audit hook** and its
installer. It holds no database audit code.

## What is here

- `hooks/pre-push-audit.sh` — the gate. It checks for merge conflict markers,
  leftover debug files, linters, a test suite and secret-shaped strings before
  a push leaves the machine.
- `install.sh` — copies the hook into `.git/hooks/pre-push` in the current
  repository. It backs up any hook it replaces, and it can run the audit
  without a push (`./install.sh audit`) or remove itself
  (`./install.sh uninstall`).
- `.github/workflows/pre-push-audit.yml` — runs the same gate in CI on every
  push and pull request, so a local `--no-verify` bypass is still checked.
- `.pre-push-audit.conf.example` — optional settings, copied to
  `.pre-push-audit.conf` in a repository. The hook sources that file as shell
  code, so read it before you use one from an untrusted branch.

## Install

```bash
git clone https://github.com/KingVacua/db-hygiene-audit.git
cd /path/to/your/repo
/path/to/db-hygiene-audit/install.sh install
/path/to/db-hygiene-audit/install.sh audit    # run it now, no push needed
```

## What it does not do

- It does not audit a database. There is no SQL, no connection string and no
  schema check in this repository.
- It does not replace a linter. The linter step only runs a linter that is
  already installed.
- It does not stop a push made with `git push --no-verify`. Only the CI
  workflow sees those.

The audit for a real database lives in
`KingVacua/VacuaInterval` under
`projects/BOOK-VACUA/ci_reporting/system_hygiene/`.
