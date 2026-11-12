# Target prompts and temporal history: evidence record

Date: **2026-11-07**. User requested a deeper check of whether MiniCPM/VLX accept
box/mask targets and an explanation of history. The user also explicitly required
preserving `image*.png` and their existing `.gitignore` rule.

Deliverable: [document 62](../../62-target-prompts-and-history-audit.md), current
comparison/assessment corrections and an authored PNG/SVG history schematic.
**No model loading/inference, app change, deployment or robot motion.**

## Original-source evidence

The [inventory](source-inventory.json) records pinned repositories, actual
checkpoint custom-source hashes, original-file acquisition and AST signatures:

- MiniCPM source `f666593066641d2c0cef06bc17bfb1e954547674`; checkpoint custom
  code `80d32d0b091c3b340a1e4a6c78d441e8af19590e` acquired in the earlier
  same-day inspection. Original server and evaluation policy both condition on
  RGB/text, with no target-region field entering model sequence construction.
- VLX source `1818ba22e2c8e472653b60fa57eaea9bd14743c5`; checkpoint custom
  code `c4a5b311200a0ceafb7b2061e8ae33705ab0bce7`. Inspected request schema,
  runtime, actual HF `forward`, prefix builder, config and evaluation agent.
- Three additional original source files were materialized from those pinned
  Git trees into ignored `runs/2026-11-07-target-interface-history/`. No guessed
  implementation, checkpoint or API was substituted.

The scoped conclusion is now **native spatial target prompt unsupported in
these inspected released paths**, rather than merely an uninvestigated API.
No categorical claim about every private/future checkpoint or possible trained
architecture modification is made.

## Limited executed diagnostic

The exact original VLX `QueryBody` class was extracted using AST and compiled
alone with host Pydantic 2.14.2. No server, Torch, encoder or policy module was
imported. A diagnostic payload with `id/image/instruction/box/mask` retained only
`id/image/instruction`. `box_retained=False` and `mask_retained=False` are in the
raw schema record. No image was decoded and no HTTP/model request was executed.

This demonstrates schema-level discarding on the stated host dependency version,
not model behavior, a full upstream environment qualification or recognition
quality. The actual model call graph independently establishes the absence of
native region-target conditioning. Missing keyword/key names alone would not
have been sufficient without tracing the consumed model inputs.

MiniCPM's `valid_mask` only weights trajectory loss in the labeled training
branch. VLX's `history_valid_mask` masks absent temporal slots, while token
attention masks and the output-mode `use_indicator` flag have different roles.
None of these is a spatial target segmentation prompt.

## History explanation and illustration

Source inspection confirms MiniCPM appends current coarse features before
prediction and repeats the first feature at startup. VLX uses past-only history,
zero/validity masking and appends after a successful finite prediction. Document
62 shows exact 31-slot examples at sources 0/1/2/31, temporal-slot versus elapsed
time semantics and why history is not an inference backlog.

The Matplotlib CPU renderer in
[the figure directory](../../design/2026-11-07-target-history/render_history_windows.py)
created `history-windows.png`/`.svg`. They are **authored interpretations**, not
real frame features, tracker outputs or execution screenshots. Visual inspection
checked text/layout. No user images are inputs to that renderer.

## User-file preservation and scope

All nine existing root `image*.png` files were fingerprinted in an ignored
artifact before this work's edits. `git check-ignore -v` identifies the user's
existing rule at `.gitignore:70` for all nine. The assistant did not modify
`.gitignore`, move/overwrite/delete those images or run a cleanup command.
Final hash/presence/ignore checks are required before reporting preservation.
No original image content or individual original-image hashes are added to
public documentation; the private fingerprint list stays under ignored `runs/`.

The source-based unsupported-interface finding does not qualify language-follow
quality or implement the missing selected-mask feature. App/runtime/Stop guards,
Library and method acceptance remain unchanged. No paid API, GPU allocation,
model dependency installation, source algorithm patch or training occurred.
Documentation and the pre-existing user ignore edit remain uncommitted.

Validation: `make check`, direct source/artifact hashes and final user-file
preservation checks. No model/hardware performance result is claimed.

Completed: `make check` passed; direct checks passed all 10 artifact hashes,
original source revisions and selected code hashes, and new-file whitespace.
All nine original screenshots remain present, byte-identical and ignored.
The user's `.gitignore` bytes are unchanged by this work. These are source,
schema, documentation and preservation checks, not model-inference acceptance.
