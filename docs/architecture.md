# Architecture

The console entry point parses arguments and calls `scan(root)`. The configuration loader validates the root TOML file. Discovery walks directory entries without following links and records file kinds, a basename index and per-directory suggestion candidates. This includes untracked files in the working tree.

The Markdown layer uses markdown-it-py for block types and line maps, then extracts supported single-line inline syntax. It validates leading YAML mappings with PyYAML's base node composer. It never constructs application objects from YAML.

The checker resolves links relative to their source document. It resolves inline references and script commands relative to instruction scope. A package command walks from that scope towards the root to find a manifest. Parsed script names are cached for the scan. For rule comparisons the checker retains the first occurrence of a normalized directive and records paired positive/negative wording.

The report owns discovery results and sorted, deduplicated findings. Each finding records the source location, rule, severity, confidence, message and advice. Related evidence is optional. The CLI renders this model as escaped terminal text or schema-versioned JSON. Complete scans and incomplete scans have distinct exit codes.

The scanner has two direct runtime dependencies. Python's standard library handles TOML, JSON, the CLI, filesystem access and path suggestions. Tests exercise both the scanner interface and installed CLI behavior.

The command module tokenizes a bounded POSIX-style grammar without executing it. The checker keeps working-directory state within each shell fence and validates parsed commands against the inventory. Inline chains have separate scope. Unsupported forms generate review warnings. File reads verify descriptor identity and metadata changes before returning text.

The project metadata module reads package manifests, workspace declarations and Python dependency files from the bounded inventory. It resolves workspace selectors using cached membership and checks Python module paths without importing code. Static declaration and source evidence is separate from runtime availability.

The filesystem layer opens paths through pinned directory handles or POSIX directory descriptors. The input audit records consumed text using a context-local registry. A second inventory comparison and exact-text reread run before a report returns. The semantic layer normalizes supported directive wording into an action and polarity while deferring conditionals.

The Git snapshot reader verifies a commit graph and supplies a virtual Tree reader. Both scan modes share discovery policy, project metadata checks, semantic analysis and reporting. Snapshot reports include their commit and tree IDs. Semantic claims carry normalized action, polarity, heading context, conditional context and optional exclusive choice, and comparisons are indexed by action domain.
