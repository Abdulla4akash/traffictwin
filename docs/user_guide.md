# TrafficTwin user guide

[Install and start](demo_quickstart.md) · [Compare runs](#comparison) · [Replay](#replay) · [Create a variation](#what-if-studio) · [Import SUMO results](#sumo-output-import) · [Export reports](#reports)

## Launching the UI

From a source checkout with [uv](https://docs.astral.sh/uv/getting-started/installation/), run the command below. After a pip installation, use `traffictwin start` from a writable folder.

```bash
uv run --locked --python 3.12 traffictwin start
```

The first launch prepares eight synthetic scenarios in `.traffictwin-demo/` and opens a local Streamlit server. Repeating the command from the same directory reuses that workspace. Stop the server with **Ctrl+C**. For the larger policy examples, see the [full demo](standalone_demo.md).

The starter uses local files and needs no credentials. Follow the [operator guide](v07_usage.md) to open an existing Manchester workspace separately. Access to a tool does not imply that its source data or permissions are available.

## Home and navigation

**Scenario workbench** opens with a baseline and a stressed-demand run. Use **Example variation** to try another pair. The load, queue and speed charts show sampled values over time. The summary table uses the full runs. Missing evidence stays unavailable.

- **Open comparison** sets the active pair and shows the changes, inputs and provenance.
- **Replay variation** opens the variation at the replay controls. **Inspect variation** opens its run overview.
- **Create what-if comparison** takes you to [What-If Studio](#what-if-studio) to make a new pair.

Changing a preview alone leaves your working pair intact. The sidebar keeps common tools in view. Type part of a name in **Find a tool**, or open **All tools** and filter by category. On a narrow screen, open the sidebar first.

The [first comparison walkthrough](demo_quickstart.md#read-the-first-result) explains the completion counts and the limits of this example. For an install-free tour, [download the offline explorer](../examples/TrafficTwin-demo.zip?raw=true), extract it and open `index.html`.

## Reopen saved work

After you create a [scenario](#scenario-builder) or a [What-If pair](#what-if-studio) in its default folder, return to **Home → Saved runs**. This control appears above the built-in examples and lists the most recently saved items first. Restarting TrafficTwin from the same folder brings them back.

1. Choose a run or comparison. TrafficTwin checks its files and shows the vehicle and incident counts. Choosing an item here leaves the active comparison unchanged.
2. Use **Replay saved run** or **Inspect saved run**. For a pair, these actions open the variation. **Replay dataset** also offers its matching baseline. Select **Compare saved pair** to work with both runs.
3. If verification fails, keep the files and use **Import runs** to review the findings. You can still work with other items.

The picker looks in `generated/<scenario>` and `bundles/whatif-<name>-<id>` in the current demo workspace. It skips linked directories. For custom locations, use **Import runs** or **Comparison → Choose run bundles**. Opening an item does not register it again.

## Guided Demo

Open **Guided Demo** and choose **Start Synthetic Demo** for a first visit. Pause to inspect the changed settings or use **Next** to advance. On the final step, choose **Open this comparison** or **Replay stressed demand** to continue with the same pair. The live bus and historical tours need an appropriate source and show what is missing when it is unavailable. Bus locations describe the vehicles in that feed, not general traffic.

The manual guided workflow offers two evidence tracks.

- **Standalone synthetic** follows experiment planning, bundle validation, metrics, a new
  **Build a what-if experiment** (What-If Studio), comparison, historical replay, diagnostics,
  provenance, and report export — 9 stages. The What-If Studio stage is the preferred V2-S1
  path (choose a deterministic synthetic baseline, make a meaningful intervention from the closed
  set, preview/inspect the changed-parameter ledger, generate the pair). On success the studio
  sets `selected_baseline_run` / `selected_variation_run` for the existing **Compare** stage;
  skipping it and using the committed demo fixtures via **Bundle Import** keeps **Compare**
  reachable, so the older synthetic guided workflow remains functional. What-If Studio
  generates a deterministic synthetic pair locally; **Platform → What-If Composer** (Platform
  group) predicts from a bounded surrogate fit and drafts unsigned campaigns and cannot
  approve or execute research — the two surfaces are not interchangeable.
- **Randy/TOS imported simulation** follows package inspection, evaluation results, historical
  mobility/RSU replay, and training/reproducibility audit.

Select **Start guided workflow** once. TrafficTwin opens the real page for the first task and keeps
a compact guide above each subsequent page. A successful experiment-plan registration or report
regeneration completes its action stage and opens the next page automatically. Review-only stages
use one **Reviewed — continue** control after the researcher has inspected the requested evidence.
**Skip** is recorded separately and is never reported as completion; **Previous**, **Exit**, and
**Resume current task** preserve an honest, recoverable workflow.

Each stage shows its evidence input, deterministic operation, output, task instruction, and
interpretation boundary. The guide does not calculate metrics, evaluate rules, choose scientific
settings, launch a simulator, or manufacture evidence. It advances from accepted application
actions or explicit researcher review, never from a timer.

The standalone context reports workspace scenario, run, and comparison counts. When a local TOS
package is configured, the imported track reports its validated artifact inventory and package
fingerprint. An absent package remains an explicit unavailable state.

## Experiment Planner

Experiment Planner records a reproducible research design from seeds already stored in the active
registry. It does not run an algorithm, generate results, or launch a simulator.

Steps:

1. Select one registered baseline seed.
2. Select zero or more registered variation seeds.
3. Choose registered policy/algorithm labels or add explicit planning labels.
4. Enter the common non-negative random seeds that every condition should use.
5. Enter the research question and optional working hypothesis.
6. Select **Validate Plan** and review condition, policy, replicate, and planned-run-slot counts.
7. Inspect the bounded design matrix and deterministic seed-parameter differences.
8. Review the exhaustive **Execution Protocol** run slots and any checkpoint warnings.
9. Download the plan YAML, versioned protocol YAML, or CSV run sheet.
10. Select **Register Planned Experiment** when the design is ready.

Registration writes one `Experiment` with status `planned`. It deliberately creates no `Run`
records. A policy label is planning metadata and does not imply that TrafficTwin can execute that
policy. Use Experiment Manager to inspect the saved plan.

For an existing registered plan, use **Registered Protocol Export** to recreate the same protocol
or run sheet. **Match a completed bundle** first validates the selected directory/ZIP and then
reports `exact`, `compatible`, `mismatch`, or `unmatched`. This check is read-only: it neither
imports the bundle nor changes the experiment. Suggested run and bundle IDs are coordination
metadata, not proof that an external run used the intended configuration.

## Parameter Sweep

Parameter Sweep expands one strict synthetic preset over one to four closed scalar axes. Choose
`Local synthetic bundles + metrics` to create labelled fixtures and an ordinary core-metric
response surface, `Seed snapshots only` to stop after derived seeds, or `External requests` to
write coordination artifacts that remain visibly not executed.

Enter comma-separated scalar values for each enabled axis, select response metrics only in local
mode, choose an exact output directory, and select **Build Parameter Sweep**. Review every point's
assignments, seed, bundle fingerprint or execution state, then download the typed JSON and CSV.
The hard limit is 256 complete points. Broad/protected or symbolic-link destinations are refused,
and replacement requires explicit confirmation. No mode launches Randy, VEC/TOS, SUMO, or training. See the
[parameter sweep guide](parameter_sweeps.md) for the CLI and full contract.

## Scenario Mutations

Scenario Mutations creates a separate synthetic/evaluation bundle with exactly one controlled
change. Select a valid labelled source bundle, choose row dropout, bounded timestamp jitter, or an
exact RSU ID to remove, review the complete plan, choose an output directory, and select
**Build Mutated Scenario**. The page shows validation, parent/derived fingerprints, every changed
row and file, and a downloadable mutation manifest.

The source is never edited. Row and timestamp choices are reproducible from the declared seed.
RSU removal does not reroute tasks or rewrite their target IDs. Imported/raw evidence, compressed
or Parquet mutation targets, source/destination symlinks, protected destinations, and changes above
the exact-ledger bound are refused visibly. This page launches no simulator. See the
[scenario mutation guide](scenario_mutations.md) for request examples and limits.

## Scenario Builder

Open **Scenario Builder** in the sidebar. Start with **Baseline** to produce a single deterministic run. For a pair of runs and a ledger of the differences, use [What-If Studio](#what-if-studio).

1. On **Scenario**, give your copy a new ID, such as `commuter-trial`. The default is `my-baseline`.
2. Open **Traffic & incident**, set **Vehicle count** to `13` and press Enter. The preview updates when you finish editing a field. **Tasks & RSUs** controls the workload and roadside capacity.
3. Check the bundle ID, run ID and expected files. Open **Configuration YAML** to save the recipe without running the generator.
4. Review **Output bundle directory**. In the starter workspace, this example writes to `.traffictwin-demo/generated/commuter-trial`. A new ID gives you a separate directory.
5. Select **Generate And Validate Bundle**. Check the import status on the receipt. Select **Replay generated run** to see the 13 vehicles, or **Inspect generated run** for the run metrics.

To keep both versions of an example, use a new directory. Overwrite is opt-in and checks the existing files before replacing a generated bundle. It protects the original demo examples and published What-If pairs.

For an observation-robustness example, open **Measurement noise**, enable **Synthetic measurement imperfections**, set a separate measurement seed and enter a bounded error or observation-row dropout fraction. The preview identifies the altered run. Its manifest records the affected fields and dropped observations. These settings leave task, trip, incident, timestamp, outcome and routing rows unchanged. See [Synthetic measurement noise and dropout](measurement_imperfections.md).

The builder uses TrafficTwin’s synthetic generator. It runs locally without a simulator or live data source.

## What-If Studio

Build two deterministic local runs and compare their outputs. The studio uses TrafficTwin’s synthetic generator. SUMO, provider feeds and research campaigns have separate workflows.

1. Choose a synthetic baseline. In **Demand**, adjust vehicle count, task arrivals or congestion.
2. Review **Incident**, **Infrastructure**, **Task mix** and **Run details**. An incident can alter the number of open lanes. A roadside unit’s processing capacity and the number of tasks that can wait in its queue are different settings.
3. Select **Preview changed ledger** to see each changed input, its original value and its proposed value. The preview updates on submission. To study a single input, check for other differences before continuing.
4. Select **Generate comparison**. The studio validates both bundles, checks that their experiment and baseline identifiers agree, then publishes and registers the pair together.
5. Keep the receipt with the pair ID, run IDs, validation status and fingerprints. Choose **Open Compare (pre-filled)**, select **Replay variation** or inspect either run in **Run Overview**.

Home lists pairs created in the default folder under [Saved runs](#reopen-saved-work). An identical request reuses the verified pair. An incomplete pair or a conflicting destination produces an error. Choose a new name or inspect the existing files before retrying. The studio stages both outputs before publication and protects unrelated files.

**What-If Composer** is a separate tool. It uses a bounded surrogate fit to produce predictions and unsigned campaign drafts. Generating a draft grants no research approval.

## Bundle Import & Validation

Open **Import runs** to validate a run bundle before you add it to the registry. Try one of the example buttons first. A CSV on its own needs a manifest and field mappings. See the [Data Contract Workbench](#data-contract-workbench).

The ordinary bundle path accepts manifest-declared plain CSV, gzip-compressed CSV, and flat scalar
Parquet files. The Declared Files table shows `format` and `compression`; filename suffixes are not
auto-detected. A bundle may mix representations, and all use the same mappings, units, checksums,
canonical records, metrics, and provenance flow. See the
[declared tabular input guide](integration/tabular_formats.md) for manifest examples and limits.

Steps:

1. Enter a bundle directory or ZIP path.
2. Click validate.
3. Review manifest summary and declared files.
4. Review validation counts and findings.
5. Review evidence availability.
6. Import only accepted or warning-level bundles.

Findings include stable code, severity, file, row, field, message, affected capabilities, and whether processing may continue.

Warning: a rejected bundle must not be used in Run Overview, comparison, evidence, or diagnostics as if it were valid.

For several completed bundles, expand **Batch validate or import**, enter one explicit path or glob
per line, and choose **Validate Batch** or **Import Accepted Batch**. The summary shows input issues
and one outcome per candidate, and can be downloaded as JSON. One invalid or conflicting candidate
does not stop a valid neighbour. Batch import registers metadata only; it does not automatically
compute/store each bundle's metrics or EvidencePack. See the
[batch import guide](integration/batch_bundle_import.md) for limits, status, and privacy guidance.

For one large generic bundle, enable **Use chunked canonicalisation for a large bundle**, choose a
row bound, then use **Stream Validate** or **Stream Validate & Import**. The summary reports source
rows, canonical counts, chunks, and observed byte/row bounds. Import stores metadata only; full
metrics require an explicit downstream path that can retain or accumulate the accepted records.
See the [streaming canonicalisation guide](integration/streaming_canonicalisation.md).

For repeated ordinary analysis of one unchanged accepted generic bundle, the CLI can keep derived
canonical tables in an explicit cache directory outside the bundle. Run `traffictwin bundle
cache-validate BUNDLE --cache-root CACHE` once to publish, then again for a verified hit. Every hit
still re-hashes raw evidence; stale/incompatible/corrupt entries are reported and never used or
overwritten. This is currently a CLI/library operational path, not a Bundle Import page control.
See [canonical-table caching](canonical_table_caching.md).

## Archive A Run For Citation And Reuse

Create and verify a private reference-only research object:

```bash
mkdir -p build
traffictwin archive create path/to/completed-bundle build/run-ro-crate.zip \
  --publication-date 2026-07-21 \
  --raw-evidence reference
traffictwin archive verify build/run-ro-crate.zip
```

Use `embed` only for synthetic or explicitly permitted imported evidence. Use `exclude` when raw
names/hashes must not be disclosed. A public imported embed/reference requires confirmed
permission, its written basis, and a raw-evidence licence. See
[RO-Crate research objects and citation](research_objects.md).

## Manifest Inference Wizard

Use this page when CSV headers do not already match TrafficTwin's generic manifest fields.

1. Enter the directory containing the unchanged CSV files.
2. Inspect the source/draft fingerprints, bounded inference limits, and findings.
3. Include or exclude each CSV and review the selected file kind.
4. Review/edit canonical columns. Required mappings are labelled.
5. Select any unit that is not evidenced by a supported header suffix.
6. Enter a non-sensitive name/role label and acknowledge the review.
7. Confirm and download `canonicalisation.yaml` plus the manifest file fragment.
8. Optionally supply a complete metadata template and download `manifest.yaml`.
9. Place that manifest beside the unchanged CSV files and required `seed.yaml`, then use **Bundle
   Import & Validation**.

A displayed score orders exact-header, alias, and value-pattern evidence; it is not confidence or a
probability. Tied file kinds begin with no selection. The wizard does not import data, run metrics,
infer physical units from numeric magnitude, or invent run/environment metadata. See the
[complete manifest inference contract](integration/manifest_inference_wizard.md).

## Data Contract Workbench

Data Contract Workbench preserves what a tabular source is expected to provide and explains how a
later sample differs. Load a bounded local sample (plain CSV, gzip CSV, or flat scalar Parquet with
explicit row and byte limits) to observe its schema: field names, logical types, nullability,
timestamp parse states, structural categorical evidence, and precision/scale. Author each field's
identity, required/optional standing, logical type, unit, timestamp semantics (time basis,
timezone, format hint), source identifier, and privacy/publication classification, then freeze a
versioned contract. Frozen versions are immutable, fingerprinted, and linked to their parent
version with an amendment reason; fingerprints are verified on load.

Comparing a later sample against a frozen contract produces deterministic drift findings in three
severities: **Blocked** (required field removed, incompatible logical type, time-basis/timezone
change, unit change, source-identity change, privacy weakening, personal-data change, retention
increase), **Review-required** (optional field added, required becomes nullable, categorical domain
change, precision narrowing, timestamp formatting change, retention decrease), and **Compatible**
(column reordering, equivalent representation, optional field absent). Contract, observation, and
drift reports export as deterministic JSON/YAML/CSV; a handoff payload points toward Manifest
Inference and Bundle Import without executing any import.

Field-name privacy follows one product-wide policy shared with the Contract Drafting Assistant:
schema field names are identity and appear verbatim on every export surface, and sensitive-looking
names are flagged in an explicit `privacy_review` column (`PRIVACY_REVIEW_REQUIRED`) rather than
being collapsed to a placeholder. Raw values still never enter portable exports, and CSV formula
protection is unchanged. Compatibility: stored contracts and fingerprints are untouched by this
policy (redaction was presentation-only); CSVs exported by earlier versions may contain the
retired `[REDACTED_SECRET_FIELD]` placeholder and lack the `privacy_review` column — re-export to
obtain per-field identity.

Boundaries: the workbench reads local bounded samples only — it never calls TfGM, NTIS, National
Highways, BODS, or any other provider, and stores no credentials. Portable observation output never
contains raw categorical row values, only a distinct count and an aggregate hash. Mixed-timezone
timestamp evidence fails closed. Schema compatibility is a structural statement; it is not
evidence-quality acceptance or scientific approval.

## Discover And Inspect External Sources

Before using a SUMO or TOS-specific workflow, the OPS-05 CLI can identify the reviewed adapter and
show its exact evidence boundary:

```bash
traffictwin integration external discover path/to/source
traffictwin integration external inspect path/to/source --deep --format json
```

Proceed only from `one_match`. A no-match remains unknown, an ambiguous mixed-marker package needs
an explicit human-owned adapter choice, and symbolic-link markers are blocked. In the inspection,
read validation and `accepted_for_declared_import` together with the exact conversion outputs,
unknown provenance, and blockers. A matched/accepted TOS aggregate summary is still not a canonical
task bundle; a matched/accepted SUMO package still does not provide FCD or canonical traffic flow.
See the [general external-source contract](integration/external_source_contract.md).

## SUMO Output Import

Open **Import SUMO**. The [packaged example](../src/traffictwin/resources/examples/sumo/README.md) contains completed output files from a synthetic SUMO run. You can inspect them without installing SUMO.

1. Under **Network**, pick any of the 1,800 summary steps. Choose **Peak halting** to inspect the earliest maximum at 174.2 s. The running count measures network occupancy. It cannot stand in for traffic passing a counter during an interval.
2. Open **Trip records**. Of 142 source records, 127 vehicles departed and 41 completed their trips. Filter by **Never departed** to inspect the other 15 source records, or search for a vehicle. The trip metrics still cover the whole run.
3. Check **Validation** and **Source and files** before selecting **Import SUMO Results**. Repeating the same import reuses its registry entry. The **Imported controlled SUMO execution records** panel lists runs created by the optional local execution workflow.

For your own SUMO 1.27.x output, point the page at a directory with `sumo-source.yaml`, `tripinfo.xml` and `summary.xml`. Review the [output contract and licence fields](integration/sumo_output_adapter.md). Floating car data (FCD) is outside this mapping.

**Run the controlled SUMO example** is optional. It requires a supported local SUMO 1.27.x executable, a new output directory and explicit confirmation. Only the `synthetic_square_smoke` preset is available. The [controlled run guide](integration/sumo_controlled_execution.md) explains the input checks, execution and receipt. Importing completed files never starts the simulator.

## TOS Data Import

The `TOS Data Import` page is an optional, read-only workflow for the separately checked-out result
package supplied by Randy. Install the optional dependency first:

```bash
python -m pip install -e ".[dev,tos]"
```

Then:

1. Open `TOS Data Import` and enter the local package directory.
2. Select **Inspect Package** for a structural inventory or **Deep Validate NPZ Contracts** for
   archive key/shape checks and JSON-summary reconciliation.
3. Review the package commit, fingerprint, engine version, findings, and capability boundary.
4. Expand **vec_env source contract** to see confirmed units, field meanings, the semantics commit,
   and why direct launch remains disabled.
5. Optionally import evaluation summaries into a separate SQLite registry. Repeated import is
   idempotent.
6. Filter the evaluation table, select a run, and inspect source-provided completion, latency, and
   action-share metrics.
7. For matched showcase runs, inspect a historical replay frame, load bounded RSU pressure
   history, or inspect a bounded per-arrival task/action sample.
8. Download the partial EvidencePack, DiagnosticReport, or aggregate provenance trace.

The import page is the validation gate. After inspection, use the focused pages:

### TOS Results

1. Choose an evaluation fleet and one source-analysis measure.
2. Read the campaign-by-cell heatmap; each cell is a fleet-seed mean and hover text reports `n`.
3. Choose a variation campaign for an exact common-fleet-seed comparison against baseline.
4. Read deltas as `variation - baseline`; the UI does not label them causal improvements.
5. Inspect the in-domain/held-out/unknown matrix. Unknown means the package does not establish the
   relationship.

### TOS Mobility & RSU Replay

1. Select an instrumented run.
2. Use play, pause, restart, step, speed, and jump controls on the logical source timeline.
3. Load a spatial frame deliberately when a source coordinate snapshot is needed.
4. Expand the processed mobility profile for active-slot speed over simulation time.
5. Expand the RSU explorer for in-flight concurrency pressure and remaining compute backlog.
6. For one of six per-task showcases, build the exact task-class/decision outcome summary or load
   a bounded source sample.

Warning: processed FCD is simulation mobility state, not a live map or trip output. Vehicle slots
are recycled, and RSU pressure is not CPU utilisation.

### TOS Training & Audit

1. Filter and select a source training history.
2. Inspect training-distribution completion and decision-share curves. Warm-up `nan` values appear
   as unavailable.
3. Keep the greedy evaluation separate from Manchester evaluation results.
4. Review reproducibility checks and blocked artifacts.
5. Deliberately prepare and download the Markdown report, standalone HTML report, or static atlas.

Warning: confirm source-data permission before publicly hosting or sharing Randy-provided aggregate
results. TrafficTwin does not deploy the atlas automatically.

Important limitations:

- `completion` is presented as source-defined deadline success per arrival, not eventual physical
  completion.
- source mean latency includes deadline-missing arrivals and may include backlog delay.
- `rsu_load` is confirmed as in-flight task count, `rsu_busy_ms` as remaining compute backlog, and
  `rsu_max_concurrent` as the concurrency bound. Their ratio is displayed as source-specific
  concurrency pressure, not TrafficTwin queue length or CPU utilisation.
- vehicle entries are time-indexed array slots, not persistent canonical vehicle IDs.
- positions are SUMO network metres, speed is metres per second, and time is simulation seconds.
- no trip, raw SUMO XML/config, per-vehicle tier, action-target, or link-quality evidence is
  invented.
- this is imported historical simulation output, not live data.

The page does not convert the package to a standard TrafficTwin run bundle. See
[integration/tos_data_adapter.md](integration/tos_data_adapter.md) for the exact supported boundary.
The analysis and export workflow is documented in
[integration/tos_results_workbench.md](integration/tos_results_workbench.md).

## VEC Reproduction Workbench

The Workflow section's **VEC Reproduction Workbench** drives the capability-gated Randy/VEC
services. Section 1 inspects both pinned external repositories. Section 2 is the one-click
controlled execution: pick one closed preset (`smoke_two_step` or `full_reproduction`), keep the
audited input root, enter a new output directory and the active registry path (pre-filled from
the configured registry), confirm the long run when required, and press **Validate, Run and
Import**. TrafficTwin then preflights, executes the exact audited evaluator in the foreground,
revalidates every published byte, verifies both external repositories and the raw trace are
unchanged, and imports one immutable structural record idempotently. Failed or mutated runs
import nothing. Sections 3-5 keep the typed request/receipt, inspection, comparison, and export
workflows. Expand **Imported VEC execution records** in section 2 to inspect persisted imports;
Experiment Manager also lists their `vec:exec:...` run rows. Run Overview remains limited to
canonical bundles and therefore does not invent metric cards for these structural records.
Scientific admission remains explicitly unavailable for local executions. See the
[one-click guide](integration/vec_one_click_execution.md) for click-by-click detail, CLI
equivalents, idempotency, and limitations.

## Reading Validation Findings

Severity meanings:

- `info`: context only.
- `warning`: import may proceed, but downstream evidence may be limited.
- `error`: invalid data or metadata; import may proceed only when the finding says it may continue.
- `fatal`: validation cannot safely continue.

Unavailable evidence is not the same as zero. It means the required source table or field is absent, invalid, or not declared.

## Experiment Manager

Experiment Manager is a read-only organisational page for browsing local project state. Its
**Create Experiment Plan** action navigates to Experiment Planner; the manager itself does not edit
records.

It shows:

- experiments;
- runs;
- seeds;
- synthetic policy labels;
- bundle fingerprints;
- stored metric and evidence counts;
- available comparisons;
- reports.

Use the search and filter controls to narrow tables. The page does not modify experiments or rerun
analysis.

## Replay

Use **Home → Replay variation** or choose **Replay** in the sidebar. Confirm the **Replay dataset** and the `SYNTHETIC` or `IMPORTED` badge. This page replays saved records. It never requests a live feed.

1. Try **Stressed Demand** with **Vehicle samples** selected. Press **Play**, then **Pause**. At 1×, this five-minute recording takes 20 seconds. The speed label shows how many recorded seconds pass each second.
2. Enter `150` in **Timestamp jump (s)**. The synthetic congestion incident is active. **Step Back** and **Step Forward** visit the adjacent recorded samples at 120 and 180 seconds. Moving the slider or stepping pauses playback. **Restart** plays from the beginning.
3. Expand **Replay filters** and select a vehicle to follow its recorded path. Search the vehicle list, use **Previous** and **Next**, or choose from the first 20 shortcuts. Filter tasks by class, infrastructure by roadside unit (RSU), or incidents by type. The window counts cover the preceding 60 seconds, including both endpoints. A dash means the stream has no records.
4. Choose **All events** to include later trip arrivals and task events. At 800 seconds the last position sample is still at 300 seconds. Hover on a dot for that vehicle’s own sample time. The chart never predicts a new position. Its x and y axes use independent scales.
5. Inspect the full-run tabs below the player. Traffic sensors and RSUs have separate traces. Counts, speed, utilisation and queue length have their own units.

Changing datasets resets the clock and filters. A single timestamp opens as a still frame. Runs without position data can still show traffic, infrastructure or task records. See the [illustrated example](../examples/README.md#replay-a-congestion-incident).

## Run Overview

Run Overview displays metric cards and charts for accepted bundles:

- tasks generated and completed;
- completion and incomplete rates;
- observed completed-task deadline-miss rate;
- latency P50/P95/P99;
- mean energy per observed task, mean energy per completed task, and mean completed-task
  energy-delay product when the bundle declares a compatible task-energy contract;
- offload rate;
- decision shares;
- class breakdown;
- provenance and validation status.

Unavailable metrics are shown as unavailable with reason codes. They are never shown as zero.
The **Energy Evidence** cards also show eligible-row coverage and the semantic-contract
fingerprint. Missing energy values are excluded, negative values reject the bundle, and runs with
different fingerprints are not compared. SUMO and TOS imports currently keep this canonical
family unavailable; the TOS per-arrival aggregate is intentionally separate.

## Temporal Metrics

Temporal Metrics computes all 60 current window-applicable task, infrastructure, traffic, trip,
energy, fairness, and contracted spatial/per-RSU metrics over a selected validated bundle. Choose
a positive window width, alignment origin,
optional explicit range, and whether clipped edge windows are included or excluded, then select
**Compute Windowed Metrics**.

Windows use `[start,end)`: a record on the end boundary moves to the next interval. Tasks are
assigned by arrival cohort, trips by departure cohort, and observation tables by timestamp. Empty
windows remain visible with unavailable values; coverage is requested-range overlap and does not
assert complete sampling. Download the JSON artifact to preserve the exact contract. For CLI,
Python, provenance, and interpretation examples, see
[Time-windowed metrics](time_windowed_metrics.md).

To evaluate R6 on the computed series, select an eligible scalar metric with a declared
better/worse direction. Optionally enter a known event time/label, inspect the provisional
baseline, deterioration, sustained, tolerance, and horizon settings, then choose **Evaluate R6**.
The result shows the exact baseline/episode/recovery ordinals, temporal fingerprints, findings,
and unavailable reasons. Gaps break runs; the page does not infer an event or causal relationship.
See [Temporal diagnosis](temporal_diagnosis.md).

## Event-Aligned Analysis

Event-Aligned Analysis aligns 2–8 compatible runs around a declared event anchor and compares before, during and after windows. Select bundles, a window-applicable metric, an anchor kind (bundle-declared event, authored incident, or manual authored timestamp) with a timezone-aware UTC timestamp per run, and pre/event/post durations plus bin width. Preview shows exact half-open windows `[anchor - pre, anchor)`, `[anchor, anchor + event)`, `[anchor + event, anchor + event + post)`. Choose **Build aligned analysis** to compute relative-time metric points reusing the existing fixed-window metric engine — no interpolation, missing bins remain unavailable not zero-filled, empty/partial/complete coverage is explicit, and half-open `[start,end)` is reused. Inspect the relative-time chart (same rows as the table), before/during/after summaries, coverage gap table, excluded-run reasons, per-run authored anchor provenance, and pairwise descriptive differences during the declared event window (not causal effects). Download deterministic JSON and CSV exports; the fingerprint binds every meaningful field with stable ordering and excludes wall clock, local paths and secrets.

## Energy Evidence

Energy Evidence shows the three `MET-03` task-energy outputs together with their exact semantic-
contract fingerprint, eligible/population counts, and coverage. The page evaluates R8 through the
library service using an explicit provisional energy boundary and completed-task support minimum.

Missing, partial, non-finite, mixed-unit, contract-incompatible, or denominator-inconsistent energy
remains unavailable and is never treated as zero. Treat R8 as a single-run candidate only: it is
not a statistical anomaly test, hardware benchmark, causal diagnosis, efficiency standard, or
energy-saving recommendation. See [R8 energy diagnosis](energy_diagnosis.md).

## Verified Nearest Flip

Use the CLI when an R5, R7, or R8 result is `not_triggered` and you need the exact supported
single-threshold boundary:

```bash
traffictwin diagnose nearest-flip path/to/bundle R8 --format json
```

The artifact keeps pair/group/task support unchanged and re-runs the ordinary rule engine at the
candidate boundary. `unsupported` means the rule has no v1 single-axis contract;
`not_applicable` means the source status, enabled state, evidence, or discrete support is
ineligible. See [nearest-flip analysis](nearest_flip_analysis.md).

### Explore complete threshold sensitivity in the UI

Open **Threshold Sensitivity** under **Analysis** after selecting a validated bundle. Choose R5,
R7, or R8, declare inclusive bounds and 2–51 UI grid points, then select **Run Threshold Sweep**.
The page shows every evaluated status, trigger stability, sampled transition intervals, and the
exact DIA-05 boundary when admissible.

All defaults are labelled provisional. Changing a control does not update a rule default. Use the
configuration expander to explicitly apply a complete `RuleSetConfig` JSON for the current session
or download the current/selected-point complete config. The registry, repository, source bundle,
and raw evidence are never changed by exploration. See
[threshold-sensitivity explorer](threshold_sensitivity_explorer.md).

## Infrastructure & Congestion

This page uses `infra_state` evidence where available:

- queue length over time;
- utilisation over time;
- per-RSU summaries;
- saturation episode count;
- saturation duration;
- Jain load-balance availability and maximum per-RSU load gap.

The saturation threshold is a configurable demo threshold, default `0.90`. It is not a validated research threshold.

## Fairness Evidence

Fairness Evidence shows the six operational group-balance outputs when the selected bundle has
sufficient canonical evidence: completion rate by stable vehicle tier, its maximum gap and Jain
index, and capacity-normalised load by exact RSU, its maximum gap and Jain index. Choose a
validated bundle on the page; the cards and group tables use the ordinary deterministic metric
collection and expose support, coverage, and policy identity.

The fixed v1.0 admission policy requires at least two groups, two eligible observations in every
observed group, and complete coverage. Missing/unstable vehicle tiers or incomplete RSU capacity
and active-task evidence therefore show **Unavailable** with a reason rather than zero. Vehicle
tier means an operational resource category only. A small gap or high Jain index does not prove
good performance, protected-attribute fairness, or causality. Current SUMO and TOS imports do not
satisfy this family and remain visibly unavailable.

The same page includes **R7 Operational Outcome Disparity**. Select exactly one vehicle-tier or
exact target-RSU completion dimension, a provisional gap threshold, and minimum group support.
The library returns a normal rule result with findings, missing evidence, alternatives,
limitations, and definition/configuration metadata. The UI does not calculate the result. Treat
R7 as an operational candidate only; it is not protected-attribute fairness, geography,
significance, or causality. See [R7 diagnosis](fairness_diagnosis.md).

## Spatial & RSU Evidence

Spatial & RSU Evidence combines exact V2I execution-target outcomes with contracted vehicle-grid
summaries. The per-RSU table shows targeted V2I task counts, completion rates, completed-observed
deadline-miss rates, and compatible capacity-normalised load when present. The grid table shows
vehicle observations, distinct vehicle IDs, and mean speed per fixed source-frame cell.

These outputs appear only when the bundle explicitly declares the relevant contract. Per-RSU task
outcomes require a non-empty exact target for every V2I task and an in-scope matching canonical
RSU. Grid outputs require a named metre-based source frame, fixed cell geometry, and finite x/y for
every vehicle observation. Missing target/coordinate evidence makes the family unavailable;
missing latency or speed support remains partial/null. Do not interpret cells as a geographic map,
assign tasks to the nearest RSU, or treat target grouping as causal attribution. Current SUMO/TOS
contracts remain unavailable.

## Comparison

Open a pair from Home or What-If Studio, or select the baseline and variation yourself. Check compatibility before interpreting the differences.

| Tab | What to look for |
| --- | --- |
| **Summary** | Read the headline changes, units and availability. Download a self-contained HTML report or the comparison JSON. |
| **All metrics** | Compare baseline, variation, absolute and relative changes. A percentage-point change in a rate differs from a relative percentage change. |
| **Changed inputs** | Inspect the original and changed settings. Without seed snapshots the input differences can be unavailable. |
| **Provenance** | Trace a difference to its accepted records and review the source graph. |

Direct additive formulas can show signed contributions. A percentile shows eligible records without inventing individual weights. The graph reports omitted nodes and can be exported in DOT or GraphML. See [difference provenance](difference_provenance.md) for the interpretation of the JSON and CSV exports.

An increase or decrease describes the two runs. Several settings can change together. The comparison alone cannot attribute the difference to one cause.

## Journey-Time Lens

Journey-Time Lens uses imported trip records, not live journey-time prediction.

It shows:

- total trip records;
- completed and incomplete trip counts;
- duration mean/P50/P95/min/max;
- distribution and comparison where available.

Use labels such as synthetic trip duration or imported trip duration. Do not interpret fixture outputs as real Manchester journey-time predictions.

## Consequence Lenses

Consequence Lenses projects existing deterministic comparison evidence into two curated views. It does not create new scientific metrics, rerun a simulator, or claim causality.

**Journey:** select or generate baseline and variation → open Consequence Lenses → verify pair compatibility and identity → inspect Traffic consequences → inspect VEC consequences → inspect unavailable evidence and denominators → continue to full Compare → inspect Provenance → open Reports. The page works now with committed example baseline/variation, demo-workspace bundles, or any compatible pair selected through the current product. After the What-If Studio is available, its generated pair will populate the same stable session keys (`selected_baseline_run`, `selected_variation_run`) and open automatically.

**Traffic consequences:** trip cohort and incomplete journeys (total records, completed, incomplete, completion rate), mean/P50/P95/min/max duration where available, traffic count and speed evidence (observation count, total/mean count, mean/P50/P95/min speed, sensor count, time coverage), and changed scenario parameters when available in the validated manifest/comparison.

**VEC consequences:** task population and denominators (generated/completed tasks, completion/incomplete rates, deadline-miss rate over completed tasks with observed latency), latency (count, mean/P50/P95/P99 with support), decisions/offloading (local/V2I/V2V/unknown shares, offload rate, decision counts, drops by cause where scalar), infrastructure (observed RSU count, queue mean/max, utilisation mean/P95, saturation episodes/duration, load balance and fairness where available, per-RSU or spatial support), and contract-gated energy (mean per observed task, per completed task, energy-delay product).

All rows retain exact baseline/variation values, absolute delta (Variation − baseline), relative delta where already supported by the comparison engine, unit, status, and reason codes. Relative delta is unavailable when the baseline is zero, with `BASELINE_ZERO` and `partial` status. Rates identify their denominator explicitly, for example “Completed valid tasks / generated valid tasks” for `task.completion.rate` and “Completed trips / total trip records” for `trip.completion.rate`. Completion among all offered tasks is not conflated with conditional completion among admitted tasks. Missing or partial evidence is kept unavailable, never zero-filled; unavailable rows show exact reason codes and missing-evidence findings. Energy metrics require an explicit compatible task-energy contract, otherwise they remain unavailable with `COMPARISON_PAIR_INCOMPATIBLE`.

**Evidence wording:** “These are deterministic consequences observed in the selected imported or synthetic runs. They are not a live Manchester forecast or proof that the intervention caused the difference.” and “These are deterministic VEC outcomes for the selected runs. They do not prove that an algorithm, RSU placement or infrastructure intervention caused the difference.” No forecast, route recommendation, queue-clearance estimate, causal effect, live traffic claim, or optimal-policy claim is made.

**Navigation:** the page is in **Results**, close to Journey-Time Lens and Compare. Use the actions to open full Compare, baseline/variation Run Overview (via Bundle Import selection), Provenance, or Reports. Compatibility shows same experiment, same random seed, metric version, synthetic/unknown standing, and warnings; an incompatible pair withholds misleading deltas. The report fingerprint and changed-parameter ledger are deterministic and downloadable as JSON.

## Diagnostics & Evidence

This page displays:

- validation summary;
- evidence availability;
- EvidencePack ID/fingerprint;
- rule status for R0-R8;
- triggered candidate hypotheses;
- insufficient rules;
- conflicting evidence;
- typed cross-rule conflict, corroboration, and suppression records;
- exact shared evidence keys and explicit precedence;
- suppressed-for-action and unclassified triggered IDs, while every original RuleResult remains
  visible;
- alternatives;
- missing evidence;
- conditional recommendations;
- DiagnosticReport JSON download.
- CrossRuleReasoningReport JSON download.

Warning: these are deterministic, evidence-based diagnostic hypotheses. They are not proven root causes and should be verified through controlled follow-up experiments.

The cross-rule section does not rank causes or change confidence. R1/R2 conflict chooses no winner;
R1/R4 corroboration records compatible context only; R0 suppression means a retained result is not
actionable until its evidence blocker is repaired. See
[deterministic cross-rule reasoning](cross_rule_reasoning.md).

## Triviality And Portfolio Research

Open **Triviality** after a registered experiment has stored metric collections. Select the
experiment, primary scalar metric, objective direction, and—when genuine matched data exists—equal
ordered lists of training and validation runs to inspect:

- the reusable experiment EvidencePack;
- R3 scenario-triviality status;
- R5 status and the exact compatibility-checked pair evidence;
- a per-seed policy winner map with rank and regret;
- the default transparent synthetic portfolio decision and descriptive regret;
- for `exp-synthetic-portfolio-study`, the fixed three-family development and S5/S6 held-out
  evaluation plus every constituent's held-out result.

These policy profiles and selector rules are synthetic demonstrations. Use the JSON downloads for
reproducible review, not as evidence of trained-policy performance.

Experiment Manager can initialise manual tracking for a registered protocol and advance slots
through `planned`, `received`, `validated`, `matched`, and `complete`, or mark them `rejected`.
Tracking records external progress only; TrafficTwin still launches nothing.

Scenario Builder includes incident/event type, location, severity, timestamp, duration, lanes
closed, demand multiplier, and vehicle references. It can export a linked incident-seeded what-if
configuration. The synthetic preset catalogue includes S5 stadium-event/RSU-siting and S6
road-clearing/lane-closure workflows. Generated outputs remain synthetic fixtures.

## Portfolio Explorer (V2-S3)

Portfolio Explorer surfaces the existing transparent portfolio selector as a supervisor-readable
product workflow. It does not train a policy, does not deploy to Kubernetes, does not perform
live Manchester optimisation, and does not prove causal superiority.

Evidence: every view is labelled synthetic demonstration only unless the source evidence
explicitly says otherwise. The transparent selector is a fixed ordered rule set over declared seed
features (load intensity, T1 share, fleet tier mix, infrastructure capacity mode). The selected
strategy is the first matching rule or the explicit fallback; the rationale comes directly from
the matched rule. Winner/tie rate, regret, and pairwise dominance are descriptive held-out
statistics from the synthetic study fixture (three development families, S5/S6 held-out) and are not
optimality claims.

Challenge Seed Library: seven deterministic synthetic challenges encode supervisor-requested
situations — arena/event surge, lane-closure corridor, T1-heavy weak fleet, Reduced-capacity stress,
High-load forwarding context, Ordered-arrival fallback case, and Scaling stress. Each challenge is a
fixed `ScenarioSeed` override (demand multiplier, birth-rate multiplier, class mix, fleet tier mix,
RSU count/capacity mode, incident fields) reusing the validated seed schema. All seven are
currently `REPRESENTABLE_ONLY`: valid and serialisable as ScenarioSeed configuration, but no generic
current path executes that seed and yields the advertised outcome metrics. TrafficTwin does not currently
provide a generic ScenarioSeed-to-run execution path for this challenge. Where the generic synthetic product has only one abstract capacity field,
it is labelled exactly as `infrastructure.rsu_capacity_mode` (STANDARD/REDUCED) and
`infrastructure.rsu_count`; waiting-room size is not conflated with compute cores. If a future
challenge cannot be represented, it will be marked `NOT_YET_EXECUTABLE` rather than inventing a field. Target
evidence surfaces are those this challenge is intended to probe if executed.

Workflow: choose a challenge seed, inspect scenario features (load intensity, T1 share, fleet tier mix,
infrastructure capacity mode, RSU count, fleet count, demand and birth-rate multipliers), inspect selector decision and
rationale (matched rule ID must agree with the displayed claim; CH-03 T1-heavy weak-fleet shows P1-weak-fleet shadowing P2), inspect all constituent strategies and ranking by mean regret (lower is better; metric objective itself is MAXIMISE), inspect regret/dominance and held-out
evidence (held-out n=2, development does not train the rules — rules are predeclared), then continue to Scenario Builder, Experiments, Compare, or Provenance. The
explorer reads only local deterministic data and requires no provider credentials and has no dependency on internal ConsequenceLensReport or WhatIfPairReceipt.

Limitations: synthetic result, not Manchester or live evidence; no Kubernetes deployment; no live
control; no causal claim; waiting-room vs compute distinction preserved. Illustrative held-out set: n=2. On these two synthetic seeds, the rule selector does not outperform the strongest single constituent.

## Manchester Evidence Hub (V2-M1)

Manchester Evidence Hub provides a supervisor-readable source inventory and activation readiness
view over existing Manchester integration contracts. It does not invent a new acquisition path,
does not fetch network data on render, and does not decide scientific policy.

Each source retains its exact semantics:

- **DfT**: historical traffic counts (not live).
- **WebTRIS**: historical/latest per accepted contract (not casually live).
- **BODS**: live/recent BUS positions, bus-only (not general traffic, not Manchester-wide flow).
- **National Highways**: strategic-road operational evidence (not Manchester city-road coverage).
- **TfGM**: infrastructure/reference unless telemetry has been supplied and accepted (not live traffic telemetry).
- **Static ONS boundaries**: geographic context only (not traffic evidence).
- **Manual incident**: AUTHORED SCENARIO INPUT via Scenario Builder (not an observation).
- **Social media**: deferred — no ingestion.

The hub separates six readiness dimensions per source, each machine-typed:

* **Software support** — does TrafficTwin have code for this source?
* **Acquisition readiness** — can acquisition be attempted under current config?
* **Local evidence** — is qualifying local evidence actually present?
* **Rights / retention** — what authority is recorded?
* **Scientific gate** — is this usable for the gated Manchester scientific path?
* **Freshness** — what freshness category applies (authoritative FreshnessTruthState)?

The hub shows per-source freshness (historical, near_live, live_vehicle, stale, unavailable,
synthetic), configuration (Configured / Not configured), local accepted evidence, acquisition
readiness, rights/retention (NOT RECORDED / OWNER DECISION REQUIRED unless explicitly recorded),
and scientific gate state (BLOCKED / OWNER-SCIENTIFIC DECISION REQUIRED for map matching,
ambiguity threshold, road-class, calibration objective, parameter bounds, uncertainty, 174
map-review decisions, viable demand — not implemented here). No API key or bearer token is
displayed; only Configured / Not configured.

Use **Open Manchester Operations** for detailed source use and explicit acquisition controls,
and **Open Scenario Builder** for manual incident authoring. The hub is offline by default and
works with no workspace and no credentials, showing empty-state readiness and next actions.

Fingerprint binds source IDs, source roles, evidence type, evidence ceiling, coverage, freshness,
software support, acquisition readiness, local evidence, rights/retention, scientific gate, blocker
codes and next-action class (no secrets, no paths, no wall clock) via a canonical portable payload;
identical logical state yields identical fingerprint, cosmetic wording does not change counts.

Identity binds typed readiness state plus immutable source-description semantics (source role,
evidence ceiling and coverage scope). Runtime/status presentation labels (software support,
acquisition readiness, local evidence, rights/retention, scientific gate) are derived from typed
state via authoritative formatters and do not independently define identity — contradictory
presentation is structurally impossible (extra state-display inputs are rejected as unknown).
Source-specific explanation lives in blockers, limitations, next_action and scientific_gate_reasons,
not in the state label.

## Provenance Explorer

The Provenance Explorer is a read-only audit page. It shows how TrafficTwin derived a displayed
metric or diagnostic hypothesis from available artifacts.

Use it to trace:

- `task.completion.rate` back to the metric definition, canonical `TaskRecord` samples, `tasks.csv`
  rows, manifest, seed, run, environment, and fingerprint;
- `infra.utilisation.p95` back to `InfrastructureRecord` samples and `infra_state.csv`;
- `trip.duration.p95_s` back to `TripRecord` samples and `trips.csv`;
- a diagnostic rule result back through findings, evidence keys, metric results, definitions, and
  unavailable links.

Steps:

1. Load an accepted bundle through the existing workflow.
2. Open `Provenance Explorer`.
3. Expand **Report claim provenance completeness (PRO-03)** and choose `run` or `diagnostics` to
   inspect the exact claim denominator, class counts, score, exclusions, and full claim table.
4. Choose `Metric`, `Diagnostic rule`, `Source file row`, or `Run metadata` for an individual
   trace.
5. Inspect trace completeness, lineage, grouped nodes, source-row previews, and validation context.
6. Download trace or report-completeness JSON/CSV/Markdown as appropriate.

Warnings:

- Provenance supports auditability; it does not prove real-world causality.
- Aggregate metrics show eligible input rows and exact counts, not per-row causal weights.
- EvidencePack-only fault-injection traces cannot inspect source rows unless a source bundle exists.
- Source-row previews are bounded and read-only.
- The PRO-03 score measures accepted-row lineage for one named report template. Unavailable claims
  stay in its denominator; it does not measure truth, causal validity, or rejected raw-row yield.

## Downloading JSON

The UI can expose:

- EvidencePack JSON;
- DiagnosticReport JSON;
- ProvenanceTrace JSON and Markdown;
- ProvenanceCompletenessReport JSON and complete claim-inventory CSV;
- validation/metric data through CLI commands.

These JSON documents are useful for reproducibility, tests, and dissertation appendices.

## Reports

Use **Inventory** to search the active workspace by file name, report type, scenario or format. Choose a saved report to download. The most recently saved files appear first.

In **Regenerate**, choose a single run, comparison, diagnostic or full report and select HTML, PDF, Markdown or JSON. Check the proposed bundle paths and destination. Give your report a new filename or confirm replacement of the existing file. Select **Regenerate Selected Report** to save and download the result. The JSON format preserves a structured report for **Compare** and **Exports**.

You can:

- search reports by name, type, format, or scenario hint;
- download existing reports;
- deliberately regenerate a selected report from explicit bundle paths.
- export existing metrics, comparisons, STA-01 studies, or diagnostic results as escaped `.tex`
  tables with an optional deterministic SVG/PDF figure.
- append a bounded analyst note/decision to a typed artifact target, inspect immutable ordered
  history, and opt into a visibly separate annotated report section.
- compare two compatible saved structured report JSON payloads and download exact JSON or
  non-causal Markdown section/claim classifications.
- render one compatible saved report as a bounded supervisor summary with complete availability,
  warnings, limitations, and provenance links, downloadable as one-page PDF, HTML, Markdown, or
  JSON.
- search six local research-record categories through a deterministic read-only, path-redacted
  lexical index built on demand.

Reports are never regenerated automatically. Report content comes from `traffictwin.reporting`, not
from Streamlit page logic.

For a research table, choose the artifact family in **LaTeX research export**, enter the explicit
source and destination paths, optionally choose SVG or PDF, and select **Generate research
export**. Comparison requires a second bundle; Statistical study requires an existing saved STA-01
JSON artifact. Existing destinations require deliberate overwrite. Both outputs show the same
projection fingerprint and preserve source mode, warnings, units, availability, and rule status.
See [LaTeX research tables and static figures](latex_research_exports.md).

For human review context, use **Analyst Annotations (REP-02)**. Select the closed target type and
path-free identifier, add an optional exact fingerprint, declared author label, decision label,
and note, then choose **Append Analyst Annotation**. Earlier entries cannot be edited or deleted;
append a correction instead. Enable **Include matching append-only analyst annotations** during
report regeneration. These entries remain outside computed findings and claim counts. See
[analyst annotations](analyst_annotations.md).

For report-version review, regenerate the same report type twice using `.json` output paths. Under
**Structured Report Diff (REP-03)** choose the baseline and variation JSON files, then select
**Compare Structured Reports**. The table shows unchanged, added, removed, changed, or unavailable
sections; downloads retain exact typed claim paths and values. Narrative, layout, timestamps,
warnings, commands, labels, and annotations are not scientific diff inputs. See
[structured report diffing](structured_report_diffing.md).

For supervisor review, save or select one current typed report JSON. Under **One-page Executive
Summary (REP-04)** enter that path and choose **Generate One-page Executive Summary**. The result
shows complete claim availability, the deterministic five-slot highlight selection, the number of
claims outside the highlights, every warning and limitation, and fingerprinted source/claim links.
Download PDF, HTML, Markdown, or JSON. PDF generation refuses content that needs a second page; it
never deletes caveats. See [one-page executive summary](executive_summary.md).

## Study Capsule Builder

Study Capsule Builder assembles already-derived analysis artifacts — typed report JSON, exported
metric/statistical tables, Markdown summaries, and declared binary members — into one
deterministic, offline-verifiable review capsule. Declare the study identity and version, choose
each logical member with an explicit embed/reference/exclude policy, and build. The result is a
byte-identical ZIP for the same inputs, with per-member SHA-256 checksums, a manifest, and a
`capsule_id` bound to the actual embedded bytes, so two capsules with different content can never
share an identity. Verification re-hashes every member: blank checksums report **tampered**,
missing checksum entries report **malformed**, and the logical member count is reconciled against
the archive entry count. The same builder and verifier are available from the CLI via
`traffictwin capsule`.

Boundaries: raw imported or historical research evidence cannot be embedded — reference or exclude
it explicitly. The capsule is an unsigned archive: internal integrity verification proves the
bytes are unchanged, not who created them. Building a capsule asserts nothing about scientific
acceptance of its contents.

## Search

Search covers findings, append-only annotations, report metadata/text, runs, experiments, and
evidence references. Enter up to 16 terms, select one or more clearly labelled categories, and set
a result limit. Every term must match after Unicode normalisation and absolute-path redaction.
Results show deterministic rank, lexical score, bounded snippet, typed reference, inventory and
omission counts, redaction count, and exact fingerprint. The score is not severity, confidence,
importance, causality, or approval.

The registry is opened read-only and no persistent search index is created. Only bounded direct
non-symlink files under `workspace/reports` are inspected; PDF body text, raw bundle rows, nested
files, and external services are excluded. See [full-text registry search](registry_search.md).

## Registry Maintenance

Before upgrading a valuable workspace, make an independent copy of its SQLite registry. Use
`traffictwin registry migration-status PATH` for a strictly read-only version, ledger, and
integrity check. Use `traffictwin registry migrate PATH` to apply all pending ordered changes in one
transaction. A failure rolls back the whole invocation; a completed target is a byte-idempotent
no-op. TrafficTwin refuses unknown objects, malformed/tampered schemas, future versions, and
downgrades rather than silently repairing them. See
[registry schema migrations](registry_migrations.md).

## Settings

Settings stores session-scoped preferences such as theme label, default replay speed, default report
format, preferred export directory, and demo defaults. It does not create user accounts or persist
profiles outside the Streamlit session.

## About

About shows package version, synthetic generator version, metric version, diagnostic ruleset
version, provenance schema version, Python version, commit hash when available, and licence status.
It also states the custom-metric trust boundary: explicit local registration, two-run repeatability
checking, isolated failures, no uploads, and no sandbox. The licence remains not yet specified.

## Statistical Study

Use **Analysis → Statistical Study** only after an experiment plan and its completed
`MetricCollection` results are in the active registry. Select the exact baseline, variation,
algorithm, checkpoint, metric, objective, common-seed set, and resampling settings, then choose
**Evaluate paired study**. Review exclusions before interpreting the effect. The page shows the
signed original-unit mean, paired-bootstrap interval, sign-flip test, paired effect sizes,
assumptions, limitations, and deterministic JSON/Markdown/CSV downloads.

The page cannot run an experiment, recompute metrics, infer a missing replicate, choose a compatible
subgroup, prove causality, invent a practical margin, or convert synthetic evidence into external
validation.

Select **N-way policy ranking (STA-02)** on the same page to compare two or more registered
policies independently within each selected scenario family. Every policy uses the same complete
common-seed rows. Review missing/incompatible seeds, the numerical tie tolerance, mean interval,
rank frequencies, and top-rank frequency before interpreting the order. Download the typed
JSON/Markdown/audit CSV. Full methods and command examples are in
[paired statistical studies](statistical_studies.md) and [N-way policy ranking](n_way_ranking.md).

Select **Paired equivalence TOST (STA-03)** only after choosing a defensible original-unit margin
before inspecting the result. Declare its practical, literature, or explicitly provisional basis,
write the justification, supply a reference for literature, and choose alpha. Review both
one-sided p-values, the corresponding Student-t interval, conclusion, and inherited STA-01 audit.
An available failed result means equivalence was not demonstrated; it does not prove difference.
See [paired equivalence testing](equivalence_testing.md).

Select **Versioned regression gate (STA-04)** to evaluate a committed golden without changing it.
Upload the candidate or approved JSON. Metric contracts select a registered run; paired-study
contracts use the current STA-01 session result. Review approval status, source policy, every
expected/actual/error/tolerance row, ignored fields, blocking findings, and fingerprints. A pass
covers only declared assertions; fail means a complete scalar exceeded tolerance; unavailable
means the contract could not make its declared comparison. Download JSON/Markdown/CSV. Generate
and deliberately approve goldens with the CLI described in
[versioned regression gates](regression_gates.md).

Select **Power analysis helper (STA-05)** before confirmatory results are inspected. Declare the
metric/unit, signed target effect, prospective paired-difference variance, two-sided alpha, target
power, input bases, justifications, references or pilot size, synthetic state, and search ceiling.
Review the required common-seed pairs, total baseline-plus-variation runs, achieved and preceding
approximate power, labels, warnings, assumptions, and provenance. This is a prospective planning
aid—not guaranteed achieved power or evidence about a completed study. Download deterministic
JSON/Markdown/CSV. See [paired common-seed power analysis](power_analysis.md).

## Preregistration Studio

Preregistration Studio governs a versioned scientific plan: what was declared before evidence,
what changed, and whether the declared decision gate can be evaluated. Draft a plan — study
question, evidence mode, primary outcomes with metric version/unit/denominator, replication unit
and identifiers, planned arms, cohort and exclusion rules, missingness policy, analysis method
(with alpha/threshold where applicable; TOST equivalence requires an explicit margin and basis),
multiplicity policy, stopping rule, and decision interpretation. Freezing validates the complete
plan, derives a deterministic run-cell matrix (every identity column stays visible), and produces
an immutable SHA-256 fingerprint. A frozen plan is never edited in place: amendments create a new
version linked to the parent fingerprint with a field-level diff, labelled `pre_evidence` or
`post_evidence`; post-evidence taint carries through descendant versions.

Evidence is attached by immutable artifact fingerprint with an explicit admission state.
Unadmitted evidence is never reinterpreted as admitted, and the decision gate reports
**UNAVAILABLE** (required evidence missing), **BLOCKED** (extra, incompatible, or unadmitted
evidence in admitted-research mode), or **READY** (all expected cells present and compatible).

Boundaries: this is governance only. Freezing a plan is not scientific approval, a successful
process exit is never a decision rule, and the studio never executes research, imports raw
research data, or reads active research output directories.

## Resource Strategy Explorer

Resource Strategy Explorer inspects admitted or explicitly synthetic resource-strategy studies
across traffic/VEC policy arms with matched-cohort descriptive comparison. Select a study to see
per-arm summaries, queue and resource cost views, a per-metric compatibility audit
(version/unit/denominator against the registered contract), and complete pairwise interpretations
that always carry both arm identities, direction, magnitude, unit, and the qualifier
"descriptive only". Reports round-trip as portable deterministic JSON and export as Markdown/CSV.

Boundaries: the page is read-only over synthetic or separately admitted study evidence — it runs
nothing. Metrics without a registered compatibility contract fail closed as UNAVAILABLE, an
incompatible metric is gated out of arm summaries entirely (no numeric aggregates), reserved
metric keys cannot be shadowed by supplied values, and no winner/best/optimal claim is made
anywhere.

## Study Workspace

Study Workspace is a read-only research-lifecycle cockpit. It references existing research
artifacts (preregistrations, experiments, capsules, reports) and derives lifecycle stage and
lineage links between them so a researcher can see where a study stands and what produced what.

Boundaries: the page mutates nothing — it never creates, edits, promotes, or deletes an
artifact, and a derived lifecycle stage is a description, not an approval.

## Evidence Admission Inbox

Evidence Admission Inbox is the human review queue between validated artifacts and preregistered
evidence attachment. Validated candidates queue for a named reviewer decision; admission and
rejection each record who decided and why. The `traffictwin evidence-admission` CLI offers the
same queue for scripted review preparation.

Boundaries: validation alone never admits evidence, nothing is attached automatically, and a
rejected candidate stays visible with its recorded reason.

## Metric Contract Registry

Metric Contract Registry defines and validates closed metadata contracts for custom metrics —
name, unit, direction, denominator, and compatibility constraints — without any executable code.
Contracts can be validated, merged, and fingerprinted from the page or via
`traffictwin metric-contract`.

Boundaries: a contract is metadata only; registering one grants no execution and legacy Resource
Strategy behaviour is unchanged. Downstream pages stay fail-closed for metrics whose contracts
are unavailable or incompatible.

## Calibration Workbench

Calibration Workbench descriptively compares admitted observed evidence with simulation
candidates over aligned half-open windows. Evidence is fingerprint-bound, and the summary score
is a dimensionless weighted mean normalized error (Σ(weight×mae/scale)/Σweight) with a
per-metric coverage gate.

Boundaries: the page is read-only and descriptive — it does not calibrate, fit, rank, or claim
validity, and evidence that fails the coverage gate is excluded explicitly rather than scored.

## Baseline Registry

Baseline Registry declares and promotes the exact artifact that is the current baseline for a
stated purpose. Promotion is an explicit reviewed act with a recorded decision trail; the
`traffictwin baseline` CLI manages candidates, approvals, and the promotion workflow.

Boundaries: nothing is promoted automatically — importing, validating, or registering an
artifact never makes it a baseline.

## Study Accrual Monitor

Study Accrual Monitor deterministically shows how collected and reviewed evidence compares with
the frozen preregistered plan over time, including accrual progress and deviations from the
planned schedule.

Boundaries: the monitor reads admitted evidence and the frozen plan only; it caches no shortcut
state and never modifies the plan or the evidence it reports on.

## Reproducibility Replay

Reproducibility Replay re-executes allowlisted deterministic analyses from verified capsule
artifacts and emits a receipt with a fingerprint comparison against the original result. The
`traffictwin replay` CLI provides the same verify-and-replay workflow.

Boundaries: only allowlisted deterministic adapters run — no arbitrary code, no network, and a
fingerprint mismatch is reported, never repaired.

## Contract Drafting Assistant

Contract Drafting Assistant profiles between 2 and 20 local tabular samples and drafts a
reviewable source data contract from what the samples agree on. The handoff to Data Contract
Workbench is draft-only: `draft_only=True`, `freeze_executed=False`, and
`human_review_required=True`.

Boundaries: the assistant never freezes a contract, exact schema field names are preserved
across report/draft/JSON/CSV/handoff/UI, and high-confidence sensitive identifiers are flagged
`PRIVACY_REVIEW_REQUIRED` for human review without collapsing field identity or leaking values.

## Event-to-Scenario Bridge

Event-to-Scenario Bridge deterministically maps a declared authored event to four reviewable
handoffs (scenario, mutation, sweep, and what-if requests) so an observed disruption can become
a planned study input.

Boundaries: every handoff is unexecuted — the bridge launches nothing, and each handoff remains
a reviewable request until a human acts on it elsewhere.

## Multi-Objective Trade-Off Explorer

Multi-Objective Trade-Off Explorer shows the descriptive non-dominated (Pareto) frontier across
compatible policy arms under declared metrics and hard constraints, so competing objectives can
be inspected together.

Boundaries: the frontier is descriptive, not a recommendation; metrics that are unavailable or
contract-incompatible fail closed and no winner/best/optimal claim is made.

## Workspace Activation

Workspace Activation is a preview-first, confirmation-gated wizard for activating a real local
TrafficTwin workspace. Every step shows exactly what would change before an explicit
confirmation, and `traffictwin workspace` provides the same wizard for the terminal.

Boundaries: rendering the page performs no network, provider, or filesystem action — only an
explicit confirmation does, and the preview is the complete statement of what will happen.

## Trusted Custom Metrics For Developers

Researchers can register reviewed local deterministic functions through the Python
`MetricPluginRegistry` and pass that registry explicitly to whole-run, bundle, window, evidence,
SUMO canonical-trip, or provenance services. This is a developer API rather than an upload form.
Inspect its machine-readable boundary with:

```bash
traffictwin metrics plugin-api --format json
```

The contract must declare canonical inputs, missing-row policy, minimum support, unit, scope,
version, output schema, optional window anchor, unavailable behavior, and provenance. The engine
executes the function twice and isolates failures. Follow the complete example in
[Custom metric plugins](custom_metric_plugins.md).

## Advanced Research Outputs

- On Replay, a source-coordinate corridor plane appears only when vehicle x/y evidence exists; it
  is explicitly non-geographic.
- In Provenance Explorer's metric view, expand the complete contribution ledger to inspect or
  download every accepted candidate row.
- In Diagnostics & Evidence, expand the constrained narrative to read prose that cites the
  existing structured findings and adds no diagnoses.
- Reports accepts `.pdf` output paths in addition to Markdown and HTML.
- Reports can emit bounded escaped `.tex` research tables and optional deterministic SVG/PDF
  figures from four completed typed artifact families.
- Reports can append/read typed analyst history and render it in a distinct non-computed section
  without changing computed claims.
- Reports can save typed `.json` payloads and compare compatible metric/rule/comparison snapshots
  without parsing rendered prose.
- Mock Evaluation Analysis loads only files labelled `dataset_mode=synthetic_mock`; its bundled
  fixture is not participant evidence.

For case-study generation, extended fault evaluation, portfolio reports, browser auditing, and
CLI examples, see [Advanced research tools](advanced_research_tools.md).

## Greater Manchester Baseline Network

TrafficTwin can build a deterministic SUMO road network for Greater Manchester from an
OpenStreetMap extract. This is **infrastructure only**: it produces road geometry. It does not
calibrate traffic, does not validate the model against observations, does not show live traffic,
and does not run a VEC experiment.

The baseline scope is **Greater Manchester** (all ten boroughs). **Manchester local authority is a
filter over that one network**, not a second network, and the baseline is checked to contain both
Manchester city centre and the University of Manchester area.

Everything runs from the command line, never from a page, so no browser refresh can trigger a
download or a build:

```bash
traffictwin integration manchester network scope
traffictwin integration manchester network acquire <workspace> --confirm
traffictwin integration manchester network decode --extract <pbf> --output <osm.xml>
traffictwin integration manchester network build <workspace> --extract <osm.xml> --network-id gm-1
traffictwin integration manchester network status <workspace>
```

Two things are worth knowing before you rely on a build:

- **Rebuilds are not guaranteed to match.** SUMO writes a timestamp into every network file, so the
  raw file always differs. TrafficTwin also records an "identity" checksum with that banner removed
  — but at Greater Manchester scale even that is only *usually* stable: in three measured builds,
  two matched exactly and one differed in 238 of 10.9 million lines, all of them roundabout
  groupings. Road, junction and traffic-light counts were identical every time. So TrafficTwin
  never claims a build is reproducible; it says `not_verified` until you compare two real builds.
- **DfT traffic counts only cover Manchester local authority.** Inside the wider Greater Manchester
  network that is partial coverage. Places without counts are shown as *uncovered*, never as zero
  traffic — no survey point is not the same thing as no vehicles.

Source and licence: OpenStreetMap via Geofabrik, ODbL 1.0, attributed as
`© OpenStreetMap contributors, ODbL 1.0`. Downloaded extracts stay in your workspace and are never
committed to the repository.

## Data-Mode Labels

| Label | Meaning in current prototype |
|---|---|
| `SYNTHETIC` | Repository fixture data, not real experiment output. |
| `IMPORTED` | A user-supplied historical bundle accepted by validation. |
| `HISTORICAL REPLAY` | Timestamp-driven replay over imported records. |
| `NEAR-LIVE` | Future unsupported mode. |
| `TRUE LIVE` | Future unsupported mode requiring real live source. |

## Standalone Demo Workspace

Use separate folders for the eight-scenario starter and the 62-scenario demonstration. Both put inputs under `bundles/` and generated files under `reports/` and `exports/`.

```bash
traffictwin start --prepare-only
traffictwin demo initialise .demo
traffictwin demo launch .demo
```

Reopen a workspace to continue your session. Resetting a marked demonstration replaces its contents, including your local changes. See the [standalone guide](standalone_demo.md) before resetting. The policy profiles are synthetic. Creating a demonstration never runs an external simulator or connects to a live source.

## Public Synthetic Dashboard

```bash
traffictwin release stage-demo-site .traffictwin-demo --output public
```

Open `public/index.html`. The offline explorer displays the baseline and five synthetic variations with time-series controls, recorded metrics, diagnostic statuses and report links. See [deployment](deployment.md) for the staged files and verification process.

## Private TOS Supervisor Pack

On `TOS Training & Audit`, select a comparison campaign and press `Prepare private research
exports`. Download the supervisor ZIP to obtain reports, checksums, evaluation notes, and current
integration gates.

Keep this ZIP private until permission to share Randy-derived aggregate results is recorded. The
public TOS atlas command is intentionally separate and permission-gated.

Related documents:

- [Standalone demo](standalone_demo.md)
- [Demo script](demo_script.md)
- [Demo checklist](demo_checklist.md)
- [CLI reference](cli_reference.md)
- [Deployment](deployment.md)
- [Supervisor and viva pack](supervisor_pack.md)
- [Provenance Explorer](provenance_explorer.md)
- [Accepted-row difference provenance](difference_provenance.md)
- [Bounded provenance graph exports](provenance_graph_exports.md)
- [Advanced research tools](advanced_research_tools.md)
- [Common-seed paired statistical studies](statistical_studies.md)
- [Paired equivalence testing](equivalence_testing.md)
- [Versioned regression gates](regression_gates.md)
- [Paired common-seed power analysis](power_analysis.md)
- [Limitations and future work](limitations_and_future_work.md)
