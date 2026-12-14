# Mapping and operator experiments

| Question | Evidence | Limits |
| --- | --- | --- |
| How did the GPU phases and browser probes behave? | [Phase report](phases/report.json), [UI report](phases/live_ui_e2e_report.json), [last render](phases/phase4_multiagent_render.jpg) | Separate phase and UI probes. The original UI script selects a mock device. These are not physical trials. |
| Can I inspect the operator tests? | [Scenarios](../../../85-world-model-test-scenarios-and-execution.md), [A–C results](operator/report_abc.json), [D–F results](operator/report_def.json), [rejected placement](operator/s_c4_rejected.png) | Gazebo. The two historical Chromium scripts now read the session code from the environment. |
| What happened under network impairments? | [67 trial summaries](walking/gazebo-metrics.json), [conditions and failures](../../../86-physical-world-mapping.md) | 50 passes and 17 failures across revisions. These are scalar observations from Gazebo. Raw private exports remain outside Git. |
| Did profile changes persist? | [First](profiles/g1.json), [second](profiles/g2.json) and [third](profiles/g3.json) reports, [settings contract](../../../87-exploration-settings.md) | Setting persistence does not establish autonomous room coverage. |

The [source manifest](manifest.json) records paths, hashes and export changes.
The phase listings document old machine-specific actions including a worker
restart. Use the [current test guide](../../../../tests/acceptance/world_model/README.md)
for new experiments. No historical script runs on import into the project.
