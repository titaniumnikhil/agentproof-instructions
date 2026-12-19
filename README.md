# AgentProof

**Make AI Instructions Trustworthy.**

AgentProof checks the instructions that AI coding assistants read in your repository. If someone renames a build script, the software may still pass its tests while `CLAUDE.md` keeps telling developers and agents to run the old command. AgentProof points to that line and shows what the checkout contains.

## Install

Install [Python 3.11 or newer](https://www.python.org/downloads/). From a downloaded or cloned copy of this project, run:

```sh
python -m pip install .
agentproof-instructions --version
```

The package and CLI use the name **agentproof-instructions**. Installation from a published wheel and virtual environment instructions are in the [user guide](docs/guide.md).

## First scan

```sh
agentproof-instructions check examples/shop
```

The sample includes a stale test command. The report points to the instruction and the manifest:

```text
Checked 1 instruction file(s).
ERROR [command.script, deterministic] AGENTS.md:3  Script 'test-unit' is absent from package.json. (see package.json)
  Check whether 'test:unit' is intended.
1 finding(s).
```

Change the example instruction to `npm run test:unit` and scan it again. To check your own checkout, replace `examples/shop` with its directory. Use `--format json` for automation and `--strict` to make warnings fail CI.

## Checks

| Input | What gets checked |
| --- | --- |
| AGENTS.md, CLAUDE.md, GEMINI.md, Cursor and Copilot instructions | Recursive discovery, including nested project instructions |
| Markdown links, inline paths and literal script commands | Missing targets, directory/file mismatches, possible replacements. Ambiguous inline paths carry heuristic confidence. |
| npm, pnpm and Yarn explicit run commands | Script names in the nearest enclosing package.json |
| npm, pnpm and Yarn workspace commands | Membership, selectors and scripts in selected package manifests |
| Python module invocations | Local module files, package entry points and declared dependencies, with heuristic warnings |
| Literal directory changes, quoted paths and Make targets | Working directories inside each shell fence, package directory options and simple Makefiles |
| Repeated and opposing English directives | Heuristic normalization of modals, negation and selected action synonyms, with both evidence locations |
| Instruction length and YAML headers | Configurable line budget and basic front matter syntax |

Scans read the working tree. They run offline, leave files untouched and never execute instruction commands. A clean report means the supported checks found no issues. See the [supported grammar, configuration and exit codes](docs/guide.md) and the [security model](SECURITY.md).

## Project

- [Architecture](docs/architecture.md) and [research](docs/research.md)
- [Contributing and running tests](CONTRIBUTING.md)
- [Roadmap](docs/roadmap.md) and [release notes](CHANGELOG.md)
- [MIT license](LICENSE)
