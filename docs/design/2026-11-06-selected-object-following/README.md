# Selected-object following proposal figures

These are **authored engineering diagrams of a proposed architecture**, not
screenshots, observed executions, measured timelines or model outputs.

Read the [complete proposal](../../57-selected-object-following-proposal.md).

- [Deployment and authority](architecture.png): phone, host and robot roles;
  the original-model/control path and independent Stop.
- [Lifecycle](lifecycle.png): zero-motion preparation, explicit authorization,
  validity checks and terminal stop/takeover behavior.
- [Timing](timing.png): different proposed producer/consumer clocks, latest-only
  work and the proposed 500 ms observation deadline. The drawn event positions
  are illustrative, not a measured latency distribution.

SVG versions preserve vector text. Regenerate with the existing development
environment (Matplotlib, no model/GPU/network required):

```bash
.venv-dev/bin/python docs/design/2026-11-06-selected-object-following/render_figures.py
```

[The source inspection record](source-inspection.json) hashes the additional
local files read for this proposal, records the original pins and links previous
acquisition/execution inventories. It does not assert new original-example,
adapter, model or robot execution. The rendering script's success is figure
generation only.
