# TrafficTwin

**Compare traffic and edge-computing scenarios, then follow a result back to its source.**

TrafficTwin is a local research workbench for traffic and vehicular edge computing (VEC). Open a pair of runs, replay events, inspect roadside queues and export a report with the inputs behind each comparison.

[**Download the offline demo**](examples/TrafficTwin-demo.zip?raw=true) · [First comparison](docs/demo_quickstart.md) · [Examples](examples/README.md) · [User guide](docs/user_guide.md) · [CLI](docs/reference/generated/command_index.md) · [Python API](docs/api_reference.md) · [All documentation](docs/index.md)

![The TrafficTwin workbench comparing baseline and stressed demand. The chart shows roadside load over five minutes and a table shows completion, latency, trip time and queue length.](docs/images/workbench.png)

To try it without installing anything, extract the [demo ZIP](examples/TrafficTwin-demo.zip?raw=true) and open `index.html`. Move the timeline to compare two runs, or choose **Replay → Jump to incident** to see what happened during the congestion example.

## Start locally

From the directory containing `pyproject.toml`, run this command with [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv run --locked --python 3.12 traffictwin start
```

Open [127.0.0.1:8501](http://127.0.0.1:8501) if the browser does not open automatically. The first launch installs dependencies and prepares eight synthetic examples in `.traffictwin-demo/`. Later launches reuse that workspace. No SUMO installation, provider credentials or external datasets are required.

Prefer pip, Windows PowerShell or a server-free run? See [installation and troubleshooting](docs/demo_quickstart.md). The [full demonstration](docs/standalone_demo.md) adds the larger multi-policy examples.

## Your first comparison

In **Home**, leave **Stressed demand** selected. The two runs differ in workload and roadside capacity. Look at the completion counts as well as the percentages.

| Measurement | Baseline | Stressed demand |
| --- | ---: | ---: |
| Tasks completed | 31 of 33 (93.9%) | 12 of 54 (22.2%) |
| 95th percentile task latency | 308.1 ms | 458.8 ms |
| Peak queue | 3 tasks | 4 tasks |

Choose **Open comparison → Changed inputs** to see what varied. Return to **Summary** to download the HTML report or JSON. Try **Partial evidence** next. A missing measurement stays unavailable.

These deterministic examples demonstrate the software. Several inputs change together, so the comparison cannot isolate a cause or predict city traffic.

## Work with your own data

| Goal | Where to start |
| --- | --- |
| Follow individual vehicles through an incident | [Replay example](examples/README.md#replay-a-congestion-incident) |
| Create a new synthetic run | [Scenario Builder](examples/README.md#create-your-own-run) |
| Change demand, incidents or infrastructure | [What-If Studio](docs/user_guide.md#what-if-studio) |
| Continue after a restart | [Reopen saved runs and comparisons](docs/user_guide.md#reopen-saved-work) |
| Inspect completed SUMO runs | [SUMO output import](docs/integration/sumo_output_adapter.md) · [Controlled example run](docs/integration/sumo_controlled_execution.md) |
| Bring CSV, Parquet or a run bundle | [Data contract](docs/data_contract.md) · [Import examples](examples/README.md) |
| Understand a metric or missing value | [Metric catalogue](docs/metrics_catalogue.md) · [Provenance](docs/user_guide.md#provenance-explorer) |
| Share a portable demonstration | [Offline explorer](docs/deployment.md) |
| Work with an existing Manchester workspace | [Local setup and source limits](docs/v07_usage.md) |

## Project

TrafficTwin is a **v0.7.0 research prototype**. The local analysis tools and synthetic examples work independently of the optional simulator and data integrations. See [architecture](docs/architecture_current_release.md), [limitations](docs/limitations_and_future_work.md), [contributing](CONTRIBUTING.md) and [changelog](CHANGELOG.md).

Use [CITATION.cff](CITATION.cff) to cite the software. The project licence is currently unspecified. Third-party examples retain their [source and licence notices](src/traffictwin/resources/examples/sumo/README.md).
