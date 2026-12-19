# Release review for 0.2.0

The previous release scored 88/100. This review gives 0.2.0 **94/100** using the same categories. The requested 96 remains a target. The score is a maintainer assessment based on the recorded checks.

## Changes and evidence

- A command parser handles literal cd, && chains, quoted script paths and explicit package directory flags. Each shell fence and inline chain has an isolated working directory. Invalid directory transitions stop dependent validation.
- Explicit targets in simple Makefiles are checked without invoking Make. Dynamic syntax generates a review warning.
- Recognized unsupported shell syntax is visible in reports. A corpus check found that arbitrary inline snippets were being interpreted as shell, so parsing now requires a supported command prefix.
- Real instructions exposed contextual shorthand and ellipsis examples. Inline paths now carry heuristic confidence and warning severity. Ellipsis components are skipped.
- Reads compare the discovered file identity with the opened descriptor, verify regular-file type before reading and compare metadata afterwards. No-follow and nonblocking flags are used where available. Directories are checked again before traversal. Tests simulate replacement before opening and mutation during reading.
- Regression tests exercise package scopes, quoted filenames, directory changes, Make syntax, command uncertainty, URI traversal and deterministic results over 2,000 files.

## Local verification

Windows x64 development run completed with **91 tests passing**, zero skips. Ruff lint and formatting checks passed. Strict mypy passed across seven source modules. The strict repository scan reported no findings.

The built 0.2.0 wheel was installed over 0.1.0 on Python 3.11.18, 3.14.11 and 3.15.3. All 91 tests passed on each interpreter and the installed command reported 0.2.0. This also verifies the upgrade path.

pip-audit checked the resolved runtime dependency set again and reported no known vulnerabilities. The audited versions were markdown-it-py 4.4.0, mdurl 0.1.2 and PyYAML 6.0.5. This advisory result is scoped to those versions and the audit time.

## Public checkout experiment

Checkouts were scanned without installing or executing their code. Commit IDs make the experiment reproducible. Timings are one Windows run, including a second inventory walk used to count entries.

| Checkout | Commit | Inventory entries | Instruction files | Result | Seconds |
| --- | --- | ---: | ---: | --- | ---: |
| [Requests](https://github.com/psf/requests/tree/76dfda3dbbe33933fa68700320ad889a3b97aa6a) | 76dfda3 | 155 | 0 | input.empty warning | 0.096 |
| [Flask](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e) | 49943b5 | 289 | 0 | input.empty warning | 0.140 |
| [uv](https://github.com/astral-sh/uv/tree/d21a381b1201e26b35bd77104d356b8ed40cd4b7) | d21a381 | 2418 | 1 | No findings after fixing ellipsis handling | 0.629 |

A Ruff checkout failed to materialize completely on Windows. Its available instructions helped identify shorthand and inline snippet problems. Its scan is excluded from the table because the checkout was incomplete. These small experiments establish specific behaviors. They provide limited evidence about accuracy across diverse repositories.

## Reassessment

| Category | 0.1 | 0.2 | Remaining reason for deductions |
| --- | ---: | ---: | --- |
| Functionality / 20 | 17 | 18 | Shell substitutions, workspace selectors and Python module availability require further work. |
| Code quality / 15 | 14 | 14 | Command and path validation have several interacting branches that need care as support expands. |
| Testing / 15 | 13 | 14 | Regressions and corpus probes broaden evidence. Labeled real-world instruction examples remain limited. |
| Security / 15 | 13 | 14 | Replacement checks improve failure detection. A hostile process concurrently mutating ancestors remains outside the stationary checkout model. |
| Documentation / 10 | 9 | 10 | Grammar, severity changes, migration, examples and review evidence are documented. |
| Architecture / 10 | 9 | 10 | A dedicated command parser separates literal syntax from repository validation and Markdown extraction. |
| Developer experience / 10 | 9 | 9 | Installation still requires a Python environment. Unsupported commands require manual review. |
| Maintainability / 5 | 4 | 5 | Stable report schema, focused regression fixtures and a repeatable release workflow support maintenance. |
| **Total / 100** | **88** | **94** | The assessment retains deductions for unresolved gaps. |

## Towards 96

Build a labeled corpus spanning Python, Node and multi-package projects, with expected findings reviewed against surrounding prose. Extend Python module and workspace command checks with true and false examples. Simplify command orchestration as those cases emerge. Reassess after those results exist.

General semantic conflict detection remains limited to matching opposite directives. Follow the user guide for exact grammar and scope. Hosted results for each release commit are available through [Checks](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/check.yml).
