# Sharing and deployment

Use the offline explorer when a reader only needs to inspect examples. Use the local app or container to create scenarios and import your own files.

## Offline explorer

[Download the demo ZIP](../examples/TrafficTwin-demo.zip?raw=true), extract the folder and open `index.html`. Keep the reports beside the page. No server, account or network connection is required.

![The offline explorer with a stressed-demand comparison, sampled chart, time control and readings for both runs.](images/offline-demo.png)

The explorer contains one baseline and five synthetic variations. Select a signal and move the time control to compare a pair of samples. Choose **Replay** to follow a vehicle through its recorded positions. **Play** advances one saved frame at a time. Task arrivals and completions refer to the displayed time window. The headline metrics, rule statuses and reports describe the entire run. The five HTML reports also open with JavaScript disabled.

Generate your own local copy of the site from a checkout with [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv run --locked traffictwin start .netlify-demo --prepare-only
uv run --locked traffictwin release stage-demo-site .netlify-demo --output public
uv run --locked python scripts/build_example_archive.py --check
```

Open `public/index.html`. Staging checks the example data before writing the site. Use a fresh output path to keep an earlier build. The last command independently rebuilds the distribution in a temporary directory and checks the bytes against `examples/TrafficTwin-demo.zip`.

## Netlify Static Demonstration

The [Netlify configuration](../netlify.toml) stages the same example site into `public/`. The generated `site-manifest.json` includes scenario IDs, package and licence status, source flags and file hashes. It declares `synthetic: true`, `live_data: false` and `external_integration: false`. Staging is a local operation. Publishing needs a separate deployment.

## Streamlit Container

The root `Dockerfile` builds the complete standalone Streamlit application with an initialised
synthetic workspace:

```bash
docker build -t traffictwin:0.7.0 .
docker run --rm -p 127.0.0.1:8501:8501 traffictwin:0.7.0
```

Open [127.0.0.1:8501](http://127.0.0.1:8501). The app runs as a non-root user and the image includes a Streamlit health check. The disposable container contains the starter, packaged CSV and completed synthetic SUMO files. It needs no TOS data, simulator binary, checkpoint or credential. Download reports before stopping it. Files saved inside the container are removed with `--rm`.

Keep this local workbench on loopback. It can read files and write outputs inside its environment. Do not expose it as an unauthenticated public service.

## TOS Atlas Publication

Local/private atlas generation remains available through `results-pack` and `supervisor-pack`.
Public staging requires a separate attestation:

```bash
traffictwin integration tos stage-public-atlas TOS_DATA_PATH \
  --output public-tos-atlas \
  --confirm-publication-permission
```

Do not use that flag until written permission has actually been obtained. The repository licence is
also not yet specified.

## Security Boundary

- Static deployment contains no SQLite database or raw bundle files.
- The static site uses escaped embedded JSON and finite numeric serialization.
- Netlify headers disable framing, MIME sniffing, camera, microphone, and geolocation.
- The container runs only the packaged Streamlit entry point.
- Neither deployment executes imported bundle contents.

## Related Documents

- [Standalone demo](standalone_demo.md)
- [Security and privacy](security_and_privacy.md)
- [Release guide](release_guide.md)
- [Limitations and future work](limitations_and_future_work.md)
