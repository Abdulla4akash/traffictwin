# TrafficTwin v0.7 local usage

This is the current operator runbook for the v0.7 release line. It covers two deliberately
different local modes:

1. a populated standalone demonstration containing deterministic synthetic fixtures; and
2. an existing isolated v0.7 workspace that may contain accepted Manchester artifacts.

The modes are not interchangeable. A synthetic demo is useful for exploring the product, but it
contains no Manchester evidence. A structurally valid v0.7 workspace is only a safe container; its
marker does not prove that any source artifact, mapping, calibration, baseline or comparison has
been accepted.

The immutable `v0.6.0` tag remains available as the frozen baseline. The `main` branch and package
metadata now identify `v0.7.0`. These instructions do not accept a capability, create evidence or
authorise source acquisition.

## 1. Start from the repository root

```bash
cd /path/to/traffictwin
uv sync --locked
uv lock --check
```

Do not create a demo or v0.7 workspace inside a valuable existing workspace. Prefer an explicit
owner-selected directory outside the repository for durable local state, or a fresh temporary
directory for a disposable demonstration.

For a new durable v0.7 workspace, use the path-free preview and exact-confirmation workflow in
[durable v0.7 workspace creation](v07_durable_workspace.md). A new empty container is still not
evidence and does not authorise source acquisition.

For a first visit with no server running, `uv run --locked traffictwin start` opens eight synthetic scenarios in `.traffictwin-demo/`. Use `--prepare-only` to build the examples without a server. Section 3 prepares the full 62-scenario workspace separately.

## 2. Reuse a running synthetic demo

Before starting another server on the usual local port, check whether one is already healthy:

```bash
lsof -nP -iTCP:8501 -sTCP:LISTEN
curl --fail --silent --show-error http://127.0.0.1:8501/_stcore/health
```

If the health endpoint prints `ok`, open <http://localhost:8501> and keep the existing process.
Starting a second process on the same port adds no data and will fail with an address-in-use error.

If the exact existing demo path is known, inspect it without changing it:

```bash
uv run traffictwin demo status /exact/path/to/demo
```

An acceptable standalone status reports `valid_workspace: True` and `synthetic: true`. Scenario,
run, report and comparison counts describe that workspace only; they are not Manchester or
scientific evidence counts.

If the known demo directory still exists but the server stopped, restart it explicitly:

```bash
uv run traffictwin demo launch /exact/path/to/demo --port 8501
```

The launch command runs Streamlit in the foreground. Keep that terminal open, and stop this exact
process with `Ctrl-C` when finished.

## 3. Create a fresh disposable synthetic demo

Use this only when there is no usable known demo. It writes outside the repository and keeps the
synthetic boundary obvious:

```bash
TRAFFICTWIN_DEMO_ROOT="$(mktemp -d)"
TRAFFICTWIN_DEMO_PATH="$TRAFFICTWIN_DEMO_ROOT/demo"
uv run traffictwin demo initialise "$TRAFFICTWIN_DEMO_PATH"
uv run traffictwin demo status "$TRAFFICTWIN_DEMO_PATH"
uv run traffictwin demo launch "$TRAFFICTWIN_DEMO_PATH" --port 8501
```

Use `--dry-run` to preview the fixed Streamlit command without starting it:

```bash
uv run traffictwin demo launch "$TRAFFICTWIN_DEMO_PATH" --port 8501 --dry-run
```

Do not use `demo reset --yes` during ordinary use. Reset deliberately replaces a marked demo
workspace and is appropriate only when the operator explicitly wants regeneration.

## 4. What to use in the synthetic UI

The populated demo supports the normal import-first workflow:

- **Home** and **Guided Demo** for task-oriented navigation;
- **Bundle Import & Validation** for strict bundle checks;
- **Run Overview**, **Replay**, **Infrastructure**, **Journey Time** and the evidence
  pages for deterministic synthetic analysis;
- **What-if Compare**, **Statistical Study**, **Reports** and **Provenance Explorer** for
  comparisons, exports and lineage; and
- the **Platform** pages for inventory, forecasts, draft-only composition, analytics quality,
  evidence-matrix, observatory, decision-safety and synthetic Decision Audit views.

Keep the visible labels intact when presenting results:

- `synthetic` means a software fixture, not an observed road or VEC result;
- a prediction or forecast is not evidence;
- a composer output is a draft, not approval or execution;
- a dry run or local SUMO smoke is software evidence only; and
- unavailable or empty Manchester layers must remain unavailable or empty, never be filled with
  synthetic data or relabelled as Manchester.

## 5. Connect an existing v0.7 workspace

Only connect a real workspace after the owner supplies its exact existing path. Do not search
ignored directories, inspect private workspaces to guess a path, or assume a conventional
`workspace-v0.7` directory exists.

Set the supplied path and validate its strict marker read-only:

```bash
TRAFFICTWIN_V07_WORKSPACE=/absolute/owner-supplied/workspace
uv run traffictwin release v07-workspace-inspect \
  "$TRAFFICTWIN_V07_WORKSPACE" --format json
```

Continue only when the command exits successfully. It verifies the non-symlinked directory,
`workspace-v0.7.json`, exact required layout, active registry and supported registry schema without
changing them. Do not treat `valid: true` as a claim that Manchester artifacts are present or
accepted.

Keep the synthetic demo available on port 8501 and use the fixed, preflight-confirmed local
real-workspace profile on port 8502. Place provider credentials only in the process environment;
do not put them in the repository, command arguments, workspace marker or Streamlit session state:

```bash
uv run traffictwin release v07-real-preflight \
  "$TRAFFICTWIN_V07_WORKSPACE" --format json
TRAFFICTWIN_REAL_RUN_PLAN="replace-with-the-confirmed-plan-fingerprint"
uv run traffictwin release v07-real-launch \
  "$TRAFFICTWIN_V07_WORKSPACE" \
  --expected-plan "$TRAFFICTWIN_REAL_RUN_PLAN"
```

Then open <http://localhost:8502>. This process is foreground-only, loopback-only and local. The
launcher sets the verified workspace/registry paths in its child process; it does not rewrite the
workspace marker. After the first configured app session, the server refreshes BODS bus positions
every minute and the three National Highways layers every five minutes. The page checks for newly
published overlays every 30 seconds and rerenders them without another source call. Manual
refreshes remain fallbacks. Provider or validation failure retains the previous overlay and labels
it stale instead of presenting it as current. A newly fetched BODS row whose provider timestamp is
old also remains stale. See [local real-workspace run profile](v07_real_workspace_run.md).

The default interval is 300 seconds. Set
`TRAFFICTWIN_NATIONAL_HIGHWAYS_AUTO_REFRESH_SECONDS=off` to disable it, or select an integer from 60
through 540 seconds. BODS defaults to 60 seconds; set
`TRAFFICTWIN_BODS_AUTO_REFRESH_SECONDS=off` to disable it, or select an integer from 60 through 300
seconds. Restart the exact server process after changing an interval, key, or bounding box. BODS
raw snapshots remain private and its cleanup remains preview/confirmation-gated; automatic
collection does not resolve the identifier/privacy or legal-retention decisions.

Important distinctions:

- Do not run `traffictwin demo launch` against a v0.7 workspace. That launcher requires the
  standalone `workspace.yaml` layout and points at `registry.sqlite`, not the v0.7 registry path.
- Do not run either workspace initialiser against an existing workspace. Creation is new-only,
  and a freshly created empty workspace would not make Manchester layers appear.
- A Manchester page must continue to show each source's actual accepted, stale, historical,
  unavailable or excluded state. Missing data is not zero.
- The workspace marker does not resolve the open DfT/WebTRIS time semantics, BODS longitudinal
  privacy decisions, Bee Network scope, mapping review, calibration, baseline or comparison gates.

If the owner specifically wants the real workspace on port 8501, first stop the exact synthetic
server with `Ctrl-C`, confirm the port is free, and then use the same direct Streamlit command with
`--server.port 8501`. Do not use a broad process-kill command.

## 6. Data and credential safety

National Highways automatic acquisition requires the owner-authorised environment-only key shown
above. BODS and every other source retain their source-specific authority and workflow; this
server-lifetime setting does not authorise them.

During ordinary viewing:

- do not print process environments or credentials;
- do not open raw quarantine bytes merely to populate a page;
- do not copy private absolute paths into reports, screenshots or commits;
- do not publish row-level BODS positions or longitudinal identifiers;
- do not turn a provider silence into a timezone default; and
- do not commit owner-local workspace artifacts.

## 7. Troubleshooting

| Symptom | Safe response |
|---|---|
| Port 8501 is already in use | Check `/_stcore/health`; reuse the healthy app or choose another port. |
| `demo status` says the workspace is invalid | Stop. Confirm the exact demo path; do not initialise over the directory. |
| `v07-workspace-inspect` refuses the path | Stop. Ask for the exact owner-supplied path or repair authority; do not guess or bypass the marker. |
| Manchester layers are unavailable or show zero accepted artifacts | Preserve that state. A valid container is not populated evidence. |
| The UI shows the wrong registry after changing paths | Stop the exact Streamlit process and relaunch with both workspace variables set together. |
| National Highways status says automatic refresh is inactive | Confirm the validated workspace and process-only key were present when Streamlit started, then restart that exact process. |
| A National Highways layer is stale despite automatic refresh | Read the displayed failure code. Keep the cached layer stale while correcting key, provider, schema, network or workspace failure; do not relabel it current. |
| A page asks for approval, calibration or review input | Use the prepared decision artifact and obtain the responsible human decision; do not invent a default. |

## 8. Related documentation

- [Standalone demo](standalone_demo.md)
- [Workspace setup and side-by-side operation](workspace_setup.md)
- [Durable v0.7 workspace creation](v07_durable_workspace.md)
- [Local real-workspace port-8502 run profile](v07_real_workspace_run.md)
- [Complete product and usage guide](full_product_guide.md)
- [Manchester Operations UI boundary](integration/manchester_operations_ui.md)
- [Current v0.7 progress and blockers](current_progress_v0_7.md)
- [External decision pack](v07_external_decision_pack.md)
- [Security and privacy](security_and_privacy.md)
