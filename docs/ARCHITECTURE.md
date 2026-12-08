# ADR-001: Notebook foundations

Accepted implementation design, not release qualification. Use nbformat for exchange, Jupyter client and ipykernel for authorized execution, nbclient as an independent clean-run oracle; Pydantic for strict data boundaries; SQLite and content-addressed blobs for revisions. One SDK service owns mutation; CLI and local browser call it. No Aether dependency or remote notebook service. Package data contains only local static assets; no Node or download at runtime. Top-level versions are pinned in pyproject.toml; transitive inventories will be collected by CI. Python 3.11 and 3.12 are the supported target, not yet qualified. Default limits are in limits.py. Code execution remains arbitrary local Python, not sandboxed.

```mermaid
flowchart LR
  CLI --> S[Shared service]
  Browser --> S
  S --> D[Versioned document]
  D --> R[Revision store]
  S --> K[Approved Jupyter kernel]
  K --> E[Execution evidence]
  E --> R
  R --> X[Safe export]
```
