"""Consistent UI labels."""

from __future__ import annotations

from enum import StrEnum


class DataMode(StrEnum):
    """Visible data-mode labels."""

    SYNTHETIC = "SYNTHETIC"
    IMPORTED = "IMPORTED"
    HISTORICAL_REPLAY = "HISTORICAL REPLAY"
    NEAR_LIVE = "NEAR-LIVE"
    TRUE_LIVE = "TRUE LIVE"


class UiPage(StrEnum):
    """Application pages."""

    HOME = "Home"
    GUIDED_DEMO = "Guided Demo"
    EXPERIMENT_PLANNER = "Experiment Planner"
    PARAMETER_SWEEP = "Parameter Sweep"
    SCENARIO_MUTATION = "Scenario Mutations"
    WHATIF_STUDIO = "What-If Studio"
    SCENARIO = "Scenario Builder"
    BUNDLE_IMPORT = "Bundle Import & Validation"
    MANIFEST_WIZARD = "Manifest Inference Wizard"
    SUMO_IMPORT = "SUMO Output Import"
    TOS_DATA = "TOS Data Import"
    VEC_WORKBENCH = "VEC Reproduction Workbench"
    TOS_RESULTS = "TOS Results"
    TOS_REPLAY = "TOS Mobility & RSU Replay"
    TOS_TRAINING = "TOS Training & Audit"
    EXPERIMENT_MANAGER = "Experiment Manager"
    TRIVIALITY = "Triviality & Winner Map"
    OPERATIONS = "Replay"
    RUN_OVERVIEW = "Run Overview"
    TEMPORAL_METRICS = "Temporal Metrics"
    EVENT_ALIGNED_ANALYSIS = "Event-Aligned Analysis"
    ENERGY = "Energy Evidence"
    FAIRNESS = "Fairness Evidence"
    THRESHOLD_SENSITIVITY = "Threshold Sensitivity"
    STATISTICAL_STUDY = "Statistical Study"
    SPATIAL_RSU = "Spatial & RSU Evidence"
    INFRASTRUCTURE = "Infrastructure & Congestion"
    COMPARE = "Comparison"
    JOURNEY_TIME = "Journey-Time Lens"
    CONSEQUENCE_LENSES = "Consequence Lenses"
    PORTFOLIO_EXPLORER = "Portfolio Explorer"
    MANCHESTER_EVIDENCE_HUB = "Manchester Evidence Hub"
    PREREGISTRATION_STUDIO = "Preregistration Studio"
    EVIDENCE = "Diagnostics & Evidence"
    PROVENANCE = "Provenance Explorer"
    REPORTS = "Reports"
    STUDY_CAPSULE = "Study Capsule Builder"
    PARTICIPANT_EVALUATION = "Mock Evaluation Analysis"
    DATA_CONTRACT_WORKBENCH = "Data Contract Workbench"
    SEARCH = "Search"
    SETTINGS = "Settings"
    ABOUT = "About"
    RESOURCE_STRATEGY_EXPLORER = "Resource Strategy Explorer"
    STUDY_WORKSPACE = "Study Workspace"
    EVIDENCE_ADMISSION_INBOX = "Evidence Admission Inbox"
    METRIC_CONTRACT_REGISTRY = "Metric Contract Registry"
    CALIBRATION_WORKBENCH = "Calibration Workbench"
    BASELINE_REGISTRY = "Baseline Registry"
    STUDY_ACCRUAL_MONITOR = "Study Accrual Monitor"
    REPRODUCIBILITY_REPLAY = "Reproducibility Replay"
    CONTRACT_DRAFTING_ASSISTANT = "Contract Drafting Assistant"
    EVENT_SCENARIO_BRIDGE = "Event-to-Scenario Bridge"
    MULTIOBJECTIVE_TRADEOFF = "Multi-Objective Trade-Off Explorer"
    WORKSPACE_ACTIVATION = "Workspace Activation"


PAGE_DESCRIPTIONS: dict[UiPage, str] = {
    UiPage.HOME: "Workspace status, quick actions, and current prototype limits.",
    UiPage.GUIDED_DEMO: (
        "Follow the validated synthetic or imported-simulation evidence workflow stage by stage."
    ),
    UiPage.EXPERIMENT_PLANNER: (
        "Define a reproducible comparison plan from registered seeds, policies, and random seeds."
    ),
    UiPage.PARAMETER_SWEEP: (
        "Expand bounded parameter grids into labelled seeds, local synthetic bundles, or "
        "unexecuted external requests."
    ),
    UiPage.SCENARIO_MUTATION: (
        "Apply one deterministic mutation to a copied synthetic/evaluation bundle with an exact "
        "change ledger."
    ),
    UiPage.WHATIF_STUDIO: (
        "Generate a deterministic synthetic baseline/variation pair and continue to Compare."
    ),
    UiPage.SCENARIO: "Author deterministic synthetic scenario configurations and bundles.",
    UiPage.BUNDLE_IMPORT: "Validate and import TrafficTwin run bundles.",
    UiPage.MANIFEST_WIZARD: (
        "Suggest CSV mappings deterministically, edit them, and confirm before analysis."
    ),
    UiPage.SUMO_IMPORT: ("Explore completed SUMO output or run the controlled synthetic example."),
    UiPage.TOS_DATA: (
        "Inspect and import documented TOS evaluation summaries and historical source arrays."
    ),
    UiPage.VEC_WORKBENCH: (
        "Inspect pinned VEC sources and run typed validation, preprocessing, execution, "
        "inspection, comparison, and export workflows."
    ),
    UiPage.TOS_RESULTS: (
        "Explore the imported evaluation matrix, paired campaign deltas, and domain labels."
    ),
    UiPage.TOS_REPLAY: (
        "Replay documented source steps and inspect processed mobility, RSU, and task evidence."
    ),
    UiPage.TOS_TRAINING: (
        "Inspect source training histories, reproducibility checks, and research-safe exports."
    ),
    UiPage.EXPERIMENT_MANAGER: (
        "Browse experiments, runs, seeds, comparisons, and provenance links."
    ),
    UiPage.TRIVIALITY: (
        "Inspect experiment-level triviality evidence, policy winners, regret, and portfolio "
        "output."
    ),
    UiPage.OPERATIONS: "Inspect imported data through deterministic historical replay controls.",
    UiPage.RUN_OVERVIEW: "Review run-level metrics computed by the Phase 3 engine.",
    UiPage.TEMPORAL_METRICS: (
        "Compute deterministic metrics over declared aligned half-open time windows."
    ),
    UiPage.EVENT_ALIGNED_ANALYSIS: (
        "Align compatible evidence around a declared event anchor and compare before, during and after windows."  # noqa: E501
    ),
    UiPage.ENERGY: (
        "Inspect contract-gated task energy and evaluate the deterministic R8 candidate."
    ),
    UiPage.FAIRNESS: (
        "Inspect evidence-gated operational vehicle-tier and RSU disparity measures."
    ),
    UiPage.THRESHOLD_SENSITIVITY: (
        "Sweep provisional R5/R7/R8 thresholds without silently changing rule defaults."
    ),
    UiPage.STATISTICAL_STUDY: (
        "Evaluate paired comparisons, N-way rankings, TOST equivalence, regression gates, and "
        "prospective power plans."
    ),
    UiPage.SPATIAL_RSU: (
        "Inspect exact V2I execution-target outcomes and contracted source-frame spatial cells."
    ),
    UiPage.INFRASTRUCTURE: "Inspect RSU queue, utilisation, and saturation summaries.",
    UiPage.COMPARE: "Compare baseline and variation runs without causal labels.",
    UiPage.JOURNEY_TIME: "Review imported or synthetic trip-duration evidence.",
    UiPage.CONSEQUENCE_LENSES: (
        "Inspect curated traffic and VEC consequence lenses over an existing "
        "baseline/variation comparison."
    ),
    UiPage.PORTFOLIO_EXPLORER: (
        "Explore transparent portfolio selection, candidate ranking, regret and challenge seeds "
        "over synthetic demonstration evidence only."
    ),
    UiPage.MANCHESTER_EVIDENCE_HUB: (
        "Manchester source inventory, readiness, evidence standing and activation blockers. "
        "Synthetic/manual input is not promoted to observed evidence."
    ),
    UiPage.PREREGISTRATION_STUDIO: (
        "Govern a versioned scientific plan that freezes intended analyses before "
        "evidence is attached, preserves amendments, and evaluates the decision gate."
    ),
    UiPage.EVIDENCE: "Inspect evidence availability and deterministic diagnostic hypotheses.",
    UiPage.PROVENANCE: "Trace displayed results back to source rows and bundle context.",
    UiPage.REPORTS: "Find, download, and deliberately regenerate deterministic reports.",
    UiPage.STUDY_CAPSULE: (
        "Assemble derived artifacts into a deterministic, offline-verifiable review capsule."
    ),
    UiPage.PARTICIPANT_EVALUATION: (
        "Analyse explicitly labelled synthetic mock evaluation results; no participant data."
    ),
    UiPage.DATA_CONTRACT_WORKBENCH: (
        "Preserve what a source is expected to provide and explain how a later sample "
        "differs, with versioned contracts and deterministic drift findings."
    ),
    UiPage.SEARCH: (
        "Search findings, annotations, reports, runs, experiments, and evidence references."
    ),
    UiPage.SETTINGS: "Adjust local UI preferences for replay, reports, and demo workflow.",
    UiPage.ABOUT: "Review package, schema, metric, diagnostic, and generator versions.",
    UiPage.RESOURCE_STRATEGY_EXPLORER: (
        "Inspect admitted or explicitly synthetic resource-strategy studies "
        "across traffic/VEC policies with matched-cohort comparison."
    ),
    UiPage.STUDY_WORKSPACE: (
        "Reference and explain existing research artifacts with derived lifecycle and lineage."
    ),
    UiPage.EVIDENCE_ADMISSION_INBOX: (
        "Human review queue between validated artifacts and preregistered evidence attachment, "
        "where validation alone never admits evidence."
    ),
    UiPage.METRIC_CONTRACT_REGISTRY: (
        "Define and validate closed metadata contracts for custom metrics without executable code."
    ),
    UiPage.CALIBRATION_WORKBENCH: (
        "Read-only, descriptive comparison of admitted observed evidence with simulation "
        "candidates using half-open windows, fingerprint binding, and weighted normalized error."
    ),
    UiPage.BASELINE_REGISTRY: (
        "Declare and promote the exact artifact that is the current baseline for a purpose "
        "through explicit review."
    ),
    UiPage.STUDY_ACCRUAL_MONITOR: (
        "Deterministic monitor showing how collected and reviewed evidence compares with the "
        "frozen preregistered plan over time."
    ),
    UiPage.REPRODUCIBILITY_REPLAY: (
        "Replay verified capsule artifacts via allowlisted deterministic adapters and emit "
        "receipt with fingerprint comparison."
    ),
    UiPage.CONTRACT_DRAFTING_ASSISTANT: (
        "Profiles 2-20 local tabular samples and drafts a reviewable source data contract "
        "(draft-only, no freeze)."
    ),
    UiPage.EVENT_SCENARIO_BRIDGE: (
        "Deterministic unexecuted bridge from a declared authored event to four reviewable "
        "handoffs."
    ),
    UiPage.MULTIOBJECTIVE_TRADEOFF: (
        "Pareto/constraint explorer showing the descriptive non-dominated frontier across "
        "compatible policy arms under declared metrics and hard constraints."
    ),
    UiPage.WORKSPACE_ACTIVATION: (
        "Preview-first, confirmation-gated local activation for a real TrafficTwin workspace."
    ),
}


#: One prefix for every collapsed technical-detail disclosure. Three grew
#: organically — "Advanced:", "Advanced/Evidence:" and "Technical detail" —
#: so the same affordance was labelled three ways and a reader had to learn
#: it more than once. The slash form also read as two destinations rather
#: than one kind of content.
ADVANCED_DISCLOSURE_PREFIX = "Advanced:"


REQUIRED_PROTOTYPE_NOTICE = (
    "Current prototype supports synthetic fixtures, imported run bundles, historical replay, and "
    "deterministic diagnostic hypotheses. Exact VEC execution is request-preflight-gated in its "
    "dedicated workbench. The opt-in Manchester Operations workflow supports private, controlled "
    "BODS bus-position and National Highways operational snapshots. Only the controlled "
    "synthetic preset can run in SUMO. Continuous city-road telemetry remains unavailable. "
    "Configured BODS polling runs every "
    "minute while the server is active. A configured "
    "local server refreshes the three National Highways operational layers every five minutes."
)

DIAGNOSTIC_NOTICE = (
    "These are deterministic, evidence-based diagnostic hypotheses. They are not proven root "
    "causes and should be verified through controlled follow-up experiments."
)


def recorded_samples(vehicles: int, incidents: int) -> str:
    """Describe only recorded evidence. Missing files cannot establish a zero count."""

    vehicle_text = (
        f"{vehicles} vehicle" + ("" if vehicles == 1 else "s") if vehicles else "no vehicle samples"
    )
    incident_text = (
        f"{incidents} incident" + ("" if incidents == 1 else "s")
        if incidents
        else "no incident records"
    )
    return f"{vehicle_text}, {incident_text}"
