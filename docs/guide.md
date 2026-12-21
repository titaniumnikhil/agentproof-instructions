# User guide

## Install and try it

You need Python 3.11 or newer. Download or clone the AgentProof source and open a terminal in the directory containing `pyproject.toml`. Run `python -m venv .venv` to create a separate installation. On Windows, if the launcher is named `py`, use `py -m venv .venv`.

- PowerShell: activate with `.\.venv\Scripts\Activate.ps1`. If execution policy prevents activation, use `.\.venv\Scripts\python.exe -m pip install .` and `.\.venv\Scripts\agentproof-instructions.exe check examples/shop` directly.
- macOS and Linux: activate with `source .venv/bin/activate`. Use `python3` to create the environment if needed.

Install with `python -m pip install .` and check `agentproof-instructions --version`. To install a downloaded wheel instead, run `python -m pip install ./agentproof_instructions-0.5.0-py3-none-any.whl` from the directory containing it. Installation retrieves missing dependencies.

Run `agentproof-instructions check examples/shop`. The sample intentionally fails on line 3. Open the example's package.json to see the actual script name, then edit the instruction to match it. Scan again. The expected result is one checked file and zero findings.

## CLI

```text
agentproof-instructions --version
agentproof-instructions check [DIRECTORY] [--format text|json] [--strict] [--revision COMMIT]
```

The directory defaults to the current working directory. The scanner searches it recursively. An empty result set from discovery produces the warning `input.empty`.

| Exit | Meaning |
| --- | --- |
| 0 | Completed with no errors. Warnings are permitted by default. |
| 1 | Completed with an error, or with any reported finding under strict mode. |
| 2 | Usage error or incomplete scan, including invalid configuration, unreadable input and size limits. |

JSON results have `schema_version`, `files` and `findings`. Each finding contains a repository-relative file and a one-based line, plus a rule, severity, confidence, message, advice and nullable related location. Scan failures requested as JSON return an `error` field. Argument parser errors go to standard error. To save a report, redirect stdout to a file outside the checkout.

## What is recognized

- Any directory: AGENTS.md, CLAUDE.md, GEMINI.md and legacy .cursorrules.
- Files directly inside .cursor/rules ending in .mdc or .md, including under a subproject.
- Root .github/copilot-instructions.md and .instructions.md files under .github/instructions.
- Single-line Markdown links and images resolve relative to the document. Query strings and anchors are stripped. External URLs are skipped. Use relative links, forward slashes and exact filename case across platforms. Use a trailing slash to require a directory.
- Inline code with a slash or a recognized file extension can identify a path. Its findings are heuristic warnings because prose may use shorthand. Ellipsis path components are skipped. The containing instruction directory is its base. For Cursor rule files, the base is the directory containing .cursor. For Copilot-specific files, it is the root.
- Inline commands and shell fences accept literal npm, pnpm and Yarn run commands. The closest package.json in scope supplies the script names. npm --prefix, pnpm --dir or -C, and yarn --cwd can select a package directory. Run arguments after a literal -- are accepted. Other run flags produce command.unsupported warnings.
- Literal cd changes the directory for subsequent commands in the same fence, including commands joined with &&. Each fence starts in instruction scope. Inline chains have their own scope. Invalid or unsupported directory changes stop further checking in that fence. Missing directories produce findings.
- Python, Node and shell script invocations check quoted or unquoted literal filenames. A standalone ./script also identifies a script. make with explicit targets checks the first GNUmakefile, makefile or Makefile in the working directory. Includes, variables, conditional directives, patterns and continuations produce a review warning.
- Recognized command forms with expansions, pipelines, redirections, malformed quotes or other unsupported operators produce command.unsupported warnings. Other executables have no validation rules. Script availability cannot establish runtime success.
- Python module invocations and package workspace selectors have additional checks described below. Inline scoped package names such as @team/ui are treated as package names.
- Opposing directive checks support must, should, shall, always, never, do not, don't and avoid, with optional you or agent subjects for modal forms. Selected action synonyms normalize execute/invoke to run, modify/change to edit, delete/erase to remove and utilize to use. Test-suite wording normalizes to tests. For example, “Always execute the test suite” conflicts with “Never run tests.” The resulting rule.opposite warning includes both source locations and heuristic confidence.
- Alternative wording and conditions outside the supported forms are deferred for human interpretation. The checker uses a bounded English grammar and lexicon. General semantic reasoning, multilingual instructions and inferred condition applicability remain outside that grammar. Same-directory AGENTS.md, CLAUDE.md and GEMINI.md share a comparison group. Other files are compared internally.
- Version 0.5 additionally compares matching if/when, unless, before and after contexts, passive obligations such as “tests must be run” or “testing is mandatory,” and explicit exclusive tool choices such as “Use only npm for dependencies.” A prohibition on tests covers unit, integration and end-to-end tests. An explicit requirement for all tests covers those categories. Positive conjunctions can contribute multiple obligations. Ambiguous negative conjunctions are deferred. Matching conditions use literal normalized wording, so broader logical equivalence and domain knowledge still require review.
- Headings from level two onwards define comparison contexts, including parent headings. This separates platform and workflow sections. Same heading contexts in same-directory AGENTS.md, CLAUDE.md and GEMINI.md can be compared across files.
- A leading YAML header must be a mapping and close within the first 201 lines. Scope metadata is not interpreted. The Markdown checks skip HTML blocks, paragraphs with HTML comments, multiline code spans and non-shell code fences.

### Python modules

Use `python -m package.module` or `python3 -m package.module`. The checker looks for a literal .py file or package __main__.py under the command's working directory and its conventional src directory. An absent local entry point or unrecognized module produces a command.module heuristic warning. The scanner also recognizes top-level standard-library names and normalized distribution names in the nearest pyproject.toml or conventional requirements.txt, requirements-dev.txt and requirements-test.txt. This is evidence of declaration and location. Python's import path, installed packages, distribution aliases, native extensions, runtime execution and version-specific standard-library availability require separate verification. Requirements includes and remote URLs are skipped.

### Workspace commands

| Manager | Supported examples |
| --- | --- |
| npm | `npm -w @team/ui run build`, `npm run build --workspace=packages/ui`, `npm -w ui -w api run test`, `npm run test --workspaces` |
| pnpm | `pnpm --filter @team/ui run build`, `pnpm -F ui test`, `pnpm --filter "./packages/**" run test`, `pnpm --filter "@team/*" run build`, `pnpm --filter ui exec tool` |
| Yarn | `yarn workspace @team/ui run build` |

npm and Yarn membership comes from the closest enclosing package.json containing a workspaces list or packages list. pnpm uses the closest pnpm-workspace.yaml. Membership patterns support literal path components, *, ?, ** and leading exclusions. The scanner uses only included checkout manifests, so ignored or generated packages are outside its inventory. It warns for unsupported workspace patterns, graph and git selectors, and ambiguous pnpm short names. The pnpm exec form checks selection only. Common pnpm test, build, lint and typecheck shorthand checks the script. For multi-package pnpm runs where at least one member defines the script, missing scripts in other selected members produce heuristic warnings because pnpm can skip those members. Explicit script checks do not resolve binaries or determine if a command will succeed.

## Configure a scan

Create `agentproof.toml` in the directory passed to `check`. All keys are optional. Unknown keys and invalid values produce exit 2.

```toml
max_lines = 250
exclude_dirs = ["vendor", "generated"]
ignore = ["rule.duplicate"]
```

The positive line limit defaults to 250 and accepts up to 100000. Directory exclusions match exact directory names at any depth. They add to common exclusions such as .git, node_modules, .venv, build and dist. The scan uses the working tree, including untracked files. It does not interpret .gitignore.

| Rule | Meaning |
| --- | --- |
| path.missing | Literal target absent |
| path.directory / path.file | Target has the wrong type for the reference |
| path.boundary | Target is outside the inventory or traverses an excluded or linked location |
| command.script / command.manifest | Missing named script or enclosing manifest |
| command.target / command.unsupported | Missing Make target or recognized syntax needing manual review |
| command.module / command.workspace | Python module needing review or an unmatched workspace selection |
| rule.duplicate / rule.opposite | Heuristic comparison with another directive |
| size.lines | Heuristic file length warning |
| input.frontmatter / input.empty | Invalid header or no discovered files |

Ignoring a rule suppresses its findings. Invalid config, unreadable inputs and invalid package manifests are operational errors.

## Pull request checks in another repository

The project's own CI builds and tests the scanner. For a consumer repository, check out the pull request's files and install a trusted scanner wheel. Once the GitHub release is published, this workflow runs the check on every pull request. For stricter supply-chain controls, use an internally verified wheel and dependency lock.

```yaml
name: Instruction checks
on: [pull_request]
permissions:
  contents: read
jobs:
  instructions:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: "3.12"
      - run: python -m pip install https://github.com/titaniumnikhil/agentproof-instructions/releases/download/v0.5.0/agentproof_instructions-0.5.0-py3-none-any.whl
      - run: agentproof-instructions check --strict
```

## Troubleshooting

**Command unavailable.** Activate the environment used for installation, or use its executable directly. `python -m agentproof_instructions.cli check` also works with the installed package.

**Unexpected missing target.** Check capitalization, the instruction scope and whether the reference should be a Markdown link. For a package script, inspect the closest manifest in the instruction's scope.

**A reference was missed.** Try a literal single-line Markdown link or one of the documented command forms. A clean report cannot establish runtime success or general semantic consistency.

**Scan incomplete.** Check UTF-8 encoding, permissions, TOML and package manifest syntax. Choose a smaller root for oversized repositories. Filesystem links require an explicit review of the actual target in its own checkout.

## Checkout consistency

Scans use descriptor-relative no-follow reads on POSIX and pinned native handles on Windows. A second inventory pass checks file identity and metadata. Every consumed instruction or metadata document is read again and compared with the exact text used for the report. A detected mutation or sharing conflict exits with code 2. Retry from a stable checkout. Scanning performs additional reads, so the cost grows with both inventory size and instruction count.

## Atomic commit snapshots

Install Git 2.45 or newer and choose a commit to check.

```sh
agentproof-instructions check . --revision HEAD --strict
agentproof-instructions check . --revision v0.5.0 --format json
```

The revision resolves once to a full commit object ID. The scanner verifies the commit, reconstructs and verifies its tree objects, and verifies every consumed blob against its object ID. Inventory and content therefore come from one immutable commit graph. A moving branch or concurrent working-tree writer cannot mix newer files into that input. JSON adds a source object containing type, commit and tree. Text output includes the commit ID.

Configuration comes from the selected commit. Commit-mode scans work in normal and bare repositories and perform no checkout, extraction, index update or commit creation. The default working-tree mode remains available for checking uncommitted edits. To include such edits in atomic input, select a commit that already contains them. Commit-mode scans require the referenced objects to be locally available. Missing or corrupt objects cause exit 2, and lazy fetching and replacement refs are disabled.

Snapshot inventory includes up to 100,000 entries, subject to the existing inclusion policy. The raw Git listing is capped at 32 MiB, text inputs at 512 KiB each and consumed snapshot evidence at 33 MiB total. Each Git subprocess has a 30-second timeout. Symlinks and submodules form boundaries. Git executable, repository configuration and the local object store are part of the trusted environment. Filesystem snapshots of a live uncommitted directory are provided by the operating system.
