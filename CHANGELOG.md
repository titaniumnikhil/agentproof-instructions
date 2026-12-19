# Changelog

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
