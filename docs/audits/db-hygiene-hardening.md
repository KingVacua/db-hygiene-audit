# db-hygiene-audit hardening audit

Date: 2026-12-19

## Scope

`KingVacua/db-hygiene-audit` holds the shared VacuaInterval pre-push audit hook
(`hooks/pre-push-audit.sh`), its installer (`install.sh`), and the CI workflow
(`.github/workflows/pre-push-audit.yml`). It has no database code, SQL,
connection string or database schema check. The real database audit lives in
`KingVacua/VacuaInterval`.

The workflow runs `bash hooks/pre-push-audit.sh --check` on every push and pull
request. With `tests/` present, the hook's test fallback detects and runs the
Python unittest suite in CI and locally.

## Risks found and fixed

| Risk | File | Fix | Test | Result |
|---|---|---|---|---|
| Unknown hook arguments were ignored and ran a manual audit instead of refusing | `hooks/pre-push-audit.sh` | Reject extra or unknown arguments with one plain `Error:` usage line, exit 2 | `HookTests.test_unknown_argument_refused_plainly` | pass |
| Hook audit log appended through a symlink outside the repository | `hooks/pre-push-audit.sh` | Refuse a symlinked log with a plain warning and do not write; JSON-escape failure text | `HookTests.test_log_symlink_not_written` | pass |
| Bad `TMPDIR` made `mktemp` fail, then the hook continued with an empty temp path and exit 0 | `hooks/pre-push-audit.sh` | Stop with one plain `Error:` line, exit 1, when the temp folder cannot be made | `HookTests.test_bad_tmpdir_gives_plain_error` | pass |
| `install.sh` followed a symlinked pre-push hook and overwrote a file outside the repository | `install.sh` | Refuse a symlinked hook and leave the target unchanged | `InstallTests.test_install_refuses_symlink_hook_without_touching_target` | pass |
| `install.sh` followed a symlinked hooks directory | `install.sh` | Refuse a symlinked hooks directory | `InstallTests.test_install_refuses_symlink_hooks_directory` | pass |
| `install.sh` accepted extra arguments and changed the hook anyway | `install.sh` | Reject extra arguments with usage, exit 2 | `InstallTests.test_install_rejects_extra_argument` | pass |
| Missing hook source error echoed the local absolute path | `install.sh` | Print a relative path in the error only | `InstallTests.test_missing_source_error_does_not_echo_local_path` | pass |
| `uninstall` restored the latest backup even when it was a symlink to a file outside the repository | `install.sh` | Select only regular backup files, sorted; use temp-then-rename restore | `InstallTests.test_uninstall_does_not_restore_symlink_backup` | pass |
| Hook install and restore wrote the hook directly, so a partial copy could leave a broken hook | `install.sh` | Copy to a temporary file in the hooks folder, then rename | `InstallTests.test_install_and_status_in_temp_repo` | pass |

The symlinked `.pre-push-audit.conf` guard already refused the test case; it is
covered by `HookTests.test_symlinked_config_not_sourced`.

## Notes and decisions for Jermont

- The hook checks a config file that is untracked and not world-writable. A
  symlinked config is currently ignored because the symlink itself reads as
  world-writable. Keep the config trusted and local.
- The README says the gate checks "secret-shaped strings", but the hook has no
  secret-scan gate today. Decide whether to add such a gate or correct the
  README.
- This repository carries a copy of the shared pre-push hook. The same hook
  fixes were also made in the my-device audit; syncing all copies remains a
  pre-push-audit task.
- Thresholds, timeouts and which gates block are policy choices and were left
  unchanged.
- No `.github/workflows/**` file was changed. The existing workflow already
  runs the hook, and the hook now runs `tests/test_hardening.py` through its
  standard-library unittest fallback.
- This repository has no `plans/knowledge/ci-causes.md`, so no CI cause entry
  was added.

## Checks run

- `python3 -m unittest discover -s tests -p 'test_*.py'` (10 tests): OK
- `bash -n install.sh hooks/pre-push-audit.sh`: OK
- `bash hooks/pre-push-audit.sh --check`: PASS after commit; tests passed
