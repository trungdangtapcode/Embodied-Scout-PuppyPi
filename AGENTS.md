# PuppyPi repository instructions

## Start work in this checkout

- Run `git rev-parse --show-toplevel` first. Confirm the standalone PuppyPi
  checkout, branch, HEAD and working tree. Keep local work, existing credentials,
  personal `image*.png` screenshots, device backups and other users' processes
  intact. A forwarded SSH port can lead to a different host in the next session.
  Check the host identity, account and target directory before deploying.
- Communicate with the owner in Vietnamese. Keep source, commit messages,
  technical documentation and default UI copy in English. Use plain language
  to explain the observed failure, what changed, the tested environment and
  what remains open. Reply to status questions promptly while work continues.
- Read the latest relevant [handoff](docs/handoffs/), current project status,
  roadmap, feature contract and mandatory reviews listed below. Read the
  [additional project rules](docs/agent-rules.md) before working on a feature
  or reporting results. They are part of these instructions. They cover
  reporting, architecture, perception, robot execution, latency, telemetry,
  Android and calibration. Check for more specific instructions in the target
  directory. Treat a prior handoff as history and confirm current conditions.
- Carry authorized work through implementation, verification and cleanup. Resolve
  routine reversible choices independently. If a prerequisite fails, keep the
  failure evidence and investigate its cause. Continue independent work. Ask
  for the missing decision when it changes the agreed method, scope, cost,
  publication, physical actuation or ownership of persistent data.

## How we evaluate a change

1. Write the scenario and acceptance measurements before implementation.
   Name the real entry point, runtime, inputs, expected observations and failure
   conditions. Separate measured results from estimates and planned work.
2. Reproduce the issue through the supported path. For a user journey, start
   the actual service and use Playwright Chromium to perform the user's actions.
   Check visible results, server responses and persisted state. In Gazebo, check
   body or sensor measurements as well as command acceptance. Keep browser
   fixtures, simulation, physical hardware and model-quality claims separate.
3. Exercise the relevant failures and transitions. Examples include jitter,
   low FPS, lost updates, interruption, Stop, restart, switching robots or
   features, and returning to the previous session. Preserve counterexamples.
   Investigate bad outcomes and rerun the failing scenario after a fix.
4. Put reusable scenarios under the feature's test directory. Use small modules
   with explicit responsibilities. Reuse existing Compose profiles and services.
   Check GPU load and user authorization before running models. Keep new builds
   and ordinary verification CPU-only when the task does not require inference.
   Stop only resources owned by the current run. Check for remaining processes,
   listeners and containers before reporting cleanup.
5. Preserve the original input, exact query, history, model revision, raw reply,
   units and transformation to a proposed action. Record the accepted command
   and measured effect separately. Give counts and evidence paths for passing,
   failed, skipped and unverified cases. A restored archive is historical data.

## Moving between machines

- Recreate development dependencies from the lockfiles in `.venv-dev/`.
  Existing Python environments can contain absolute paths to another host.
  Use `make app-setup` for the web workspace and `make hooks` in a new clone.
- Read the [experiment archive](docs/research/2026-12-15-evidence/README.md).
  Run `python3 -m scripts.experiments.evidence.verify --check-index` after cloning.
  Add `--sources` only when the matching original data is present. Report which
  check ran. Preserve failed runs, inputs and logs when reclaiming space.
- The main GitHub repository is public. Keep reviewed evidence with its
  provenance there. Store raw experiment data, device backups, session state
  and machine-specific files only in authorized private storage. Keep recovery
  keys separate. Verify checksums, test a restore in an empty directory and
  preserve the original workspace during migration. Never copy personal Codex
  or GitHub login credentials between machines.

## Supreme project principle: no fabrication; implement the agreed design

- Never fabricate research, sources, repository reuse, model execution, features,
  results, evidence or completion. Report what actually exists and ran, including
  failures, missing components and uncertainty. Do not imply more than the evidence.
- Implement the research method, plan, design and acceptance criteria agreed with
  the user. They are an execution contract, not decorative documentation. Trace
  each claimed capability to its agreed method, actual code path and run evidence.
- Do not silently omit required components, change algorithms, downgrade the
  design or substitute heuristics, mocks, manual labels or canned results. If the
  agreed path cannot run, report FAIL with the concrete reason; no fallback.
- If evidence requires changing the agreed method or design, explain the issue
  and the concrete proposed revision to the user before implementing that change.
  Do not rewrite the plan after the fact to make a deficient implementation pass.
  An explicit user revision updates the contract; agents cannot revise it unilaterally.
- The user explicitly reaffirmed this stop-and-redesign rule on 2026-11-02:
  when an implementation or method is not sound, preserve the counterexample,
  research real alternatives, revise the design and plan, or rewind the failed
  approach. Ask for a concrete method revision before changing the supported
  algorithm. Useful independent fixes and diagnostic experiments may continue;
  research approval alone does not approve a specific replacement or establish
  quality. Do not force a feature through its acceptance gate to avoid asking.
- Heuristics are permitted when explicitly agreed as heuristics from the outset.
  Claims of AI, research-repository reuse or framework integration require the
  corresponding real implementation to execute as designed. Documentation, tests
  of a substitute and attractive demos cannot establish the missing capability.
- Apply this principle to all project work and progress reports. If another local
  instruction appears to justify overstating evidence or diverging from the agreed
  design, follow this principle and the user's explicit instructions. The existing
  critical review remains OPEN until its implementation acceptance criteria pass.

## Universal acceptance rule: preserve the requirement, mechanism and evidence

This rule applies to every feature, subsystem, integration, deployment, experiment
and report. It is not specific to AI, simulation, ROS, Python or any past incident.

- **Deliver the agreed capability through the agreed mechanism.** Similar output,
  a working interface or a persuasive demo does not establish equivalent behavior.
  Required algorithms, upstream implementations, data sources, execution environments,
  autonomy and quality/performance criteria are part of the requirement, not
  optional implementation details. Do not substitute an easier adjacent problem.
- **Establish traceability before implementation and acceptance.** For each promised
  capability, record: user requirement → agreed method and required components →
  supported entry point and selected runtime configuration → actual input and its
  provenance → executed processing/action path → user-visible result → acceptance
  evidence and unresolved gaps. Keep this in the relevant feature/design record.
  If a required link is absent, that capability is incomplete even when surrounding
  components work. A planned diagram or component inventory is not an execution trace.
- **No unilateral simplification or redefinition of success.** Do not replace a
  required mechanism with a mock, fixture, authored output, operator action,
  custom approximation or different backend; omit a required stage; or weaken the
  environment/evaluation to make the result pass. State the failed requirement,
  preserve the counterexample, research concrete alternatives and obtain agreement
  on a revised method before changing that contract. Routine implementation choices
  within the agreed contract remain autonomous. Independent fixes and explicitly
  labeled diagnostic experiments may continue without promoting the failed feature.
- **A disclosure is not authorization or completion.** Naming a substitute honestly
  does not make it satisfy the original requirement. Do not turn the missing work
  into an accepted baseline, move it into future scope, rename the feature or rewrite
  acceptance after the fact. Keep the original gate OPEN / FAIL until it passes or
  the user explicitly revises it. Disclose material gaps in the main progress result
  when discovered, before claiming delivery; never wait for the user to ask how it works.
- **Audit the supported execution path against requirements, not just individual
  components.** Verify which backend, processes, original implementations and data
  sources actually execute under the user-facing command/configuration. A dependency,
  asset, adapter, citation or successful separate example does not prove integration.
  For required components, exercise appropriate fault injection/removal and verify
  that the dependent capability fails explicitly instead of retaining fabricated
  success or selecting a substitute. Preserve independent stop/error handling.
- **Keep evidence dimensions separate.** Record method fidelity, end-to-end software
  execution, functional correctness, evaluated quality/performance and tested
  environment separately. Component tests cannot establish the full workflow;
  synthetic evidence cannot establish physical performance; benchmarks of a
  substitute cannot qualify the required implementation. Unrun gates stay unverified;
  required failed or unverified gates prevent an overall completion claim.
- **Normal code is not the violation.** Configuration constants, deterministic
  algorithms and explicitly scoped test fixtures are legitimate when consistent
  with the agreed design. The violation is replacing a required mechanism or
  evidence source and treating the replacement as delivery of that requirement.
  Do not generalize this rule into a ban on ordinary project-owned glue or code.

The [original capability-integrity incident](docs/review/2026-10-31-fatal-critical-lethal-capability-integrity.md)
and [later simulation-path audit failure](docs/review/2026-11-01-code-integrity-audit.md#2026-11-02-simulation-path-acceptance-failure)
are examples of this same general failure, not the boundaries of this rule.

## Mandatory SWE and systems-design discipline

- Think through the whole system before implementation: workloads, producer and
  consumer rates, service-time distributions, concurrency, ownership, time,
  failure propagation, overload, restart and resource bounds. A component running
  successfully does not establish a viable application architecture.
- Define invariants and acceptance measurements before coding. Every asynchronous
  boundary must state its capacity, admission/backpressure policy, replacement or
  loss semantics, deadline, cancellation and observability. A bounded FIFO alone
  does not bound evidence age or guarantee real-time responsiveness.
- Live perception prioritizes freshness with explicit, measured temporal limits.
  Use a latest-value mailbox/coalescing policy when older unprocessed frames are
  disposable; count replacements. Lossless ordered replay/archive is a separate
  workload. Never let a live worker accumulate a replay backlog by default.
- Preserve source identity across admission, queue eviction, claim, publication
  and cleanup. A disposable queue row's absence does not prove an input was never
  accepted. Repeated reads of one source must not mint model work when receipt-
  derived timestamps jitter. Keep identity/fingerprint state outside disposable
  rows, count exact repeats, and fail on conflicting same-ID evidence. Exercise
  repeats while pending, in flight, completed and after reopening storage.
  [The actual GPU app incident](docs/53-tracking-source-identity-fix.md) is a
  regression case; faster hardware exposed the defect and did not repair it.
- Temporal models require an explicit initialization and frame-sampling contract.
  Preserve the approved anchor/mask, monotonic inputs and measured timestamp gaps.
  Do not skip across unvalidated gaps, reuse an old mask on a new image, or claim
  unchanged tracking accuracy after changing sampling. Fail explicitly when the
  contract cannot be maintained; lowering FPS is not passing a higher-FPS gate.
- Use clean architecture with concrete responsibilities and dependency direction:
  domain scheduling/lifecycle rules, application orchestration, upstream model
  adapters, storage/transport adapters and presentation. Reuse existing interfaces;
  introduce patterns only for an actual ownership or change boundary. Avoid giant
  methods, duplicated lifecycle SQL, speculative frameworks and pattern-name-only
  abstractions. Keep inference, persistence and UI/control lifecycles distinct.
- Exercise sustained overload, slow consumers, disconnect/restart, cancellation
  races and bounded resources. Measure queue depth, replacements, temporal gaps,
  source age, processing time, delivered rate and latency over time; averaging a
  short run can conceal growing backlog. Distinguish scheduler stability, model
  quality, throughput and physical evidence.
- UI acceptance must cover the supported workspaces, tasks and transitions,
  including pending/error/offline states, overlays, focus, Back, keyboard and
  background/return. A passing Drive view does not qualify Room/Observe/Inspect.
  Root scroll-height clamps do not establish that child content/actions fit;
  inspect actual rectangles, scroll ownership and contained image pixels.
  Preserve agreed whole-frame/target-size criteria instead of hiding overflow.
- A presentation filter must preserve an in-flight action for the same target
  and its diagnostic. When the host inventory withdraws a Start or Stop
  action during an operation, retain the disabled pending control until that
  operation settles. Keep its target identity and test with a real request
  across filtering and a fresh inventory read during the transition.
- Keep native shell navigation, web route/overlay state and motion authority
  separate. An intentional old Back/background policy may need a reviewed UX
  revision; do not call it an implementation error or change it silently.
  Restore only validated non-motion context, never old leases or held commands.
- Express resource capacity as an operational time budget using measured input
  byte/work rates. A finite queue/quota and explicit failure do not establish a
  usable session duration. When live operation and recording are separate agreed
  workloads, recorder failure must not silently turn current monitoring into
  historical playback. Keep current data age, recording health and evidence gaps
  distinct; never delete evidence or change an agreed retention policy to conceal
  the failure. See the actual native archive failure in document 45.
- Remember the 2026-11-02 failure: an ordered inference spool accumulated stale
  frames until TRACKING_CATCHUP_EXCEEDED. This was a live scheduling design defect,
  not merely insufficient hardware and not an accuracy metric. A safety cutoff
  prevents further processing but does not repair the overload design. Preserve
  the original failed run and trace revisions to new execution evidence.
- **Prove the whole real-time lifecycle, not only steady state.** Initialization,
  operator confirmation, warmup, handoff, restart and recovery must obey explicit
  age/work bounds too. A latest-only live queue is not a viable design if entering
  it requires catching an advancing historical backlog without demonstrated
  service-rate margin. Do not assume faster hardware will repair that dependency.
- Separate model service time, output cadence, source-time progress and displayed
  evidence age. Derive/measure whether lag shrinks during every transitional phase;
  bounded memory and a timeout only contain failure, not establish responsiveness.
  Test realistic arrival jitter, slow consumers and user confirmation delays before
  claiming the system can start or recover. Never silently turn live work into replay.
- Analyze interacting clocks and rate gates, not just their nominal frequencies.
  A producer-side elapsed-time filter can discard the newest usable input just
  before a consumer deadline. For disposable live inputs, retain the latest value
  and rate-limit the consuming work; include I/O in the period and skip missed
  opportunities without catch-up bursts. Test boundary jitter and slow writes.
- Treat camera connectivity, recording health and motion readiness as independent
  states. Show a latched backend fault and its original timestamp/remedy before
  any Arm attempt; a disabled button must not hide the only available explanation.
  Never prescribe waiting for new images or rearming as recovery for a permanent
  controller fault. See the [live-camera/control-fault case](docs/review/2026-11-05-latched-gazebo-control-fault.md).
- Budget library worker pools explicitly under container CPU quotas and measure
  throttled periods as well as average CPU usage. Thread counts or later resource
  snapshots alone do not prove the cause of an earlier deadline miss. Validate
  sustained idle monitoring and later Arm, not only a short startup motion probe;
  preserve fail-closed deadlines and distinguish mitigation from proven causality.
- Preserve exact temporal-model initialization evidence. A direct handoff, sparse
  sampling, changed memory cadence or a new gap envelope must be explicit, versioned
  and evaluated separately. Experimental implementation is not a quality certificate.
  Keep Stop independent and fail on unsupported transitions; never repair perceived
  latency by placing an old result on a newer input or auto-selecting another target.
- The 2026-11-03 startup audit is a regression case for this general rule. The user
  authorized implementing its direct anchor-to-latest experimental profile; preserve
  v2 history and its failed 5 FPS gate. See
  [the audit and method revision](docs/35-tracking-bootstrap-audit-and-proposal.md)
  and [actual v3 execution](docs/research/2026-11-03-tracking-handoff/report.md).
  V3 reached live in all three CPU/Gazebo attempts but still failed the unchanged
  steady gap gate; the explicit 4-second initial experiment is not quality-qualified.
- Treat an image and its derived annotations as one atomic presentation record.
  Keep the last complete pair until its replacement decodes and composes; never
  remount/hide the entire viewport on every result or place old annotations on
  new pixels. Bound active decode, replaceable pending metadata, URLs and paint
  callbacks; Stop/reset must reject late commits before paint. Source IDs and
  increasing evidence age belong to the painted pair, including loading/error
  periods. Test delayed/missing assets, identical mask bytes and terminal states.
  [The presentation repair and actual scope](docs/54-tracking-presentation-repair.md)
  are separate from model fidelity, quality, cadence and physical-phone acceptance.
- Browser camera transport must coalesce pending metadata without cancelling an
  active image transfer on every newer frame. Keep a displayed object URL alive
  until its replacement decodes, and gate Arm on actual decoded image readiness.
  Displayed frame IDs/age must refer to the painted image, not newer metadata.
  Test with image service time exceeding the metadata period. See the
  [phone transport incident and measurement](docs/research/2026-11-02-phone-tunnel/report.md).
  Report remote-only latency separately from AI, ROS and physical-phone stages;
  browser emulation through a tunnel is not a hardware measurement.

## Scope and priorities

- This is the standalone PuppyPi repository rooted at this directory. Check
  `git rev-parse --show-toplevel` before Git operations; do not edit or commit
  the surrounding ECUS project as part of PuppyPi work.
- Use the [project structure map](docs/project-structure.md) when adding or
  moving code. Keep feature-owned files, framework adapters and shared
  contracts in their existing ownership boundaries.
- Read `docs/00-project-status.md`, `docs/06-feature-roadmap.md`, and the relevant
  research track before changing behavior. Prioritize working application
  features with observable acceptance criteria and reusable research components.
- Read the mandatory [FATAL / CRITICAL / LETHAL review](docs/review/2026-10-31-fatal-critical-lethal-capability-integrity.md)
  before implementation, capability claims, demos, progress reports, or handoffs.
  This incident is OPEN; documentation changes do not resolve its implementation gaps.
- Share perception, evidence, task state, and motion execution across Memory
  Scout, Look-or-Ask, Inspect and Explain, Body-aware Active Vision, and Phone Observer.
- Use English throughout the codebase: identifiers, comments, tests, logs,
  commit messages, technical documents, and default product UI copy.
- Default the UI to English regardless of browser language. Vietnamese is an
  optional, explicitly selected localization; keep its translations in dedicated
  locale resources with English keys, never inline in application logic.
- Communicate with this user in Vietnamese. Vietnamese chat does not imply
  Vietnamese UI, source code, fixtures, or technical documentation. Preserve
  user-entered names and historical evidence in their original language.

## Mandatory foundation: real research, repositories and frameworks

### Mandatory workflow: fetch, clone, inspect, execute, integrate directly

- Fetch the actual research materials and clone the actual author/source
  repositories into workspace artifacts before implementing a research method.
  Keep pinned source checkouts under ignored `.upstream/` and fetched papers,
  documentation, examples and inspection records under ignored
  `runs/<research-task>/`. Record source URLs, revisions, licenses, file hashes
  and local paths. Search snippets, remembered APIs, remote browsing alone or
  a bibliography do not satisfy this material/source acquisition requirement.
- Read the local source, configuration, preprocessing, inference/scoring,
  postprocessing and original examples for the complete relevant method. Trace
  the actual entry points and input/output assumptions before writing adapters.
  Do not infer implementation details from a paper description or model name.
- Apply the fetched implementation directly in the supported execution path:
  import/call its original components, invoke its original entry points, or
  vendor the required source with attribution and license intact. Do not merely
  read the paper/code and independently rewrite the algorithm in project Python.
  That introduces implementation drift and hallucinated behavior and does not
  fulfill this project's requirement for upstream implementation reuse.
- Reusing a backbone or matcher does not authorize inventing the rest of a
  claimed research pipeline. Preserve the relevant upstream method through its
  decision stage. Any new identity verdict, scoring, aggregation or verification
  rule is a custom algorithm requiring explicit design disclosure and approval;
  it cannot inherit the paper's validity from the models it calls.
- Project-owned glue may handle records, transport, lifecycle, configuration,
  storage and UI. Necessary upstream changes must be minimal, recorded as
  reviewable patches against the pinned checkout, and justified with comparison
  evidence. Explain and obtain approval for algorithmic changes before applying
  them; do not silently alter preprocessing, scoring or decision semantics.
- Run the genuine upstream example, then exercise the same implementation
  through the project adapter. Retain commands, source/patch identities, real
  inputs and outputs, and failures in the workspace artifacts. Compare upstream
  and adapted behavior on paired inputs before claiming equivalent integration.
- If source/material acquisition, licensing, dependencies, weights or execution
  prevent this workflow, report the concrete blocked component as FAIL. Do not
  replace missing source with guessed APIs, a self-authored approximation,
  canned outputs or a fallback. Propose a researched design revision instead.

- Base technical solutions on verifiable research, actual source repositories
  and established frameworks. For perception, tracking, navigation, memory and
  control, inspect and reuse relevant existing implementations instead of
  inventing a substitute and attaching a paper's name to it.
- Stand on the shoulders of existing research: start from released, suitable
  implementations and pretrained checkpoints where the selected method requires
  learned models. Do not make training a tracking or world model from scratch
  the default PuppyPi implementation strategy. Python scripts should orchestrate
  genuine components, adapters and evaluation, not pretend to replace them.
- A short custom script, motion extrapolation, handcrafted matching, a database
  or scripted animation is not evidence of a trained tracker or learned world
  model. Name the actual algorithm and representation. Distinguish object
  tracking, observation memory, geometric mapping and predictive world modeling;
  do not claim one establishes the others.
- Any proposed fine-tuning or training must specify the actual upstream training
  implementation, starting checkpoint, licensed dataset and splits, objective,
  compute budget, evaluation and reproducible training evidence. Merely writing
  a training loop or producing a checkpoint does not establish model quality or
  satisfy the requested research integration. Prefer validated reuse and measured
  adaptation to unsupported claims of building a new model.
- Verify primary papers, author/project repositories and official framework
  documentation before selecting a solution. Check the actual source and entry
  points, released components/checkpoints, license, version, dependencies, input
  assumptions and fit to PuppyPi. Never invent sources, APIs, releases or results.
- Record what is actually reused: paper/source URL, repository revision or
  framework version, component, local adapter, execution command and observed
  result. A bibliography, candidate list, installed package or unused import is
  not implementation reuse or evidence that a feature works.
- Use the selected upstream implementation/framework in the supported execution
  path. Project-owned code should connect, configure and extend verified
  components; document any necessary custom algorithm and its limitations before
  presenting it as the chosen solution. A declared heuristic remains allowed,
  but cannot fulfill a claim of model inference or paper-repository integration.
- Exercise the genuine upstream example and the project integration before
  claiming success. Missing code, incompatible inputs, unavailable weights or
  execution failures must be reported as FAIL for the affected capability, with
  no hardcoded or fallback substitute. Keep source availability, installation,
  successful execution and evaluated quality as separate evidence states.

## Verification and commits

- Use `make setup` and the isolated `.venv-dev/`; preserve an existing `.venv/`.
- Prefix direct `uv` project commands with `UV_PROJECT_ENVIRONMENT=.venv-dev`;
  Make's exported setting does not persist into later shell commands.
- Run `make check`, `make test`, and `make build` for code/dependency/workflow
  changes. Documentation-only changes require `make check`. State any unrun
  relevant hardware or optional GPU checks honestly.
- For mobile UI changes, also run `make app-build` and `make app-test`; inspect
  desktop and phone screenshots. Browser tests must use the disposable synthetic
  server. Never cache camera/evidence API responses or queue motion offline.
- Default tests must not download models, call paid APIs, require ROS/GPU, or
  actuate hardware. Add regression tests for meaningful behavior and failure
  handling; do not add tests that merely mirror trivial implementation details.
- Use the commit format and scopes in `CONTRIBUTING.md`; enable `make hooks`.
  Commit coherent, reviewable slices with their tests and relevant documentation.
- Stage explicit paths and inspect the staged diff. Use `docs(...)` for a plan;
  use `feat(...)` for implemented behavior. Do not pad history with empty commits.
- Preserve others' changes. Do not amend, rebase, force-push, publish, or configure
  a remote unless the task authorizes it. Repository initialization alone is local.
- For substantial work, write `docs/handoffs/YYYY-MM-DD-handoff.md` with completed
  work, evidence, unresolved constraints, and the next concrete implementation step.
