# Requirement register

Source: [Master handoff](MASTER_HANDOFF_V1.md). Each package status is its weakest mandatory acceptance criterion; no generic CI success promotes the row.

Final automated evidence at `3ba9c56dcc79129a11fb87032a2ab94779f0863f`: 14/14 jobs; 536/536 test executions; eight benchmark workloads and graphical capture successful. See [qualification report](QUALIFICATION_REPORT.md) and [native manifests](evidence/F5-native-manifests.json). The original criterion-level statuses remain conservative until a complete criterion-by-criterion audit; `IMPLEMENTED_UNVERIFIED` does not mean tests failed. No G–L status changed.

| ID | Name | Dependencies | State | Evidence |
|---|---|---|---|---|
| A1 | Installable architecture and capability diagnostics | — | IMPLEMENTED_UNVERIFIED | Pending scoped installed-wheel CI; full dependency inventory not yet qualified. |
| A2 | Typed notebook, cell and revision model | A1 | IMPLEMENTED_UNVERIFIED | test_a2.py; scoped CI pending |
| A3 | Standards-compatible inert import and export | A2 | IMPLEMENTED_UNVERIFIED | test_a3.py; scoped CI pending |
| A4 | Atomic revision store and workspace | A2,A3 | IMPLEMENTED_UNVERIFIED | test_a4.py; scoped CI pending; recovery/backup scope review required |
| A5 | Shared SDK/CLI editing and inspection | A1–A4 | IMPLEMENTED_UNVERIFIED | test_a5.py; installed SDK/CLI parity pending |
| B1 | Interpreter approval and supervised kernel lifecycle | A5 | IMPLEMENTED_UNVERIFIED | test_b1.py; real kernel CI pending |
| B2 | Correlated execution protocol | B1 | IMPLEMENTED_UNVERIFIED | test_b2.py, real protocol and synthetic correlation; CI pending |
| B3 | Interrupt, timeout, cancellation and death | B2 | IMPLEMENTED_UNVERIFIED | test_b3.py; native lifecycle scoped CI pending |
| B4 | Output event reducer and quota control | B2,B3 | IMPLEMENTED_UNVERIFIED | test_b4.py; real displays, plot, batching, quota tests pending |
| B5 | Interactive execution provenance and staleness | B1–B4,A4 | IMPLEMENTED_UNVERIFIED | test_b5.py; history/staleness/recovery scoped CI pending |
| C1 | Frozen run plans and declared parameters | A4,B5 | IMPLEMENTED_UNVERIFIED | test_c1.py; parameter and input identity checks pending |
| C2 | Fresh-kernel run-all engine | C1,B1–B4 | IMPLEMENTED_UNVERIFIED | test_c2.py; fresh-run/nbclient parity CI pending |
| C3 | Environment and input provenance | C1,C2 | IMPLEMENTED_UNVERIFIED | test_c3.py; declared input/environment provenance pending |
| C4 | Verification, comparison and clean replay | C2,C3,B4 | IMPLEMENTED_UNVERIFIED | test_c4.py; typed comparison and fresh replay pending |
| C5 | Scientific execution gallery and oracle gate | C1–C4 | IMPLEMENTED_UNVERIFIED | test_c5.py; 18 installed executable fixtures and independent nbclient reference gate pending |
| D1 | Safe Markdown, mathematical text and code presentation | A3,B4 | IMPLEMENTED_UNVERIFIED | test_d1.py; local Markdown/MathText, browser sentinel deferred to E1 |
| D2 | Rich scientific output renderer | B4,D1 | IMPLEMENTED_UNVERIFIED | test_d2.py; table, raster, bounded static SVG and inert MIME; browser integration pending |
| D3 | Notebook comparison and revision navigation | A4,B5,C4 | IMPLEMENTED_UNVERIFIED | test_d3.py; bounded ID-aligned diff and historical provenance |
| D4 | Export notebook, script and static publication | A3,D1,D2,C3 | IMPLEMENTED_UNVERIFIED | test_d4.py; normalized/raw notebook, Python and CSP static report |
| D5 | Portable evidence bundles and archive integrity | C4,D3,D4 | IMPLEMENTED_UNVERIFIED | test_d5.py; inert hash/ancestry/record verification and explicit replay |
| E1 | Local workbench and complete editor | A5,B5,C2,D1,D2 | IMPLEMENTED_UNVERIFIED | test_e1.py; loopback token/origin checks, real browser editor/preview; execution in E2 |
| E2 | Interactive execution controls and outputs | E1,B1–B5,D2 | IMPLEMENTED_UNVERIFIED | test_e2.py; real interactive browser state/restart and output evidence; further flows at E5 |
| E3 | Research plan, replay and artifact UI | E1,C1–C4,D5 | IMPLEMENTED_UNVERIFIED | test_e3.py; explicit frozen plans, uploaded declared input, clean runs, replay and download |
| E4 | Autosave, history, recovery and project management | E1,E2,D3,A4 | IMPLEMENTED_UNVERIFIED | test_e4.py; durable journals, explicit recovery/restore, CAS conflict and artifact explorer |
| E5 | Guided scientific examples and workstation gate | E1–E4,C5 | IMPLEMENTED_UNVERIFIED | test_e5.py; all 18 editable installed examples, searchable gallery and integrated workflows |
| F1 | End-to-end scientific and interchange verification | E5,D5 | IMPLEMENTED_UNVERIFIED | Native and criterion-level qualification pending |
| F2 | Security, recovery and resource adversarial qualification | F1,B3,D5 | IMPLEMENTED_UNVERIFIED | Native and criterion-level qualification pending |
| F3 | Native packaging and offline qualification machinery | F1,F2,A1 | IMPLEMENTED_UNVERIFIED | Native and criterion-level qualification pending |
| F4 | Performance, documentation and rights | F1–F3 | IMPLEMENTED_UNVERIFIED | Benchmark and graphical evidence workflow pending observed output |
| F5 | Exact-SHA mandatory release gate | F1–F4 | IMPLEMENTED_UNVERIFIED | Native candidate gate dispatched; exact-SHA evidence pending |
| G1 | Editor language services | F5 | OPEN | None |
| G2 | Completion, inspection and variable exploration | G1,B5 | OPEN | None |
| G3 | Notebook navigation, debugging and diagnostics | G1,G2 | OPEN | None |
| G4 | Rich mathematics and publication authoring | G1,D4 | OPEN | None |
| G5 | Advanced authoring gate | G1–G4 | OPEN | None |
| H1 | Explicit dependency annotations | F5,C1 | OPEN | None |
| H2 | Selective invalidation and execution plans | H1,B5 | OPEN | None |
| H3 | Pure-cell cache and evidence | H2,C4 | OPEN | None |
| H4 | Bounded parameterized notebook batches | H2,C1–C4 | OPEN | None |
| H5 | Reactive and parameterized qualification | H1–H4 | OPEN | None |
| I1 | Explicit environment registration and lock manifests | F5,C3 | OPEN | None |
| I2 | Qualified environment recreation | I1 | OPEN | None |
| I3 | Additional Jupyter language kernels | I1,B1–B4 | OPEN | None |
| I4 | Session isolation and multi-kernel documents | I3,H1 | OPEN | None |
| I5 | Environment and polyglot qualification | I1–I4 | OPEN | None |
| J1 | Large-document storage and virtualization | F5,A4,E1 | OPEN | None |
| J2 | Output streaming and large scientific artifacts | J1,B4 | OPEN | None |
| J3 | Supervised long-running execution | J2,B3,C2 | OPEN | None |
| J4 | Backup, recovery and archival migration | J1–J3,D5 | OPEN | None |
| J5 | Scalability and resilience gate | J1–J4 | OPEN | None |
| K1 | Typed notebook artifact exchange | F5,D5,C3 | OPEN | None |
| K2 | Notebook task execution adapter | K1,H4 | OPEN | None |
| K3 | Scientific provenance graph and citation manifest | K1,C4 | OPEN | None |
| K4 | Versioned extension and capability contracts | K1,K2,I5 | OPEN | None |
| K5 | Interoperability and provenance gate | K1–K4 | OPEN | None |
| L1 | Advanced interactive scientific output controls | G5,H5,K5 | OPEN | None |
| L2 | Research project navigation and accessibility | G5,J5,K5 | OPEN | None |
| L3 | Advanced publishing and portable archive | L1,L2,G4,J4 | OPEN | None |
| L4 | Native distribution and operational hardening | L1–L3,I5,J5 | OPEN | None |
| L5 | Advanced complete release qualification | L1–L4 and all A–K gates | OPEN | None |
