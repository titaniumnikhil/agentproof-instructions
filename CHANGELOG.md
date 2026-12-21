# Changelog

## 0.5.0

- Add --revision for atomic Git commit input. Resolve a commit once, verify its object graph and consumed blobs, scan without extracting files, and include commit and tree provenance.
- Keep snapshot reads offline, disable replacement refs and lazy fetching, and enforce per-object, inventory, aggregate evidence and subprocess limits.
- Extend semantic checks to shared conditions, passive requirements and prohibitions, explicit exclusive tools, conjunctive obligations and test-category relationships.
- Respect heading context to reduce conflicts across separate platform or workflow sections.
- Expand the labeled corpus and add tests for concurrent working-tree edits, moving refs, replacement refs, corrupted input, bare repositories, SHA-256 repositories and committed configuration.

## 0.4.0

- Normalize a bounded English directive grammar across modal verbs, negation, action synonyms and test-suite wording. Report opposing actions with both source locations and heuristic confidence.
- Defer conditional and alternative directives that need richer context reasoning.
- Open POSIX input paths through pinned directory descriptors with no-follow flags.
- Pin Windows ancestor directories and use native sharing restrictions to block file writes and renames during reads.
- Rewalk inventory before completing the scan and compare the exact text of every consumed input again before returning a report.
- Add paraphrase, scope, mutation, cross-process sharing and POSIX parent-swap regression tests.

## 0.3.0

- Check Python module invocations using local source, package entry points, standard-library names and declared dependencies.
- Resolve npm workspace names, directory selectors, repeated selectors and all-workspace runs, pnpm exact names and simple patterns, and Yarn workspace names.
- Check pnpm workspace selectors for common script shorthand and exec commands.
- Recognize scoped package names in prose and eliminate a false path warning found on public checkouts.
- Bound aggregate project metadata reads, cache manifest lookups and reject linked workspace manifests.
- Add 26 labeled instruction examples and regression tests spanning Python, JavaScript monorepos and mixed assistant formats.

Module findings use heuristic warning severity because the application's actual Python environment may differ. Workspace graph selectors and complex shell forms still require review.

## 0.2.0

- Validate literal cd commands and && chains, quoted script paths and package directory flags.
- Check explicit targets in simple Makefiles. Dynamic Make syntax produces a review warning.
- Report unsupported shell forms for recognized commands.
- Treat ambiguous inline path references as heuristic warnings and skip ellipsis placeholders.
- Check file identity before reading and metadata after reading, use no-follow opens where available, and recheck directory links before traversal.
- Add regression coverage for directory scopes, package flags, mutation, Make syntax and a 2,000-file inventory.
- Record scans of pinned public checkouts and retain the bounded command grammar and read-only operation.

## 0.1.0

Initial release of AgentProof's local instruction checker.

- Discover agent instructions across nested projects and common assistant formats.
- Check local links, script paths and named package scripts. Suggest a nearby or uniquely named target when available.
- Flag repeated and literally opposed directives with paired locations.
- Emit terminal or JSON reports, configure rules with TOML and use exit codes in CI.

Install from the release wheel or source checkout. The first version covers literal, single-line references and a small command grammar. See the [guide](docs/guide.md) for the exact scope.

## Versioning

Versions follow major.minor.patch. During 0.x, a minor release may change rule behavior or the public interface. Patch releases address defects in the documented behavior. JSON reports carry a separate schema version for structural changes.
