# Your first comparison

Start with a synthetic example. You can inspect the numbers, change the scenario and export a report without a simulator, provider credentials or a Manchester workspace.

## Try it without installing anything

[Download the offline demo](../examples/TrafficTwin-demo.zip?raw=true), extract the folder and open `index.html`. Pick a variation and move the time slider. For **Stressed demand**, try **Replay → Jump to incident** and step forward to compare task events at 150 s. The baseline and five variations include precomputed metrics, input changes and diagnostic rule status. Keep the HTML files together so the report links work. The interactive charts use local JavaScript. You can read the five reports with scripts disabled.

For a new scenario or your own files, install the app below.

## Install and launch

Use a checkout of this revision or select **Code → Download ZIP** on GitHub and extract the source. Open a terminal in the directory containing `pyproject.toml`. The first install needs internet access. Python 3.11 and 3.12 are the project’s test targets.

### With uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run the following command. It uses the repository’s dependency lock.

```bash
uv run --locked --python 3.12 traffictwin start
```

### With pip on macOS or Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
traffictwin start
```

### With pip on Windows PowerShell

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install .
.venv\Scripts\traffictwin.exe start
```

The app uses [127.0.0.1:8501](http://127.0.0.1:8501) on this computer. Leave the terminal open. Press **Ctrl+C** to stop the server. Start it again from the same directory to reuse your work.

## Read the first result

1. On **Home**, leave **Stressed demand** selected. Look at the **RSU load** trace for `rsu-1`. A roadside unit (RSU) handles computing tasks. Each point shows a sampled reading.
2. Choose **Queue** and hover at 210 seconds. The baseline has three tasks waiting and the variation has four. **Traffic speed** uses a different source, the `sensor-corridor-a` sensor.
3. Choose **Open comparison**. Task completion drops from 31 of 33 to 12 of 54. The change is −71.72 percentage points, calculated from the unrounded rates. **Changed inputs** shows why this pair cannot isolate one cause. Demand, task arrivals and roadside capacity all differ.
4. Open **Provenance** in the comparison to inspect the source records behind a metric. Return to **Summary** and choose **Download HTML report** for a readable copy or **Download comparison JSON** for processing. The report highlights P99 task latency. The app preview highlights P95.
5. Return to **Home** and select **Partial evidence**. Task records are present. Trip and infrastructure measurements are missing, so the app leaves those measurements unavailable.

Home previews are separate from the active comparison. Opening a comparison, replay or run commits the chosen pair. To find a specialist page, use **Find a tool** or **All tools** in the sidebar.

For a visual walkthrough, [replay a congestion incident](../examples/README.md#replay-a-congestion-incident) and inspect the 60-second event counts at 150 seconds.

## Create a new pair

Select **Create what-if comparison**. Choose a baseline and adjust a value on **Demand**. Review the other tabs before deciding which changes to keep. **Preview changed ledger** lists the submitted inputs that differ. Select **Generate comparison**, then **Open Compare (pre-filled)**. The receipt records both run IDs. **Reports** can also produce annotated or structured exports.

## Work from a terminal

These commands use uv. In an activated pip environment, omit `uv run --locked`.

```bash
uv run --locked traffictwin start --prepare-only
uv run --locked traffictwin synthetic verify .traffictwin-demo
uv run --locked traffictwin doctor --workspace .traffictwin-demo
uv run --locked traffictwin report compare .traffictwin-demo/bundles/baseline .traffictwin-demo/bundles/stressed_demand --output .traffictwin-demo/reports/first-comparison.html
```

Open `.traffictwin-demo/reports/first-comparison.html` locally. The workspace also contains a SQLite registry, YAML seeds, run bundles, four initial reports and three saved comparison files. The [Python example](../examples/first_comparison.py) needs no persistent workspace.

## Return to your work

Start TrafficTwin again from the same folder. Once you have created a scenario or comparison in the default location, **Home → Saved runs** lets you [reopen it](user_guide.md#reopen-saved-work) without typing its path. A successful demo reset removes saved work, so use a separate workspace for a clean start.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| `traffictwin` is missing | Run from the checkout with `uv run --locked traffictwin --help`, or run `python -m traffictwin start` with the interpreter you used to install the app. |
| No browser opens | Open the printed local address. For manual control use `traffictwin start --headless`. |
| The port is busy | Use `traffictwin start --port 8502` and open the new address. |
| The directory is occupied or incomplete | Keep it for inspection. Choose a fresh location with `traffictwin start my-example`. |
| A path contains spaces | Quote the path, for example `traffictwin start "my demo"`. |
| No city traffic appears | The example has no city observations. See [Manchester workspace setup](v07_usage.md) for source requirements. |
| A tool is missing an optional dependency | Run `traffictwin doctor`. The [SUMO sample](../examples/README.md#inspect-completed-sumo-output) works without a SUMO executable. |

For the full 62-run demonstration use `traffictwin demo launch .demo` with a fresh path. Reopening an existing starter preserves its eight runs. See [the full demonstration](standalone_demo.md) and [workspace checks](doctor.md).
