# cuneifox-cli

Metadata-only compatibility package for the Cuneifox CLI. It owns no Python
modules or console scripts; it depends on the matching `cuneifox` core
distribution, which provides the `cuneifox` command and the CLI/SDK runtime.
It exists so tooling or environments that name `cuneifox-cli` resolve the same
version as the core instead of an older layout.

Build the wheel family (core, modules and this metapackage) from the repository
root; this creates local artifacts only and never uploads or installs packages:

```bash
python scripts/build_modules.py --output dist/modules
```

Install it into a fresh environment from that local wheelhouse together with
its core dependency:

```bash
python3 -m venv .venv-cli
source .venv-cli/bin/activate
python -m pip install --upgrade pip
python -m pip install --find-links dist/modules cuneifox-cli
```

For a source checkout you do not need this package: install the repository root
editable and use the `cuneifox` command directly:

```bash
python -m pip install -r requirements/full.txt
python -m pip install -e . --no-deps
```

No hosted package index is assumed; install from local wheels or the source
tree. See `docs-for-dev/MODULES.md` for the full module layout and upgrade
procedure.
