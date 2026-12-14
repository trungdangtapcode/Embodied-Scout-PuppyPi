# SDK/URDF geometry root-cause research — before experiments

Scope: diagnose the unchanged 4.774 mm held-out maximum failure; no production
method/profile/threshold changes. CPU only, no physical robot or paid API.

1. Replay retained actual SDK inputs through original KDL FK for unchanged and
   previously fitted vendor geometry. Preserve per-pose, per-leg residuals,
   source hashes, joint/servo limits and extreme-pose cases.
2. Inspect official acquired docs, URDF assets, original driver polynomial and
   actual ARM SDK API/configuration. Do not infer the SDK's closed-linkage
   implementation from a generic quadruped paper. SDK API probes are diagnostics.
3. Capture original SDK raw servo angles on paired poses and measure whether
   converted angles, raw-pulse bounds, unreachable/saturated requests or frame/
   reference choices explain the residual. Any numerical inversion is explicitly
   a diagnostic using original components, not a proposed controller substitute.
4. Check relevance on original SDK gait outputs; keep the old grid/gate failure.
   Do not quietly remove extreme points or redefine the acceptance domain.
5. Report concrete cause evidence versus unresolved hypotheses, compare actual
   upstream alternatives and propose a versioned method with unchanged original
   gates before asking to replace the deployed mapping/model.

Resource bounds: one static SDK (2 CPU/768 MiB) and one KDL FK service (2 CPU/
512 MiB); at most 2000 pose evaluations in one request; explicit timeouts,
no background frame queues, UUID/task-owned cleanup. Old live containers remain.
