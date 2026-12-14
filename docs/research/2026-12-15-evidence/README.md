# Experiment archive

Read the [four-page PDF](../2026-12-15-room-navigation-study/brief.pdf)
or the [full study](../2026-12-15-room-navigation-study/report.md).
To follow the original failed command, compare the
[Gazebo image](room/mission/forward/inputs/01.jpg) and
[instruction and ten predicted poses](room/mission/forward/inputs/01.json)
with the [mission result](room/mission/forward/result.json) and
[body samples](room/mission/forward/poses.jsonl).
The [original report](../2026-12-15-room-signal/report.md) explains where
the command was rejected. Predicted motion alone cannot demonstrate movement.

## What is in Git

| Collection | Files | Contents |
| --- | ---: | --- |
| [Room exploration](room/README.md) | 631 | Scenario plans, policy inputs, replies, controller comparisons, grids and measurements |
| [Navigation policies](policies/README.md) | 98 | Query sets, diagnostics, decoding comparisons and historical scripts |
| [Mapping](mapping/README.md) | 40 | Operator checks, profile changes and 67 Gazebo trial summaries, including 17 failures |
| [Acceptance](acceptance/README.md) | 138 | Evidence previously linked from reports through machine-local paths |
| [Earlier studies](studies/README.md) | 181 | SDK, geometry, tracking, memory and navigation probes and source receipts |

The 1,088 files above take 40,817,674 bytes before Git compression. The
[index](index.json) records checksums for each manifest, related reports and
the [source inventory](sources/README.md). The inventory identifies 81
upstream checkout snapshots and 30 downloaded document copies. Those are
source records, separate from the 1,088 files. Some snapshots share a revision.

Each collection's `manifest.json` records the local source, size and SHA-256
alongside the published file. After decompression, 1,073 files match their
originals byte for byte. Fifteen exports document changes such as removal of
pairing data, extraction of measurements or replacement of local paths.
Keep the originals for audits. Full recordings, credentials, dependencies,
model weights and upstream working trees remain local.

## Verify a checkout

Run from the repository root using Python 3.10 or later. The first command
uses only tracked files and the standard library. The second also requires
the original run files and downloaded documents.

```sh
python3 -m scripts.experiments.evidence.verify
python3 -m scripts.experiments.evidence.verify --sources
```

In a Git checkout, `make check` also passes `--check-index` so a newly
ignored directory or an unstaged new export cannot silently disappear from
the next checkout. The standalone command works on a source archive too.

The offline check compares stored bytes, decoded content and the published
report. It matches 81 jobs to their input JPEGs and outputs, checks 1,400
WebSocket replies including 146 non-empty requests on 26 distinct images,
and checks ten maps under two scale settings. The second command additionally
verifies the 128 planned history images in the original camera directory.
Both compare the saved forward prediction
with its recorded replay. See the [room guide](room/README.md) for paths.

These checks establish consistency of historical records. They do not run
inference, certify model quality, establish room coverage or test a physical
robot. Use the [experiment entry points](../../../scripts/experiments/README.md)
and [mapping scenarios](../../../tests/acceptance/world_model/README.md) for new runs.
