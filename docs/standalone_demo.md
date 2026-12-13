# Standalone Demo

TrafficTwin can now be demonstrated without Randy's VEC environment, SUMO, live Manchester data,
cloud services, or external APIs. The standalone demo uses deterministic synthetic run bundles that
conform to the same generic run-bundle contract used by imported historical data.

## Choose the size

| Workflow | Command | What it prepares |
| --- | --- | --- |
| [First comparison](demo_quickstart.md) | `uv run --locked traffictwin start` | Eight scenarios, three comparisons and four reports in `.traffictwin-demo/` |
| Full demonstration | `uv run --locked traffictwin demo initialise .demo` | 62 scenarios including multi-policy runs, ranking and study exports in `.demo/` |

Use separate directories. Launching a demo reuses its existing scenarios. To prepare the starter without running the app, add `--prepare-only`. The commands below use the full demonstration.

## What Is Synthetic

The standalone generator creates small CSV/YAML bundles for software demonstration. It approximates
relationships such as higher demand increasing queues, reduced capacity increasing delays, low
offload use affecting T1 tasks on low-tier vehicles, and congestion increasing trip duration.

It does not model real traffic physics, radio propagation, SUMO dynamics, Manchester sensor feeds,
or Randy's VEC environment.

## Initialise

```bash
uv run traffictwin demo initialise .demo
uv run traffictwin demo status .demo
```

This creates:

```text
.demo/
├── registry.sqlite
├── seeds/
├── bundles/
├── reports/
├── exports/
├── logs/
└── workspace.yaml
```

The command validates every generated bundle, imports accepted bundles into SQLite, computes metrics,
builds EvidencePacks, evaluates diagnostics, prepares comparison JSON, prepares provenance traces,
and writes deterministic report files.

Use a new path for another demo. The `--force` option replaces an existing marked demo, including any local edits.

## Launch

```bash
uv run traffictwin demo launch .demo --port 8501
```

Before restarting the usual local port, reuse a healthy existing process when possible:

```bash
lsof -nP -iTCP:8501 -sTCP:LISTEN
curl --fail --silent --show-error http://127.0.0.1:8501/_stcore/health
```

If the health endpoint prints `ok`, open <http://localhost:8501> rather than starting a duplicate
server. If the exact existing demo path is known but the process stopped, run `demo status` on that
path before relaunching it. Do not scan private or ignored locations to guess a workspace path.

For a non-blocking command preview:

```bash
uv run traffictwin demo launch .demo --port 8501 --dry-run
```

The launcher sets:

- `TRAFFICTWIN_WORKSPACE_PATH=.demo`
- `TRAFFICTWIN_REGISTRY_PATH=.demo/registry.sqlite`
- `TRAFFICTWIN_FIXTURE_PATH=.demo/bundles`

and starts the [packaged Streamlit app](../src/traffictwin/ui/workbench/app.py).

The demo launcher accepts only the standalone `workspace.yaml` layout. It must not be used to
launch an isolated v0.7 `workspace-v0.7.json` workspace. See the
[v0.7 local usage runbook](v07_usage.md) for the read-only validation and direct launch procedure.

## Scenarios

| Scenario | Expected software behavior |
|---|---|
| `baseline` | High completion, moderate utilisation, no strong R1/R2 hypothesis. |
| `stressed_demand` | Lower completion, longer queues, longer trips. |
| `under_offloading` | R1 under-offloading candidate. |
| `infrastructure_bottleneck` | R2 infrastructure-bottleneck candidate. |
| `mixed_fault` | R1 and R2 may both be plausible. |
| `partial_evidence` | Accepted with evidence limitations; R0 and insufficient rules. |
| `trivial_multi_algorithm` | Multiple low-pressure synthetic policy profiles for R3 evidence. |

## CLI Demonstration

```bash
uv run traffictwin bundle validate .demo/bundles/baseline
uv run traffictwin metrics compute .demo/bundles/baseline
uv run traffictwin diagnose bundle .demo/bundles/under_offloading
uv run traffictwin diagnose evidence .demo/exports/trivial_multi_algorithm_evidence.json
uv run traffictwin compare .demo/bundles/baseline .demo/bundles/stressed_demand
uv run traffictwin provenance metric .demo/bundles/baseline task.completion.rate
uv run traffictwin report full .demo/bundles/stressed_demand \
  --comparison-baseline .demo/bundles/baseline \
  --output .demo/reports/full-custom.html
```

## UI Demonstration

1. On **Home**, choose **Stressed demand** and read the chart and task counts.
2. Bundle Import & Validation: validate `baseline` and `stressed_demand`.
3. Run Overview: inspect task completion and latency.
4. In **Replay**, [step through the congestion incident](../examples/README.md#replay-a-congestion-incident).
5. Infrastructure & Congestion: inspect queue and utilisation.
6. What-if Compare: compare baseline and stressed demand.
7. Journey-Time Lens: inspect synthetic trip durations.
8. Evidence & Diagnostic Hypotheses: inspect R1, R2, and R3 scenarios.
9. Provenance Explorer: trace `task.completion.rate` or rule `R2`.

## Reset

```bash
uv run traffictwin demo reset .demo --yes
```

Reset replaces the contents of a marked TrafficTwin demo and keeps its original size. Copy your edits, generated runs, What-If pairs and reports elsewhere first. For a larger example set, create a new full workspace.

If generation raises an error during a reset, TrafficTwin tries to restore the previous folder. Incomplete output is kept separately in a hidden sibling directory named `.<name>-tt-recovery-<id>`. Read the terminal message before removing any files. After a power loss, check this directory for `previous` before trying another reset. Stop any running server before resetting the folder it uses.

## Limitations

- Synthetic outputs are software fixtures, not external validation.
- The generator does not impersonate real algorithms.
- Diagnostic hypotheses remain candidate explanations.
- Initialising a workspace never launches a simulator. A [controlled SUMO run](integration/sumo_controlled_execution.md) requires a separate explicit request.

Related documents:

- [Synthetic data model](synthetic_data_model.md)
- [Report export](report_export.md)
- [Demo checklist](demo_checklist.md)
- [Limitations and future work](limitations_and_future_work.md)
