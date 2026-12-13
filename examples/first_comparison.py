"""Compare two synthetic presets with the public Python API. No server or registry needed."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from traffictwin.ingestion.bundle import validate_bundle
from traffictwin.metrics.comparison import compare_metric_collections
from traffictwin.metrics.engine import compute_metrics_for_bundle
from traffictwin.synthetic.bundles import write_synthetic_bundle
from traffictwin.synthetic.scenarios import preset_config


def main() -> None:
    with TemporaryDirectory(prefix="traffictwin-") as folder:
        runs = []
        for name in ("baseline", "stressed_demand"):
            path = write_synthetic_bundle(preset_config(name), Path(folder) / name)
            bundle = validate_bundle(path)
            if not bundle.report.may_import:
                raise ValueError(f"Cannot analyse {name}. Check the validation report.")
            runs.append(compute_metrics_for_bundle(bundle))

        comparison = compare_metric_collections(*runs)
        print("Synthetic example · baseline → stressed demand")
        for run in runs:
            metrics = run.by_key()
            done = metrics["task.completed.count"].value
            total = metrics["task.generated.count"].value
            print(f"{run.run_id}: {done} of {total} tasks completed")

        for result in comparison.comparable_metrics:
            if result.metric_key == "task.completion.rate" and result.absolute_delta is not None:
                print(f"Change in completion: {result.absolute_delta * 100:+.2f} percentage points")
                break
        else:
            print("Task completion change is unavailable.")


if __name__ == "__main__":
    main()
