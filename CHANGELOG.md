# Changelog

## 0.1.0

Initial release of AgentProof's local instruction checker.

- Discover agent instructions across nested projects and common assistant formats.
- Check local links, script paths and named package scripts. Suggest a nearby or uniquely named target when available.
- Flag repeated and literally opposed directives with paired locations.
- Emit terminal or JSON reports, configure rules with TOML and use exit codes in CI.

Install from the release wheel or source checkout. The first version covers literal, single-line references and a small command grammar. See the [guide](docs/guide.md) for the exact scope.

## Versioning

Versions follow major.minor.patch. During 0.x, a minor release may change rule behavior or the public interface. Patch releases address defects in the documented behavior. JSON reports carry a separate schema version for structural changes.
