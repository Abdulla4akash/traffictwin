# TrafficTwin documentation

[Start with a comparison](demo_quickstart.md) · [Browse examples](../examples/README.md) · [Open the full catalogue](reference-index.md)

TrafficTwin lets you compare two runs, inspect the inputs behind a change and trace a measurement back to the rows used to calculate it. Start with the synthetic workspace. Bring in your own evidence once the workflow is familiar.

## Learn the workflow

| I want to… | Start here | Next |
| --- | --- | --- |
| Open the app for the first time | [Install and start](demo_quickstart.md) | [Walk through the app](user_guide.md) |
| Explore without a server | [Python example](../examples/first_comparison.py) | [Offline HTML demonstration](deployment.md) |
| Create a variation | [What-If Studio](user_guide.md#what-if-studio) | [Synthetic model and assumptions](synthetic_data_model.md) |
| Compare runs from a simulator | [SUMO output adapter](integration/sumo_output_adapter.md) | [Controlled SUMO example](integration/sumo_controlled_execution.md) |
| Import files from another tool | [Data contract](data_contract.md) | [Validation and import](user_guide.md#bundle-import--validation) |
| Interpret results | [Metric catalogue](metrics_catalogue.md) | [Diagnostic rules](diagnostic_report_spec.md) |
| Reproduce or share results | [Report export](report_export.md) | [Research objects and citation](research_objects.md) |

## Reference

- [Worked commands](cli_reference.md), [command index](reference/generated/command_index.md) and [Python API](api_reference.md)
- [Workspace checks](doctor.md), [full demo](standalone_demo.md) and [reproducibility](reproducibility.md)
- [Real workspaces](v07_usage.md), [source boundaries](integration/manchester_operational_history.md) and [security and privacy](security_and_privacy.md)
- [Current architecture](architecture_current_release.md), [product design](traffictwin_product_design_v3.md) and [use cases](traffictwin_use_cases_v3.md)
- [Contribution guide](../CONTRIBUTING.md), [developer guide](developer_guide.md) and [release history](../CHANGELOG.md)

## Research and history

The starter examples are deterministic simulations. A Manchester workspace carries separate evidence and permissions. Bus positions describe buses, signal locations describe infrastructure, and strategic-road incidents cover only the relevant roads.

The [release record](quality/final_release_status_20260815.md) distinguishes software availability from scientific evidence. The E3 design has no research results. The [full catalogue](reference-index.md) includes specialist tools, decision records, evaluation material and archived drafts. [Earlier development handoffs](history/handoffs/README.md) preserve their original context.
