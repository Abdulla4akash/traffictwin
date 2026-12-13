# TrafficTwin examples

Start with a question. Each exercise is self-contained. All examples use synthetic data.

| Question | Example | Requires |
| --- | --- | --- |
| What changes when demand rises? | [Download the offline explorer](TrafficTwin-demo.zip?raw=true) | A browser |
| Can I reproduce the numbers in Python? | [First comparison](first_comparison.py) | TrafficTwin |
| What happened during an incident? | [Replay a congestion incident](#replay-a-congestion-incident) | The local app |
| Can I build my own run? | [Create and replay a 13-vehicle scenario](#create-your-own-run) | The local app |
| Where did a number come from? | [Trace a metric](#trace-a-metric) | The starter workspace |
| Will TrafficTwin read SUMO output? | [Inspect completed SUMO output](#inspect-completed-sumo-output) | TrafficTwin, no SUMO runtime |
| How do I bring my own data? | [Try a data contract](#try-a-data-contract) | The local app |
| Can I compare more policies? | [Full library](standalone/README.md) | A separate workspace |

## Explore in a browser

Extract [TrafficTwin-demo.zip](TrafficTwin-demo.zip?raw=true) and open `index.html`. Select **Infrastructure bottleneck** and switch the trace to **Queue**. At 210 seconds, the sample at `rsu-1` shows 19 waiting tasks, against three in the baseline. The peak for the whole run is 25. Switch to **Partial evidence** to see how missing samples are handled.

[![TrafficTwin offline explorer showing stressed demand, metric changes and an interactive roadside load chart](../docs/images/offline-demo.png)](TrafficTwin-demo.zip?raw=true)

Select **Stressed demand → Replay → Jump to incident**. Choose **Next** to reach 150 s, then select a vehicle to follow. The table compares events in the same time window for each run. **Play** advances through the saved frames and stops at the last sample. Press **Escape** to pause. These synthetic coordinates are illustrative. Read speeds from the saved measurements.

The archive contains the explorer, five HTML reports and a checksum manifest. It is built from a fresh synthetic workspace using [build_example_archive.py](../scripts/build_example_archive.py).

## Run your first comparison in Python

From a checkout with [uv installed](../docs/demo_quickstart.md#with-uv), run the example directly.

```bash
uv run --locked --python 3.12 python examples/first_comparison.py
```

The script creates two temporary bundles, validates them and passes their metrics to TrafficTwin's comparison engine. It prints the following result and removes the temporary files.

```text
Synthetic example · baseline → stressed demand
run-baseline-7: 31 of 33 tasks completed
run-stressed_demand-7: 12 of 54 tasks completed
Change in completion: -71.72 percentage points
```

## Replay a congestion incident

[Start the app](../docs/demo_quickstart.md#install-and-launch). On **Home**, select **Stressed demand** and choose **Replay variation**. Enter `150` in **Timestamp jump (s)**. Look for the congestion incident and the 11 task arrivals and three completions in the preceding 60 seconds. These are counts of events in that window. The completions can belong to earlier arrivals.

![Traffic replay paused at 150 seconds with the synthetic incident, recorded vehicle positions and six window counts](../docs/images/replay.png)

Open **Replay filters** and choose `veh-002` to see one path. Choose **Clear** and press **Play** to continue with all vehicles. [The replay guide](../docs/user_guide.md#replay) explains how to inspect later trip events and interpret gaps.

## Create your own run

Open [Scenario Builder](../docs/user_guide.md#scenario-builder) in the sidebar. Leave **Baseline** selected. Change **Scenario ID** to `commuter-trial`. On **Traffic & incident**, set **Vehicle count** to `13` and press Enter. Check the output directory and click **Generate And Validate Bundle**. From the receipt, choose **Replay generated run**. The dataset selector should show 13 vehicles and no incident records.

Close and reopen the app, then choose **Home → Saved runs → Run · commuter-trial → Replay saved run**. Your original baseline still has 20 vehicles. To keep a second experiment, give it another ID. For a side-by-side comparison with a record of the settings you changed, use [What-If Studio](../docs/user_guide.md#what-if-studio).

## Trace a metric

Keep the bundles by running the CLI from the project root. Use the baseline’s completion rate to explore the calculation and the source rows.

```bash
uv run --locked traffictwin start --prepare-only
uv run --locked traffictwin provenance metric .traffictwin-demo/bundles/baseline task.completion.rate
uv run --locked traffictwin report compare .traffictwin-demo/bundles/baseline .traffictwin-demo/bundles/stressed_demand --output .traffictwin-demo/reports/compare.html
```

Open `.traffictwin-demo/reports/compare.html`. Under **Changed Seed Parameters**, find the change in demand multiplier from 1.0 to 1.65. Both runs use random seed 7. The [metric catalogue](../docs/metrics_catalogue.md) defines the measures and units.

## Inspect completed SUMO output

Choose **Import SUMO** in the app. It starts with the [public square example](../src/traffictwin/resources/examples/sumo/README.md). Open **Network** and select **Peak halting**. At 174.2 s, the XML shows 76 halting vehicles. Under **Trip records**, select **Never departed** to see why 142 source records yield 127 canonical trips. Check **Validation** before using **Import SUMO Results** to register the example locally. You can inspect the results without importing them.

From a source checkout you can run the same checks on the example files.

```bash
uv run --locked traffictwin integration sumo validate src/traffictwin/resources/examples/sumo
uv run --locked traffictwin integration sumo metrics src/traffictwin/resources/examples/sumo
```

For your own results, use the [source manifest and XML contract](../docs/integration/sumo_output_adapter.md). The separate [controlled synthetic run](../docs/integration/sumo_controlled_execution.md) needs a supported SUMO 1.27.x executable and explicit confirmation.

## Try a data contract

Use **Find a tool** to open **Data Contract Workbench**. Inspect the supplied [tasks CSV](../src/traffictwin/resources/examples/csv/external_tasks.csv) and review the column names, units and required fields. A suggested mapping must be confirmed before use. **Import runs** accepts a complete bundle directory or ZIP with its manifest. See the [bundle contract](../docs/data_contract.md).

For more advanced work, explore the [scenario mutation request](scenario_mutation_request.yaml), [sweep request](parameter_sweep_request.yaml) and [measurement imperfections](synthetic_measurement_imperfections.yaml). The earlier [small test fixtures](demo/README.md) use different run IDs and values.
