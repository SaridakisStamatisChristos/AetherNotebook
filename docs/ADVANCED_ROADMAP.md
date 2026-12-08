# Advanced roadmap — G–L (all OPEN)

Not authorized for implementation. Full requirements follow.

## 6. Advanced development — 30 packages (not initial release prerequisites)

### Campaign G — Rich scientific editing and language intelligence

#### G1 — Editor language services
**Dependencies:** F5. **Implement:** locally packaged mature editor with syntax highlighting, indentation, bracket pairing, diagnostics, undo, search and keyboard accessibility; optional local Python language server under explicit capability registration. Completion requests never execute notebook code by default. **Acceptance:** large multiline source, Unicode offsets, tab/space fidelity and offline assets; unsupported environment gives clear fallback; malicious metadata cannot launch language server.

#### G2 — Completion, inspection and variable exploration
**Dependencies:** G1,B5. **Implement:** explicit kernel completion/inspection requests with correlation and timeout, user-triggered bounded variable summaries and safe primitive/array/table previews. Object repr/properties may execute Python, distinguish static vs authorized inspection. **Acceptance:** real completion in current namespace, stale epoch ignored, huge arrays sampled explicitly, adversarial repr not executed by automatic preview, side-effecting inspection requires approval.

#### G3 — Notebook navigation, debugging and diagnostics
**Dependencies:** G1,G2. **Implement:** source map by cell ID, traceback navigation, opt-in debug adapter using supported ipykernel/debugpy capabilities, breakpoint lifecycle and process control. No automatic remote debugger exposure. **Acceptance:** real breakpoint, step and inspect on supported native kernels, correct cell/source mapping after edit, cleanup on disconnect, unsupported adapter diagnosed. Debug state not claimed reproducible.

#### G4 — Rich mathematics and publication authoring
**Dependencies:** G1,D4. **Implement:** equation numbering, cross-references, figure/table captions, citations from local bibliography, safe math extensions, optional local PDF pipeline via explicitly qualified tool. **Acceptance:** deterministic numbering after reorder, broken refs reported, math/Unicode export parity, no remote bibliography lookup or executable TeX shell escape; optional PDF tool absence gracefully handled.

#### G5 — Advanced authoring gate
**Dependencies:** G1–G4. **Implement:** end-to-end editing/accessibility/performance audit, user preferences and bounded undo recovery. **Acceptance:** all advanced features genuinely usable offline; reference editor behavior on large notebooks; no arbitrary code on preview, no stale debug/output identity, qualified supported environments documented.

### Campaign H — Reactive notebooks and parameterized research

#### H1 — Explicit dependency annotations
**Dependencies:** F5,C1. **Implement:** opt-in cell inputs/outputs and typed artifact declarations; DAG validation, topological order, cycle rejection, stable cell identity. Python dynamic dependencies are not automatically proven. **Acceptance:** chain/diamond/cycle fixtures, ambiguous producer rejected, missing input explicit, hidden dependency example flagged unsupported rather than false dependency discovery.

#### H2 — Selective invalidation and execution plans
**Dependencies:** H1,B5. **Implement:** downstream dirty propagation for declared DAG, preview of affected cells, explicit run subset in fresh or declared retained state; never execute automatically on import or edit. **Acceptance:** diamond invalidation and independent branch retained, dynamic hidden state warning, failure blocks dependent cells, source changes invalidate plan approval.

#### H3 — Pure-cell cache and evidence
**Dependencies:** H2,C4. **Implement:** opt-in declared pure cells with input/output artifacts, environment/source/parameter hash cache key, atomic cache records and provenance. Cache not valid for arbitrary side effects, time, external state or implicit kernel heap. **Acceptance:** deterministic pure fixture hits; changed input, environment and source misses; cache corruption detected; side-effecting fixture not admitted automatically. Cached result labeled and never claimed fresh execution.

#### H4 — Bounded parameterized notebook batches
**Dependencies:** H2,C1–C4. **Implement:** typed parameter tables, plan freeze, isolated kernel per run, bounded local parallelism, explicit deterministic seed policy, per-run attempts and results, comparative metrics. Avoid duplicating general design-of-experiments engine. **Acceptance:** same plans produce same results across worker counts for declared deterministic fixture; failed runs retained; quota preflight, cancellation and retry preserve identity, no retries counted as independent samples.

#### H5 — Reactive and parameterized qualification
**Dependencies:** H1–H4. **Implement:** dependency-plan replay, cache audit and batch report. **Acceptance:** independently replay diamond and parameter sweep, compare with full fresh notebook execution, validate failure propagation, cache invalidation and user approvals; document supported declarative subset and avoid blanket reactive correctness claims.

### Campaign I — Additional kernels and environment management

#### I1 — Explicit environment registration and lock manifests
**Dependencies:** F5,C3. **Implement:** approved local venv/conda-like interpreter registration, environment fingerprint, dependency lock export and diff. Explicit user-owned commands for recreation; no automatic network install. **Acceptance:** two local Python environments distinguished, missing package diagnostics, paths with spaces, stale approval invalidated, secrets omitted.

#### I2 — Qualified environment recreation
**Dependencies:** I1. **Implement:** optional user-approved local wheelhouse environment creation with hashes, dependency verification and rollback of incomplete setup; never execute bundled package hooks merely on import. **Acceptance:** reproducible no-index environment fixture, incompatible wheels fail, corrupted package refused, existing environment unchanged. No promise of universal cross-platform lock equivalence.

#### I3 — Additional Jupyter language kernels
**Dependencies:** I1,B1–B4. **Implement:** capability-negotiated explicit local registration for one non-Python kernel (choose based on native availability, e.g. Julia or R), versioned trusted launch profile and protocol support. Foreign notebook kernelspec remains inert. **Acceptance:** actual qualified kernel executes known calculation, error, interrupt and rich output if supported; missing dependency clear; unsupported OS/kernel pairing stays unqualified, not simulated.

#### I4 — Session isolation and multi-kernel documents
**Dependencies:** I3,H1. **Implement:** explicit cell-to-kernel binding, typed neutral artifact exchange rather than shared language heap, bounded concurrency and separate epochs, run plan across declared dependency graph. **Acceptance:** independent namespaces, typed array roundtrip, failure propagation, no cross-session message confusion, approval covers every executable profile. Imported executable metadata never grants rights.

#### I5 — Environment and polyglot qualification
**Dependencies:** I1–I4. **Implement:** qualified capability matrix, fresh environment replay, version compatibility and environment recovery docs. **Acceptance:** all claimed OS/kernel combinations actually exercised, missing runtime reported as optional unsupported rather than green; environment fingerprints and artifacts survive export/reimport; no mandatory additional language dependency.

### Campaign J — Large notebooks and execution durability

#### J1 — Large-document storage and virtualization
**Dependencies:** F5,A4,E1. **Implement:** paged cell metadata, lazy output loading, virtualized editor list and bounded search/diff, chunked content-addressed artifacts. Preserve ID and canonical order. **Acceptance:** synthetic 10,000-cell document under explicit raised limits, measured load/memory, source/edit/export parity with small reference; no hidden truncation or inaccessible keyboard focus.

#### J2 — Output streaming and large scientific artifacts
**Dependencies:** J1,B4. **Implement:** disk-backed bounded event spool, incremental artifact writing, chunked download and bounded previews of large arrays/tables; explicit retention/pruning with lineage. **Acceptance:** sustained output fixture with measured memory, ordered event reconstruction, interrupted stream recovery, quota and corruption tests. Never call truncated display full scientific data.

#### J3 — Supervised long-running execution
**Dependencies:** J2,B3,C2. **Implement:** explicit long-run budget, separate supervised local service lifecycle, reconnect UI, heartbeat and durable status without claiming live state restored after OS/process crash. Optional user-owned process isolation controls only if qualified. **Acceptance:** browser disconnect/reconnect while actual local kernel runs, no duplicate execution, graceful stop, killed service marks unresolved work, OS-specific managed child cleanup evidence.

#### J4 — Backup, recovery and archival migration
**Dependencies:** J1–J3,D5. **Implement:** consistent project snapshots, incremental backup manifest, restore into separate root, migration from supported previous native schema, integrity scan and explicit orphan cleanup. **Acceptance:** simulated interrupted writes, corrupt blob, version upgrade, backup during read-only activity, complete restored revision history, hashes and failed runs. Never silently delete original archive.

#### J5 — Scalability and resilience gate
**Dependencies:** J1–J4. **Implement:** repeat benchmarks on declared reference hardware, memory and disk envelope, failure-injection campaign, bounded replay. **Acceptance:** report tested limits and raw evidence, semantic parity for equivalent workloads, no performance-only shortcut that changes output identity, no arbitrary hostile-code containment claim.

### Campaign K — Neutral ecosystem and research interfaces

#### K1 — Typed notebook artifact exchange
**Dependencies:** F5,D5,C3. **Implement:** versioned neutral artifact descriptor for CSV/JSON/PNG/SVG/NPY with explicit dtype/shape/units/missingness where meaningful, checksums and provenance. NPY pickle disabled; object arrays unsupported unless separate safe encoding. **Acceptance:** independent library roundtrips, integer precision and missingness preserved, malformed artifact refused, no Aether-specific internal import.

#### K2 — Notebook task execution adapter
**Dependencies:** K1,H4. **Implement:** stable SDK/CLI task contract: frozen revision, approved interpreter, parameters, inputs, resource budget, outputs/status; local caller explicitly authorizes code. No network service required. **Acceptance:** independent mock external consumer uses only documented neutral files/CLI, exact parity with direct clean run, failure/cancellation preserved. No modification of AetherWorkflow or AetherExperiment without separate request.

#### K3 — Scientific provenance graph and citation manifest
**Dependencies:** K1,C4. **Implement:** artifact-level lineage across revisions, declared inputs, outputs, references and exported reports; stable identifiers, graph navigation and citation manifest. Mark unobserved dynamic Python dependencies unknown. **Acceptance:** trace known synthetic analysis to raw input and exact code revision, detect tamper and dangling references, no unsupported claim of complete provenance.

#### K4 — Versioned extension and capability contracts
**Dependencies:** K1,K2,I5. **Implement:** explicit trusted installed extension registry for renderers/artifact adapters/kernel profiles; capability negotiation, version compatibility, disable and audit. No arbitrary import based on project metadata or automatic extension acquisition. **Acceptance:** sample local adapter admitted explicitly, incompatible version rejected, untrusted extension identifier inert, base functionality works with extensions absent, rights inventory updated.

#### K5 — Interoperability and provenance gate
**Dependencies:** K1–K4. **Implement:** neutral integration reference suite independent of external repos, version negotiation and compatibility tests, evidence exchange documentation. **Acceptance:** third-party-style client executes authorized notebook and verifies output manifest, tamper/refusal cases, no mandatory ecosystem dependency. All optional capabilities accurately reported.

### Campaign L — Advanced workstation and final qualification

#### L1 — Advanced interactive scientific output controls
**Dependencies:** G5,H5,K5. **Implement:** safe declarative local controls bound to typed parameters, explicit user-triggered rerun, linked plots/tables with numeric provenance. Arbitrary JS and widget comms remain disabled unless separate trusted capability is explicitly qualified. **Acceptance:** interactive parameter example changes computed artifact, UI state not mistaken for code provenance, stale plot indicated, untrusted widget data inert, no hidden network request.

#### L2 — Research project navigation and accessibility
**Dependencies:** G5,J5,K5. **Implement:** multi-notebook workspace tabs, cross-notebook artifact navigation, accessible revision/run dashboards, search and export presets. No implicit execution when switching tabs. **Acceptance:** concurrent notebook sessions independent, keyboard/focus and screen-reader labels, correct revision/run navigation, recovery after reopen; large project measured.

#### L3 — Advanced publishing and portable archive
**Dependencies:** L1,L2,G4,J4. **Implement:** configurable static research report, reproducible figure/table references, environment and artifact manifests, archival export with migration and license notices. Optional PDF only if actual tool qualified. **Acceptance:** archived project opens offline with meaningful content absent kernels, independently verifies hashes and source, failure/unsupported output visible, no executable imported content.

#### L4 — Native distribution and operational hardening
**Dependencies:** L1–L3,I5,J5. **Implement:** evaluate native installer/launcher options, package only licensed and verified assets; signed release if user has approved signing infrastructure, no invented signature. Threat model update, supply-chain and dependency inventory, migration/backup and resource profile. **Acceptance:** actual install/uninstall/upgrade on supported native environments, no unexpected file loss, offline post-install operation, rights and provenance evidence. If standalone installer unavailable, record blocker; do not rename a wheel as installer.

#### L5 — Advanced complete release qualification
**Dependencies:** L1–L4 and all A–K gates. **Implement:** exact candidate freeze, all 60 requirement audit, native release matrix plus qualified optional kernel/distribution cells, independent scientific fixtures, browser, recovery/security, scalability and archival tests. Publish raw evidence, closure ledger, known limits, release notes and checkpoint. **Acceptance:** all mandatory gates observed at exact SHA, any optional unsupported pairing disclosed; preserve prior failure evidence, no blanket green claims. Merge/tag only on explicit approval.

