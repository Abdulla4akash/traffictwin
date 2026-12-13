# Release Guide

TrafficTwin `0.7.0` is the current research-prototype package identity on `main`. It includes the
import-first analysis baseline, audited Randy/VEC integration, bounded Manchester source workflows,
the task-oriented UI and the additive Meeting 3 platform surfaces.

The immutable `v0.6.0` tag remains the frozen comparison baseline. Version `0.7.0` does not imply
production readiness, complete Manchester telemetry, public deployment or acceptance of a
capability whose evidence gate remains open. Consult `docs/implementation-status.md` before making
any operational or scientific claim.

## Release Status

- Package version: `0.7.0`
- Release label: `v0.7.0 research prototype`
- Licence: not yet specified
- Production status: research prototype, not production-ready

## Pre-Release Checks

```bash
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python scripts/verify_research_archives.py
.venv/bin/python scripts/build_example_archive.py --check
.venv/bin/python examples/first_comparison.py
.venv/bin/python -m pytest --cov=traffictwin --cov-report=term-missing
.venv/bin/traffictwin doctor --format text
.venv/bin/traffictwin demo initialise .release-demo
.venv/bin/traffictwin synthetic verify .release-demo
.venv/bin/traffictwin report full .release-demo/bundles/stressed_demand \
  --comparison-baseline .release-demo/bundles/baseline \
  --output .release-demo/reports/full.html
.venv/bin/python scripts/verify_release.py
.venv/bin/python -m build
uv lock --check
```

## Package Build

Install build tooling through the development extra:

```bash
python -m pip install -e ".[dev,vec-runner]"
python -m build
```

This should create `dist/*.whl` and `dist/*.tar.gz`.

The committed `uv.lock` pins the complete dependency graph. Recreate a development environment with:

```bash
uv sync --locked --extra dev --extra vec-runner
```

## Clean Installation Smoke

Use a temporary virtual environment:

```bash
TEST_ENV="$(mktemp -d)"
python3.12 -m venv "$TEST_ENV"
"$TEST_ENV/bin/python" -m pip install dist/traffictwin-0.7.0-py3-none-any.whl
"$TEST_ENV/bin/python" scripts/check_installed_app.py --all-pages
```

## Git Tag Instructions

Only tag after quality gates pass:

```bash
git tag -a v0.7.0 -m "TrafficTwin v0.7.0 research prototype"
git push origin v0.7.0
```

## Release Checklist

- [ ] Working tree clean.
- [ ] Quality gates pass.
- [ ] `traffictwin doctor` reports no blocked required checks for the release environment.
- [ ] Standalone workspace initialises.
- [ ] Streamlit dry-run command prints expected command.
- [ ] Reports contain no real-data claims.
- [ ] No private credentials or large data are committed.
- [ ] Licence status remains explicit.
- [ ] Synthetic Netlify site manifest reports `synthetic: true` and `live_data: false`.
- [ ] Private TOS supervisor pack checksums pass, when the external package is available.
- [ ] No public TOS atlas is staged without recorded publication permission.
- [ ] Repository `CITATION.cff` and any archive-specific authors/identifier/date are reviewed.
- [ ] Every release research object passes `traffictwin archive verify`; imported public raw
      embed/reference has recorded permission basis and licence, otherwise use `exclude`.

Related documents:

- [v0.7 technical release-readiness audit](quality/v07_release_readiness_audit_20260802.md)
- [v0.7 local-input and handoff audit](quality/v07_local_input_and_handoff_audit_20260802.md)
- [Standalone demo](standalone_demo.md)
- [Testing strategy](testing_strategy.md)
- [Reproducibility](reproducibility.md)
- [Limitations and future work](limitations_and_future_work.md)
- [Deployment](deployment.md)
- [Supervisor and viva pack](supervisor_pack.md)
- [RO-Crate research objects and citation](research_objects.md)
