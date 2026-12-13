# Contributing to TrafficTwin

Start with a reproducible example. A useful bug report includes the command or page, expected and actual behaviour, Python and TrafficTwin versions, and the smallest synthetic input that reproduces it. Keep provider keys, real workspaces, personal paths and unpublished research out of issues and patches.

## Set up a checkout

Use a full Git clone and create a branch from current `main`. The release tests need Git history and two reference commits on research branches. A source ZIP is enough to run the app.

[Install uv](https://docs.astral.sh/uv/getting-started/installation/) and run the following commands from the repository root.

```bash
uv sync --locked --python 3.12 --extra dev --extra vec-runner
uv run --locked traffictwin start --prepare-only
uv run --locked python examples/first_comparison.py
```

The development environment includes packages for the integration tests. The ordinary installation needs neither optional extra. Keep the generated `.traffictwin-demo/` directory local.

## Make a change

- Keep calculations in the library. Both the CLI and Streamlit should use the same validation, metrics, comparison and provenance logic.
- Carry the evidence source, units, denominators and missing-value states through every display and export. Add a regression test that would have failed before the fix.
- Keep demo changes synthetic. A missing optional integration should leave the core workflow usable. Preserve third-party notices and the exact bytes of archived inputs.
- For interface changes, check the first visit, a return visit, narrow screens, light and dark modes and keyboard operation. Use readable labels and keep specialist controls discoverable.
- For changed commands, refresh the [command index](docs/reference/generated/command_index.md) and `docs/reference/generated` with `uv run --locked python scripts/generate_reference_docs.py`. For offline explorer changes, regenerate the ZIP with `uv run --locked python scripts/build_example_archive.py` and inspect it.

## Check the result

Run the relevant tests as you work. For changes to installation or the first comparison, start here.

```bash
uv run --locked python -m pytest tests/integration/test_workspace_start.py tests/unit/test_demo_distribution.py
uv run --locked python scripts/build_example_archive.py --check
```

Before integration, use the checks in [CI](.github/workflows/ci.yml). The main local commands are below.

```bash
uv lock --check
uv run --locked python scripts/verify_research_archives.py
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy
uv run --locked python -m pytest --cov=traffictwin --cov-report=term-missing
uv run --locked python -m build
```

The [installed-app check](scripts/check_installed_app.py) runs with the Python interpreter of a clean virtual environment containing the built wheel. It starts from a temporary working directory to catch missing package files. Use `--all-pages` to test every direct link. For a local Unix shell, use the following commands after building the package.

```bash
TEST_ENV="$(mktemp -d)"
uv venv --python 3.12 "$TEST_ENV"
uv pip install --python "$TEST_ENV/bin/python" dist/*.whl
"$TEST_ENV/bin/python" scripts/check_installed_app.py --all-pages
```

## Submit for review

Describe the user-visible change, the exact revision you tested, the checks you ran and any remaining limitations. Do not report a skipped test as passed. Keep experimental claims separate from software checks. Follow the [repository instructions](AGENTS.md) for independent review and the current research execution boundaries.

[Architecture](docs/architecture_current_release.md) · [Developer guide](docs/developer_guide.md) · [Research archive policy](scripts/verify_research_archives.py) · [Documentation](docs/index.md)
