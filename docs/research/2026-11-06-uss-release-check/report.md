# USS source/checkpoint acquisition attempt

Date: 2026-11-06. The user requested prioritizing USS and asked whether a
checkpoint exists. **Acquisition FAIL for the original policy implementation
and trained checkpoint; no inference or PuppyPi integration was possible.**
This is a scoped public-release finding, not proof that private weights do not exist.

## Actual work and evidence

The author [project website repository](https://github.com/AresCheah/uss-project-page)
was cloned to `.upstream/uss-project-page/`, pinned at
`4940a092419266650c7162c7919d1a64f979244b` (2026-10-05).
Its Git tree, README, package metadata, site content and original resource-button
component were inspected. The checkout contains a React/TypeScript/Vite website,
paper, figures and demo videos, not the USS policy implementation or weights.
`src/components/sections/HeroSection.tsx` renders a disabled span labeled
**Code soon**, rather than a link to a released inference repository.

Additional public checks, with raw responses preserved:

- Author GitHub owned-repository listing: six public repositories at check time;
  no separately identifiable USS policy repository in that listing.
- Project GitHub releases endpoint: zero releases/assets listed.
- Author's TrackVLA fork branch listing: one `main` branch; a TrackVLA fork is
  not itself a verified USS release.
- Inspected paper-associated HF account `Ares788`: profile reports zero models,
  and the public author-model query returns an empty list.
- GitHub repository query `USS embodied tracking`: zero results.
- Broad HF `USS` search: limited to 100 results; no author-verified policy release
  was established. Unrelated models sharing an acronym are not USS checkpoints.

Primary links: [author GitHub](https://github.com/AresCheah),
[project page](https://aresxie.top/uss-project-page/),
[paper listing](https://huggingface.co/papers/2606.25880).
Searches/listings may miss other organizations, names or nonpublic distributions.
They do not justify a universal claim that the authors have no checkpoint.

[Source inventory and query receipts](source-inventory.json) retain URLs,
timestamps, source revision and file/response hashes. Raw API/site responses and
the project tree are in ignored `runs/2026-11-06-uss-availability/`.

## Missing assets before execution

The required release must supply the actual policy inference source and license,
a compatible pretrained **single-view box and/or mask policy**, config and
preprocessing/coordinate/time conventions, plus the original runnable example.
One policy per prompt interface is described in the paper; do not assume one
checkpoint covers box and mask. Backbone PE/SAM weights alone do not contain
USS's learned fusion, memory and waypoint policy.

No valid USS adapter can yet be compared with the original implementation.
Installing a backbone, writing a guessed network, training a replacement or
generating waypoint fixtures would not fulfill the requested USS method.
Preserve the user's preference for USS; do not silently switch to LightNav.
If the authors provide a release/private access, record permissions/revisions,
acquire it and resume original-example validation before app integration.

No dependencies, weights, GPU job, API server, Docker container, paid inference,
robot command or app/APK deployment was started. Read-only network/clone jobs
finished; acquired source and evidence are preserved. No messages were sent to
the authors. Documentation remains unstaged/uncommitted at the user's request.
Required documentation verification: `make check`.
