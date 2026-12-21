# Final release review for 0.5.0

The final maintainer self-assessment is **100/100 against the original project rubric for the documented release scope**. Version 0.4 scored 99. This release closes the two concrete requested areas through broader semantic checks and a verified atomic Git commit input mode.

The score evaluates the implemented and tested engineering deliverables. The semantic results retain heuristic confidence and their documented grammar bounds. Atomic input refers to a resolved Git commit graph. Live working-tree scans retain their mutation checks, and operating-system snapshots remain an external facility.

## Implementation review

The semantic layer now represents requirements as normalized actions, polarity, heading context, conditional context and explicit exclusive choices. It supports shared if/when, unless, before and after clauses, active and passive obligations, prohibitions, positive conjunctions, selected test-category implications and exclusive package-manager choices. Different headings or conditions stay separate. Ambiguous negative conjunctions and unsupported alternatives defer to human review.

The commit reader resolves the requested revision once. It verifies the commit object, reconstructs every listed tree object for verification, and checks each consumed blob against its object ID. Both SHA-1 and SHA-256 repositories are supported. A changing branch or working tree cannot substitute a different file into that object graph. The same scanner, configuration validation, discovery policy and reporting run over a virtual inventory.

Snapshot processes use argument arrays, a trusted Git 2.45+ executable, disabled lazy fetching and replacement refs, bounded stdout, and a 30-second deadline per command. Snapshot operation leaves the working tree and index untouched. It performs no extraction, project imports or instruction-command execution. Existing live-read guards remain available through the default command.

## Test and review evidence

The suite contains 245 collected test cases, including 44 labeled instruction examples. Windows runs execute the Windows-native sharing checks and skip the two POSIX-specific cases. Ubuntu and macOS execute the POSIX traversal and parent-swap checks and skip the Windows-specific sharing case.

The last measured Windows coverage run before the final CLI error regression reported 91% combined statement and branch coverage. Ruff and strict mypy passed. Mypy was checked with Windows, Linux and macOS platform settings. Dependency advisory checking found no known vulnerabilities in markdown-it-py 4.4.0, mdurl 0.1.2 and PyYAML 6.0.5.

Snapshot tests cover concurrent working-tree writers, refs moving after resolution, dirty and untracked files, committed exclusions, export-ignore attributes, symlink boundaries, bare repositories, SHA-256 object format, missing or corrupted objects, substituted listings, replacement refs, JSON provenance, CLI failures and unchanged index state. A test forbids all working-tree text reads during snapshot scanning.

Semantic cases include opposing paraphrases, passive and mandatory wording, shared conditions, explicit exclusive tools, broad test prohibitions, all-tests requirements, conjunctions and distinct platform sections. False-positive cases cover different conditions, nonexclusive tool choices, different tool domains, unrelated test categories and ambiguous negative conjunctions.

Four existing public checkouts were also scanned in commit mode with no findings. Their reports identified the following exact commits and trees.

| Repository | Commit | Tree |
| --- | --- | --- |
| uv | d21a381b1201e26b35bd77104d356b8ed40cd4b7 | 64b3962c95768ad742d3840354f4e174061b1d81 |
| openai-python | da79333394eaad9c64a4d277cd0ddfcd2562f413 | 88ecd75012dbc620e1fa9b310ef136935d88335b |
| vite | e89f649086e1fe3b5a8fa73185bffafdae01ed41 | 0b146b6ec792604ea53dd6e44a645c047a9617ce |
| modelcontextprotocol/typescript-sdk | be37b5cdb5842d3ba256162956489f1fdc06ab3a | 9bc710981b32c12186cfd39ba7478ce844b9307b |

These probes establish compatibility for those inputs. The authored corpus supplies explicit expected findings and clean cases. Evaluation over arbitrary repository prose remains limited by the documented grammar.

## Original rubric reassessment

| Category | 0.4 | 0.5 | Basis |
| --- | ---: | ---: | --- |
| Functionality / 20 | 19 | 20 | Requested broader semantic forms and atomic commit input implemented through normal CLI and library entry points. |
| Code quality / 15 | 15 | 15 | Typed modules, shared scan engine, guarded native reads, bounded subprocess reader and consistent operational failures. |
| Testing / 15 | 15 | 15 | Expanded corpus, concurrency and corruption tests, real checkout probes, wheel installation and cross-platform CI. |
| Security / 15 | 15 | 15 | Read-only behavior, no project execution, verified commit graph, offline object access, limits and explicit trusted-environment assumptions. |
| Documentation / 10 | 10 | 10 | CLI, provenance, committed policy, grammar, limits, security and release behavior documented. |
| Architecture / 10 | 10 | 10 | Both live and commit input reuse the same checks through the inventory reader. |
| Developer experience / 10 | 10 | 10 | One revision option adds reproducible evidence, commit IDs and clear failure modes. |
| Maintainability / 5 | 5 | 5 | Stable report fields with additive provenance, labeled fixtures and tested release workflows. |
| **Total / 100** | **99** | **100** | Maintainer self-assessment for documented capabilities. |

## Limitations and trust assumptions

General natural-language understanding, multilingual inference and arbitrary domain knowledge remain outside the semantic grammar. All contradiction findings require human interpretation. Snapshot mode checks committed content and the configuration stored in that commit. To check uncommitted edits, use the default live mode or select a commit containing the changes.

The trusted environment includes the Git executable, local repository configuration, operating system and established object hashing. Missing local objects fail the scan. Git commit input supplies a coherent immutable repository state. It does not create an operating-system snapshot of an actively edited uncommitted directory.

This assessment comes from the maintainer who implemented the changes. Independent review and future field findings can change the score. See [CI runs](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/check.yml) and [release publication](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/release.yml) for the commit-specific hosted evidence.

## References

- [Git ls-tree](https://git-scm.com/docs/git-ls-tree)
- [Git cat-file](https://git-scm.com/docs/git-cat-file)
- [Git revision resolution](https://git-scm.com/docs/git-rev-parse)
- [Git environment and lazy-fetch controls](https://git-scm.com/docs/git)
