# TrafficTwin Deployment Targets

For an install-free preview, [download the offline explorer](../examples/TrafficTwin-demo.zip?raw=true), extract it and open `index.html`. The [deployment guide](../docs/deployment.md) explains how to prepare and check the files.

## Netlify Static Demonstration

The root `netlify.toml` builds a public-safe site from repository-generated **synthetic fixtures
only**. The build initialises a temporary standalone workspace and stages precomputed metrics,
diagnostic statuses, and deterministic HTML reports under `public/`.

It does not include Randy's TOS package, live data, raw bundles, SQLite state, or a Python runtime.
The scenario selector is client-side inspection of precomputed values; it does not calculate
metrics in the browser.

Build locally with:

```bash
traffictwin start .netlify-demo --prepare-only
traffictwin release stage-demo-site .netlify-demo --output public
netlify dev --dir public
```

## Streamlit Container

The root `Dockerfile` packages the full standalone synthetic Streamlit application. It creates the
eight-scenario workspace at first launch under a non-root user. It exposes port `8501`.

```bash
docker build -t traffictwin:0.7.0 .
docker run --rm -p 127.0.0.1:8501:8501 traffictwin:0.7.0
```

Use [the local app](http://127.0.0.1:8501) and download reports before stopping the container. It includes completed synthetic SUMO outputs. It bundles neither an external TOS package nor a SUMO runtime.

## TOS Publication Gate

Private TOS supervisor packs can be generated locally. Public atlas staging is a separate command
that refuses to run without `--confirm-publication-permission`. Supplying that flag is an explicit
human attestation; TrafficTwin cannot infer permission.

The repository licence is not yet specified. Do not describe either target as production-ready.
