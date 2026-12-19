# Release review for 0.3.0

The 0.2.0 review scored 94/100. The 0.3.0 assessment is **98/100** for the documented repository instruction checking scope. This is a maintainer self-assessment using the original project rubric, based on the checks and remaining limitations below.

## Changes reviewed

- Python module checks resolve local modules and package entry points in conventional source layouts and consider dependencies declared in static metadata. These findings deliberately use warning severity because the intended environment can change module resolution.
- Workspace resolution reads npm and Yarn membership from package manifests and pnpm membership from YAML. It validates exact selectors, directory selectors and supported patterns against declared member manifests. npm can select several or all workspaces. pnpm supports common script shorthand and checks the selected workspace for exec commands.
- The command parser now shares option parsing between prefix and suffix forms. Project metadata resolution is isolated from the command and Markdown parsers. The scanner reuses parsed commands and caches workspace and manifest results.
- Static checks reject linked metadata and cap aggregate metadata reads at 16 MiB. Workspace discovery limits the candidate set to 5,000 manifests. YAML is composed into nodes and project code is never imported or executed.
- Scoped package names in prose no longer produce path findings. Public checkout probes exposed that problem and a missing pnpm shorthand case before release.

## Verification evidence

| Check | Observed result |
| --- | --- |
| Windows x64, Python 3.12.14 | 168 tests passed with zero skips |
| Fresh installed wheels on Windows, Python 3.11.18, 3.14.11 and 3.15.3 | 168 tests passed with zero skips on each interpreter and the CLI reported 0.3.0 |
| Coverage.py 7.18.0, branch measurement enabled | 94% combined statement and branch coverage, 817 statements and 412 branches measured |
| Ruff lint and format | Passed |
| Strict mypy | Passed across eight source files |
| Strict self scan | One instruction file checked, zero findings |
| Source and wheel distributions | Both built successfully. Source archive contains the labeled examples and tests. |
| Dependency audit | No known vulnerabilities in installed runtime set, markdown-it-py 4.4.0, mdurl 0.1.2, PyYAML 6.0.5 |

Coverage includes the in-process tests. Subprocess CLI tests execute separately. The repository contains 26 authored [labeled examples](../tests/corpus.json), each with instruction text, a minimal checkout, an expected rule and location where applicable, and a rationale. These cover valid and stale local Python modules, declaration evidence, npm/pnpm/Yarn selection, missing scripts, unsupported selectors, Markdown links, scoped rules, path traversal, YAML and shell commands. The examples are executable through pytest on each supported CI platform.

GitHub [Checks](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/check.yml) runs pytest, Ruff, mypy, a strict scan and a distribution build on Windows, Ubuntu and macOS with Python 3.11 and 3.15. The [release workflow](https://github.com/titaniumnikhil/agentproof-instructions/actions/workflows/release.yml) builds and tests the wheel before publishing it. See the runs attached to the release commit for hosted results.

## Public checkout probes and labels

The following public checkouts were cloned on Windows and scanned without installing or executing project commands. The labels below are manually assessed examples from surrounding instruction text and checked repository metadata. These checks supplement the authored corpus.

| Repository and observed instruction | Expected outcome | Final scan |
| --- | --- | --- |
| [uv at d21a381](https://github.com/astral-sh/uv/blob/d21a381b1201e26b35bd77104d356b8ed40cd4b7/AGENTS.md#L13), line 13, abbreviated integration test path | No missing-file finding for ellipsis shorthand | One instruction file, zero findings |
| [OpenAI Python at da79333](https://github.com/openai/openai-python/tree/da79333394eaad9c64a4d277cd0ddfcd2562f413), root instructions | Scan completes | One instruction file, zero findings |
| [Vite at e89f649](https://github.com/vitejs/vite/blob/e89f649086e1fe3b5a8fa73185bffafdae01ed41/.github/copilot-instructions.md#L14), line 14, scoped plugin name next to source path | No false path finding on the package name | One instruction file, zero findings |
| [MCP TypeScript SDK at be37b5c](https://github.com/modelcontextprotocol/typescript-sdk/blob/be37b5cdb5842d3ba256162956489f1fdc06ab3a/test/e2e/CLAUDE.md#L84-L92), lines 84–92, named pnpm package and test/typecheck/lint commands | No path warning on the package name. The selected package exists and declares those scripts. Exec forms validate its selection. | Two instruction files, zero findings |

The public probes establish the documented examples. They do not establish recall or precision over the full contents of open-source repositories. The labeled corpus and its expected outcomes are reviewable and extensible.

## Score

| Category | 0.2 | 0.3 | Evidence |
| --- | ---: | ---: | --- |
| Functionality / 20 | 18 | 19 | Python module and workspace selectors work across the labeled forms. General semantic contradiction detection and complex dynamic command syntax remain limited. |
| Code quality / 15 | 14 | 15 | Shared option parsing, metadata module, type hints, bounded caches, no outstanding lint or type errors, regression coverage for supported forms. |
| Testing / 15 | 14 | 15 | 168 tests, 26 labeled examples, 94% combined coverage and four public checkout probes. Cross-platform CI supports repeatable verification. |
| Security / 15 | 14 | 14 | Read-only, no project code execution, guarded file reads, bounded metadata processing, advisory audit. Concurrent hostile filesystem mutation remains outside the stationary-checkout threat model. |
| Documentation / 10 | 10 | 10 | Updated grammar, severity, user examples, architecture, security and release review. |
| Architecture / 10 | 10 | 10 | Syntax parsing, metadata, inventory, checks and reporting have distinct responsibilities. |
| Developer experience / 10 | 9 | 10 | Existing install and CI workflow, exact selector and module diagnostics, explicit examples for common monorepo commands. Python remains the documented runtime. |
| Maintainability / 5 | 5 | 5 | Stable report schema, source fixtures, local and hosted verification, release workflow. |
| **Total / 100** | **94** | **98** | Two points retained for demonstrated scope and security limitations. |

This score evaluates the specified project deliverables. It is not a security certification or an independently measured marketplace ranking. Further work includes broader labeled field datasets, semantic reasoning, additional complex package-manager forms and stronger guarantees against concurrent filesystem tampering.

## Reference semantics

- [Python command line](https://docs.python.org/3/using/cmdline.html)
- [npm workspaces](https://docs.npmjs.com/cli/v11/using-npm/workspaces/)
- [pnpm filtering](https://pnpm.io/filtering) and [pnpm run](https://pnpm.io/cli/run)
- [Yarn workspace](https://yarnpkg.com/cli/workspace)
