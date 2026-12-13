# Standalone TrafficTwin Example

This exercise uses the full 62-scenario synthetic library. Start in the repository root with a new `.demo` directory. For the smaller eight-scenario workspace, see the [first comparison](../../docs/demo_quickstart.md).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
traffictwin demo initialise .demo
traffictwin demo status .demo
traffictwin compare .demo/bundles/baseline .demo/bundles/stressed_demand
traffictwin diagnose bundle .demo/bundles/under_offloading
traffictwin provenance metric .demo/bundles/baseline task.completion.rate
traffictwin report full .demo/bundles/stressed_demand \
  --comparison-baseline .demo/bundles/baseline \
  --output .demo/reports/full-custom.html
traffictwin demo launch .demo
```

All generated outputs are synthetic software demonstration artifacts.
