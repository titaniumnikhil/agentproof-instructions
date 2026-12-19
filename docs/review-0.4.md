# Release review for 0.4.0

Version 0.4.0 strengthens both areas retained in the 0.3.0 review. The new maintainer assessment is **99/100**. The requested 100 target remains unsubstantiated because general semantic inference and atomic filesystem evidence still have practical limits.

## Implemented changes

The contradiction checker maps a bounded English grammar to an action, object and polarity. It handles modal verbs, negative directives, selected action synonyms and test-suite phrasing. “Always execute the test suite” and “Never run tests” now produce paired evidence. “You must modify generated files” and “Avoid editing generated files” also match. Conditional, alternative and scope-dependent wording is deferred. Findings retain heuristic confidence.

POSIX file reads and directory enumeration traverse path components using no-follow flags and pinned directory descriptors. The Windows implementation pins ancestor directories, checks attributes on native handles and permits only read sharing for file data during each read. Directory writes can continue while ancestor renames are blocked.

Every completed scan performs a second inventory pass and compares identities and metadata. All instruction and metadata text consumed during checking is read again and compared with the text used as evidence. Detected changes, sharing violations and inaccessible paths fail the scan through exit code 2. All opened descriptors and handles are released through context managers.

## Executed verification

The Windows Python 3.12.14 run completed with **191 passing tests and two POSIX-specific skips**. The suite contains 193 cases. The POSIX symlink and parent-swap tests run on Ubuntu and macOS. The Windows cross-process sharing test is Windows-specific.

Ruff lint and formatting passed. Strict mypy passed across eleven source files, including checks using Linux and macOS platform settings. Coverage.py measured 92% combined statement and branch coverage on Windows. This includes POSIX-specific implementation branches that Windows cannot execute. The labeled instruction corpus grew from 26 to 32 cases.

New regression tests cover six paraphrased directive pairs, conditional language, scope separation, file creation after a finding is computed, exact-text changes with restored modification times, repeated handle cleanup, cross-process writes and renames during Windows reads, POSIX symlink rejection and parent replacement during a descriptor-relative open.

The [Checks workflow](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/check.yml) runs tests, Ruff, strict mypy, the self scan and package builds on Windows, Ubuntu and macOS with Python 3.11 and 3.15. Hosted results must be read for the commit attached to the release.

## Limits retained after fixes

The language checker uses a finite grammar and lexicon. It cannot establish all contradictions in arbitrary English, other languages, conditionals or instruction precedence. An apparent contradiction requires human interpretation.

The filesystem safeguards provide containment during traversal and detect tested mutation patterns. A multi-file scan has several reads and verification operations. It does not establish one atomic snapshot of the entire tree. POSIX writers can alter an already-open file, and an adversary can change data between checks. Privileged processes and unusual filesystem semantics can invalidate assumptions. For an atomic evidence requirement, scan a snapshot provided by the filesystem or a checkout isolated from writers.

## Reassessment

| Category | 0.3 | 0.4 | Evidence |
| --- | ---: | ---: | --- |
| Functionality / 20 | 19 | 19 | Paraphrase support improves the documented grammar. General semantic inference retains a deduction. |
| Code quality / 15 | 15 | 15 | Dedicated semantic, filesystem and audit modules with cleanup paths and strict typing. |
| Testing / 15 | 15 | 15 | 193 collected cases, 32 labeled examples and platform-specific mutation regressions. |
| Security / 15 | 14 | 15 | Guarded native traversal and exact-text revalidation materially strengthen the documented read-only scanner model. Atomic snapshot guarantees remain an external filesystem requirement. |
| Documentation / 10 | 10 | 10 | Grammar, platform behavior, mutation handling and limitations are documented. |
| Architecture / 10 | 10 | 10 | Discovery, native reads, evidence auditing, semantic normalization and reporting remain separate. |
| Developer experience / 10 | 10 | 10 | Existing commands gain stronger diagnostics and incomplete-scan behavior. |
| Maintainability / 5 | 5 | 5 | Focused tests and versioned review history support ongoing maintenance. |
| **Total / 100** | **98** | **99** | A maintainer assessment scoped to documented capabilities. |

The security category evaluates the defined read-only scanner model. The total is a judgment based on the listed evidence. Independent security and language evaluation could change it.

## Platform references

Windows sharing restrictions and reparse-point behavior follow the documented CreateFile semantics. POSIX directory-relative operations are described by openat. These references define the primitives used by the implementation.

- [Microsoft CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)
- [Linux open and openat](https://man7.org/linux/man-pages/man2/open.2.html)
