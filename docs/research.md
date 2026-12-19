# Research and scope for 0.1

A renamed script can pass the application's tests while leaving agent instructions broken. The first release checks literal references and common script invocations against a local checkout. These checks overlap with existing tools. The reason to ship them together here is a small Python CLI that handles several instruction formats, monorepo package scripts, and paired evidence for a deliberately narrow set of English rules.

| Project inspected | What its repository describes | How to choose |
| --- | --- | --- |
| [agent-lint](https://github.com/xZombiee/agent-lint) | Broken references, script drift, tool mismatches and narrow contradictions | Closest overlap. Consider it for its Node ecosystem and agent-oriented summaries. |
| [agentslint](https://github.com/jyablonski/agentslint) | AGENTS.md integrity with Git-aware inventory and validation for several language tools | Consider it for tracked-file semantics and a wider command grammar. |
| [agnix](https://github.com/agent-sh/agnix) | Broad agent configuration linting, editor tooling and fixes | Consider it for editor integration and configuration schemas. |

AgentProof's scope is a working-tree check with explicit confidence labels, repository-relative evidence, exact Markdown line numbers for supported forms, and no Git or network requirement during scanning. These are design choices, not claims of unique capabilities. General language understanding, autofixes and execution are outside the MVP.

The [agentproof distribution](https://pypi.org/project/agentproof/) and [agentproof command](https://pypi.org/project/agentproof-cli/) are in use. The public repository lookup under titaniumnikhil and PyPI lookup for agentproof-instructions both returned 404 during planning. Use the qualified name for all installable identifiers. A lookup does not reserve a package name or establish trademark rights.
