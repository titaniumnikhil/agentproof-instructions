# User guide

## Install and try it

You need Python 3.11 or newer. Download or clone the AgentProof source and open a terminal in the directory containing `pyproject.toml`. Run `python -m venv .venv` to create a separate installation. On Windows, if the launcher is named `py`, use `py -m venv .venv`.

- PowerShell: activate with `.\.venv\Scripts\Activate.ps1`. If execution policy prevents activation, use `.\.venv\Scripts\python.exe -m pip install .` and `.\.venv\Scripts\agentproof-instructions.exe check examples/shop` directly.
- macOS and Linux: activate with `source .venv/bin/activate`. Use `python3` to create the environment if needed.

Install with `python -m pip install .` and check `agentproof-instructions --version`. To install a downloaded wheel instead, run `python -m pip install ./agentproof_instructions-0.2.0-py3-none-any.whl` from the directory containing it. Installation retrieves missing dependencies.

Run `agentproof-instructions check examples/shop`. The sample intentionally fails on line 3. Open the example's package.json to see the actual script name, then edit the instruction to match it. Scan again. The expected result is one checked file and zero findings.

## CLI

```text
agentproof-instructions --version
agentproof-instructions check [DIRECTORY] [--format text|json] [--strict]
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
- Recognized command forms with expansions, pipelines, redirections, malformed quotes or other unsupported operators produce command.unsupported warnings. Other executables and Python module invocations have no validation rules. Script availability cannot establish runtime success.
- Repeated directives must start with **always**, **never**, **do not**, **must**, **use** or **run**. Matching normalizes case, whitespace and final periods or exclamation marks. Opposites must start with literally opposed prefixes and have identical remaining text. Examples include “Always run tests” and “Never run tests.” Interpret both findings in context. Same-directory AGENTS.md, CLAUDE.md and GEMINI.md share a comparison group. Other files are compared internally.
- A leading YAML header must be a mapping and close within the first 201 lines. Scope metadata is not interpreted. The Markdown checks skip HTML blocks, paragraphs with HTML comments, multiline code spans and non-shell code fences.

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
      - run: python -m pip install https://github.com/titaniumnikhil/agentproof-instructions/releases/download/v0.2.0/agentproof_instructions-0.2.0-py3-none-any.whl
      - run: agentproof-instructions check --strict
```

## Troubleshooting

**Command unavailable.** Activate the environment used for installation, or use its executable directly. `python -m agentproof_instructions.cli check` also works with the installed package.

**Unexpected missing target.** Check capitalization, the instruction scope and whether the reference should be a Markdown link. For a package script, inspect the closest manifest in the instruction's scope.

**A reference was missed.** Try a literal single-line Markdown link or one of the documented command forms. A clean report cannot establish runtime success or general semantic consistency.

**Scan incomplete.** Check UTF-8 encoding, permissions, TOML and package manifest syntax. Choose a smaller root for oversized repositories. Filesystem links require an explicit review of the actual target in its own checkout.
