# A–F qualification report — 2026-12-08

Qualified application source: `3ba9c56dcc79129a11fb87032a2ab94779f0863f`. Installed distribution version: `0.1.0.dev0`. The release documentation commits are docs-only descendants, not separately built wheels.

## Observed automated qualification

| Environment | Passed | Run |
|---|---:|---|
| Ubuntu 24.04 / 3.11 | 111/111 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932545/job/147656784080) |
| Ubuntu 24.04 / 3.12 | 111/111 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932545/job/147656783340) |
| Windows 2022 / 3.11 | 111/111 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932545/job/147656783980) |
| Windows 2022 / 3.12 | 111/111 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932545/job/147656783870) |
| Scoped development | 92/92 | [run](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932548) |

Total 536 passing test executions (not 536 distinct tests), zero observed failures or skips in final summaries. All four native installed-wheel jobs, eight benchmark jobs, graphical acquisition and scoped job succeeded (14/14 jobs). Earlier failures and repair history remain in Git history.

Native manifests, wheelhouse hashes and dependency inventories extracted from actual job logs are archived in [native manifests](evidence/F5-native-manifests.json). GitHub-reported archive digests and links appear in [artifact inventory](evidence/release-artifacts.json). Binary artifact bodies were not independently inspected or rehashed in this session; archive links are subject to Actions retention. Actual graphical capture succeeded; its [artifact](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/artifacts/16193653998) is linked, but image bodies have not been independently visually reviewed or embedded in this repository.

## Measured benchmark evidence

| Workload | Three wall-time samples (s) | Median (s) | Evidence |
|---|---:|---:|---|
| import | 11.104, 10.478, 10.396 | 10.478 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656784060) |
| kernel_start | 0.759, 0.952, 0.950 | 0.950 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656783861) |
| small_cells | 11.064, 10.383, 10.980 | 10.980 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656784034) |
| output_projection | 0.654, 0.621, 0.671 | 0.654 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656783935) |
| scientific | 1.530, 1.486, 1.479 | 1.486 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656783988) |
| save_diff | 3.830, 3.740, 3.633 | 3.740 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656784267) |
| export_replay | 37.044, 36.440, 35.726 | 36.440 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656784117) |
| recovery | 10.381, 11.425, 10.522 | 10.522 | [job](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/job/147656783968) |

[Exact wall-time samples](evidence/F4-benchmark-timings.json) are preserved; full benchmark JSON, parity records and memory observations are available in the linked CI artifacts/logs. One correctness warm-up and three measured repetitions per workload; CPU/thread data, service-process Python allocation and RSS snapshots (not total peak RSS). The 18-notebook export/replay workload recorded 36 fresh executions and 18 verified bundles per sample. No general performance superiority claim is made. Export/replay Python peak allocation was approximately 1.08 GB; this is a measured limitation worth future optimization, not a peak RSS claim.

## Scope and disposition

A1–F5 implementation packages are present. Automated qualification is green; the individual criterion-level closure register is not fully audited, so no blanket 30/30 VERIFIED claim is made. F4 graphical embedding/visual review and F5 full independent criterion reconciliation remain open documentation/evidence limitations. No claim of OS-wide network isolation or arbitrary Python sandboxing. G–L remain OPEN, unchanged.

User authorized integration of the green A–F candidate into main. This commit records evidence, not a version change or public release/tag.
