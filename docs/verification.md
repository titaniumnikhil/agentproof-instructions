# Verification history

The current [0.5.0 review](review-0.5.md) records broader semantic checks and verified commit snapshots with a maintainer score of 100/100 for the documented release scope. The [0.4.0 review](review-0.4.md) records the previous score of 99/100.

## Release review for 0.1.0

## Local execution evidence

| Check | Observed result on Windows x64 |
| --- | --- |
| Python 3.12.14 development installation | 53 tests passed, zero skips |
| Fresh wheel installations on Python 3.11.18, 3.14.11 and 3.15.3 | 53 tests passed on each interpreter, zero skips. Installed console command returned 0.1.0 and passed the strict repository scan. |
| Ruff lint and format | Clean |
| Strict mypy | No issues in six source files |
| Package build | Source distribution and universal Python wheel built successfully |
| Example scan | One command.script error at AGENTS.md line 3, a test:unit suggestion, exit 1 |
| Repository scan | One instruction file, zero findings, strict exit 0 |
| Dependency advisory check | pip-audit reported no known vulnerabilities for the resolved runtime set: markdown-it-py 4.4.0, mdurl 0.1.2 and PyYAML 6.0.5 |

The CLI tests cover JSON parsing, strict mode, operational failures, empty input and terminal escaping. Scanner tests cover supported names, exact evidence lines, suggestions, invalid configuration, YAML and JSON, malformed UTF-8, size limits, read-only behavior and linked directory boundaries. The audit covered these installed runtime versions at review time. It does not certify future dependency resolutions.

## Self-review

The first review used the initial Windows run of 47 passing tests and one skipped symlink case. Code review identified a full-inventory search on each typo, a scope error for ordinary instructions inside .github, and ambiguity in shell examples that change directory. The Markdown parser also normalized multiline code spans before the line-by-line checker could recognize them. The security review identified the missing Windows link test. The open-source review called for an installable example, exact command grammar and explicit release evidence.

Fixes added an index with bounded fuzzy search, precise scope selection, conservative skipping for directory changes and multiline code spans, a Windows junction fallback and regression tests. The packaged example, configuration and installation guides document the supported cases.

| Category | Initial | Final | Evidence and remaining gap |
| --- | ---: | ---: | --- |
| Functionality / 20 | 15 | 17 | Working checks for literal references and scripts. Complex shell and semantic inference remain outside scope. |
| Code quality / 15 | 12 | 14 | Typed modules, indexed lookups and lint checks. The command grammar needs care as it grows. |
| Testing / 15 | 10 | 13 | CLI subprocess tests, Windows junction coverage and multiple interpreter installs. Field coverage on large real-world repositories remains limited. |
| Security / 15 | 12 | 13 | Read-only operation, bounded reads, no command execution, link handling and dependency audit. Filesystem mutation races remain outside the threat model. |
| Documentation / 10 | 7 | 9 | Runnable tutorial, CI example, architecture, configuration, limitations and research. |
| Architecture / 10 | 8 | 9 | Discovery, Markdown, checks and output have separate responsibilities. |
| Developer experience / 10 | 7 | 9 | Wheel install, actionable locations and stable exit codes. Installation requires a Python environment. |
| Maintainability / 5 | 4 | 4 | Small dependency set and regression suite. External maintenance experience is still limited. |
| **Total / 100** | **75** | **88** | Maintainer self-assessment. Independent adoption and long-term operation have yet to be evaluated. |

All six [hosted jobs for the initial source commit](https://github.com/titaniumnikhil/agentproof-instructions/actions/runs/50487949728) passed on Windows, macOS and Ubuntu with Python 3.11 and 3.15. Each ran pytest, Ruff lint and formatting, strict mypy, a strict repository scan and a distribution build. The local results above were measured on Windows. See the [Checks workflow](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/check.yml) for subsequent commits.
