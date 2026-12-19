# Contributing

Open an issue with a small, fictional checkout that demonstrates the behavior. Pull requests are welcome for code, examples and documentation.

From the project directory, create a virtual environment with `python -m venv .venv`. Activate it using the [installation guide](docs/guide.md), then run:

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy
agentproof-instructions check --strict
python -m build
```

Add a regression test for changed behavior. A new rule needs a stable ID, a confidence classification, a location, a recommendation and an example where it stays silent. Update the guide and changelog. Keep reports deterministic and keep command validation read-only.

Maintainers version the distribution and Git tag together. Before a release, test the built wheel in an empty environment, review the source archive and record platform-specific results. Follow the [code of conduct](CODE_OF_CONDUCT.md).

After Checks passes on main, a maintainer can select **Actions → Publish release → Run workflow** on main. The workflow builds both distributions, installs and tests the wheel, and creates the matching GitHub release at the selected commit with both files attached. A duplicate version fails instead of replacing an existing release.
