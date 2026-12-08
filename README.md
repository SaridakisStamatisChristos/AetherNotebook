# AetherNotebook

**Local scientific notebook workstation — CI-qualified A–F integration candidate**

AetherNotebook is a local-first, CPU-capable Python notebook workstation for editing, explicitly approved interactive execution, reproducible clean runs, revision history and portable evidence. It is independently installable. No other Aether repository, GPU, cloud service, Node.js or external notebook server is required.

## Architecture

```mermaid
flowchart LR
 E[Editor / CLI / SDK] --> S[Shared workspace service]
 S --> D[Versioned document + SQLite CAS]
 S --> A[Explicit approval]
 A --> K[Local Jupyter kernel]
 K --> O[Correlated immutable execution evidence]
 O --> R[Safe scientific rendering]
 D --> B[Portable evidence archive]
 O --> B
 B --> V[Integrity and fresh replay]
```

## Install and start

Python 3.11 or 3.12 on x86-64 Ubuntu or Windows.

```bash
python -m pip install ".[science]"
aethernotebook doctor --json
aethernotebook --project research serve
```

Select an editable example from the scientific gallery. Save exact source, explicitly approve the local interpreter and revision, and choose interactive or clean execution. For a clean run, freeze the parameters, declared inputs and interpreter first. Export notebook, Python, safe HTML or a portable evidence ZIP. See [installation and qualification](docs/INSTALL.md) and [master specification](docs/MASTER_HANDOFF_V1.md).

## Trust boundary

**Approved local Python is arbitrary code with your user's permissions. It is not sandboxed.** Imported notebooks, kernelspecs, HTML and active MIME content never authorize execution. Opening and verification are inert. Clean execution uses a fresh kernel, not an operating-system isolation boundary. See [security model](docs/SECURITY_AND_TRUST.md).

## Scientific gallery and evidence

18 editable, executable reference notebooks are included. Scientific references are checked against actual kernel results and independent nbclient fixtures. All four native installed-wheel suites passed, as did eight measured benchmark workloads and actual graphical acquisition. [Qualification report](docs/QUALIFICATION_REPORT.md) · [Benchmark timings](docs/evidence/F4-benchmark-timings.json) · [Actual Chromium screenshots and oscillator plot (CI artifact)](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48116932778/artifacts/16193653998). See [gallery](docs/GALLERY.md) and [requirements](docs/REQUIREMENTS.md).

## Scope

A–F initial implementation; G–L remain unstarted. Development and native qualification status are tracked in [CHECKPOINT.md](CHECKPOINT.md). This is a CI-qualified integration candidate (package version 0.1.0.dev0), not a tagged public release or a claim of full JupyterLab extension compatibility. Criterion-level documentation closure is separately tracked.

MIT license. See [third-party notices](THIRD_PARTY_NOTICES.md).
