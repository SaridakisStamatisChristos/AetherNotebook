# AetherNotebook — Master Implementation Handoff v1.0

**Wave IV / 04 of 06 · Engineering & Research Infrastructure · 2026-12-07**  
**Target (proposed):** https://github.com/SaridakisStamatisChristos/AetherNotebook  
**Predecessor:** AetherExperiment. **Successor:** AetherWorkflow.  
**Authority:** Developer specification only. Inspect actual repository before changes. No implementation, repository creation, successful execution, performance or qualification is implied.  
**Initial release:** A–F, 30 mandatory packages. **Advanced:** G–L, 30 packages. All 60 initially OPEN.

## 1. Product decision

Build an independent local-first notebook workstation for scientists, engineers, mathematicians and developers. A notebook combines ordered source cells, explanatory Markdown, mathematical notation, numerical outputs, figures, tables and execution provenance. The workstation supports an explicitly authorized local Python kernel, interactive execution, repeatable clean-kernel execution, versioned notebook revisions, portable data artifacts, and publication-quality static reports. Standard Jupyter notebooks remain first-class exchange documents. Do not fork Jupyter or invent an incompatible execution protocol.

AetherNotebook owns authoring and executing arbitrary trusted local Python notebooks. AetherExperiment owns experimental design, bounded scientific trial execution and inference; AetherData owns typed data preparation; AetherWorkflow owns cross-tool DAGs; AetherGrid owns distributed computation; AetherLab will eventually integrate research tools. None is a mandatory import, installation prerequisite, service, repository, CI gate or data-format dependency. Support neutral artifacts and optional user-installed packages without duplicating other scientific engines. Do not modify other repositories under this handoff.

### 1.1 User journey

1. Create a notebook from a blank document or an editable scientific example. Open an existing `.ipynb` or a native project revision without running code or loading remote resources.
2. Edit, insert, reorder, duplicate, convert, delete and search code, Markdown and raw cells. Inspect persistent cell IDs, dirty state, document revision and output provenance. Preview mathematical text, safe tables and images.
3. Select an explicitly approved local Python interpreter; inspect its executable, version, packages and project working directory. Start a kernel, execute selected cells, inspect results, interrupt or restart. Clearly distinguish interactive state from a clean execution.
4. Review stale results, execution history, errors, incomplete runs and resource diagnostics. Save revisions atomically, recover unsaved edits after restart, compare notebook versions, and restore an earlier revision without deleting history.
5. Freeze source, parameters, inputs and environment declaration. Run in a fresh kernel top-to-bottom, capture provenance and output artifacts; verify an independent rerun under a declared equality/tolerance policy. Export `.ipynb`, source script, sanitized self-contained HTML and evidence ZIP. Imported artifacts remain inert until explicit approval.

### 1.2 Mandatory release envelope

- Python 3.11/3.12 x86-64 on native Windows and Ubuntu, CPU only, offline following dependency acquisition. Installable Python wheel, SDK, CLI and bundled local browser interface. No mandatory cloud, GPU, Docker, external notebook server, Node runtime or other ecosystem software. Browser assets are packaged locally; no remote fonts, scripts or telemetry.
- Jupyter notebook v4 exchange, preserving ordered cells, IDs, sources, metadata and outputs within declared bounds. Unknown future features must be preserved inertly when possible or rejected with actionable diagnostics, never silently dropped. Native sidecar records provenance unavailable in `.ipynb`. Original bytes retained independently of normalized representation.
- Use `nbformat` for format validation and `jupyter_client` with `ipykernel` for real kernel sessions; use `nbclient` as an independent clean-run oracle, or a qualified shared execution implementation with explicit parity checks. Do not treat arbitrary code as safe because it is inside a subprocess. Code runs with the selected local account permissions. No execution from imported metadata, MIME content, kernelspec commands or opening a file.
- Explicit single-owner kernel lifecycle and serialized execution per kernel, message correlation, bounded output retention, timeouts, interrupt, restart, shutdown, kernel-death detection, and cancellation of queued work. Do not claim exactly-once execution, rollback of code effects or full recovery of live Python state. Recovery means durable document and completed output history, not a restored process heap.
- Safe rendering: text, sanitized Markdown, locally bundled mathematical rendering, bounded JSON/tables, validated PNG/JPEG and safe static SVG or raster fallback. HTML, scripts, widgets, remote images, custom MIME and active SVG remain inert by default. Preserve original bounded payload for interchange but never automatically render it as executable DOM. No arbitrary HTML injection or code evaluation in browser.
- Starting bounds: 1,000 cells, 256 KiB UTF-8 per source cell, 16 MiB imported notebook, 8 MiB per output bundle, 64 MiB retained outputs per notebook revision, 10,000 output events per execution, 1 GiB project artifact quota, two live kernels by default (maximum four), 120 s cell timeout, 30 s startup and 5 s interrupt grace. Bounds are proposals to qualify; provide documented explicit configuration and downward overrides. Enforce before allocation where feasible and during ingestion. Python/Jupyter limits are not OS-wide resource containment. No unlimited timeout in browser default. Output truncation is explicit and invalidates exact output replay claims.

## 2. Technology and rights

Recommended source-layout Python; `nbformat`, `jupyter_client`, `ipykernel`, `nbclient` (test/oracle if not used at runtime), Pydantic for internal contracts, SQLite or transactional filesystem manifests, standard-library hashing and atomic file operations, NumPy/SciPy/pandas/Matplotlib/SymPy for examples. Use a mature local Markdown parser with HTML disabled or rigorous allowlist sanitization. Package a licensed offline math renderer and an accessible editor (plain textarea is acceptable only if core editing, keyboard behavior and line navigation are genuinely usable); advanced language intelligence is deferred. Select and justify actual versions and transitive lock/constraints in A1; verify wheels and static asset licenses. Do not require installation of full JupyterLab unless an explicit architecture decision establishes a necessity. Use supported library APIs, not handwritten ZeroMQ framing. Do not run network package installation automatically.

MIT for original code recommended subject to rights. Retain licenses of bundled JavaScript, CSS, fonts, math assets and other upstream components; include third-party notices and resolved dependency inventories. No redistributed Python environment or binary installer in A–F unless actually qualified. User-created notebook copyright remains with its author; examples have explicit permissive terms. Imported data are never assumed redistributable.

Reviewed authoritative references for architecture (not implementation evidence):
- Notebook format and IDs: https://nbformat.readthedocs.io/en/latest/format_description.html
- Notebook APIs: https://nbformat.readthedocs.io/en/latest/api.html
- Kernel messages: https://jupyter-client.readthedocs.io/en/stable/messaging.html
- Clean execution: https://nbclient.readthedocs.io/en/latest/client.html
- Jupyter trust/security distinction: https://jupyter-server.readthedocs.io/en/stable/operators/security.html

## 3. Architecture and contracts

```mermaid
flowchart LR
    B[Local browser] --> S[Notebook service]
    C[CLI / SDK] --> S
    I[Inert ipynb importer] --> D[Versioned document model]
    S --> D
    S --> Q[Execution queue and approval]
    Q --> K[Jupyter kernel supervisor]
    K --> P[Approved local Python process]
    K --> O[Correlated output reducer]
    O --> A[Immutable run evidence]
    D --> R[Revision / artifact store]
    A --> R
    R --> V[Safe render and revision compare]
    R --> X[Notebook / HTML / script / ZIP]
    X --> Y[Verify / authorized clean replay]
```

Recommended modules: `contracts`, `canonical`, `notebook_io`, `documents`, `store`, `revisions`, `trust`, `environments`, `kernels`, `protocol`, `outputs`, `execution`, `provenance`, `replay`, `diff`, `render`, `exports`, `bundles`, `gallery`, `cli`, `workbench`. Keep the document model independent of browser and live kernel; the service is the single mutation authority. SDK/CLI/browser use the same operations. A separate supervised kernel process handles user code, not the HTTP process. No implicit loading of package plugins from notebook content.

### 3.1 Typed identities and interchange

Define `NotebookDocument(schema_version, notebook_id, metadata, ordered_cells)`, `Cell(id, kind, source, metadata, attachments, imported_outputs)`, `Revision(id, parent_ids, content_digest, source_digest, created_at)`, `KernelEnvironment(id, approved_executable, version, package_inventory, platform, fingerprint)`, `KernelSession(id, epoch, environment_id, cwd, lifecycle)`, `ExecutionRequest(id, revision_id, cell_id, source_digest, epoch, timeout, policy)`, `ExecutionRecord(request_id, msg_id, state, source_digest, input_manifest, events, output_digest, timestamps, diagnostics)`, `RunPlan(revision_id, parameters, inputs, environment, order, error_policy, budgets)`, `RunRecord`, `Artifact`, `ReplayReport`. Internal strict models reject unknown internal fields; foreign notebook metadata remains a bounded opaque JSON object. Preserve source as Unicode without trimming, newline normalization or conversion of indentation. Source may be string or line array in exchange; normalize by exact concatenation and retain original bytes. For v4.5+ require unique IDs of 1–64 allowed ASCII characters. Explicit deterministic ID assignment for older notebooks without IDs, with migration report. Do not silently repair malformed duplicate IDs; offer separate explicit repair with mapping and fresh approval. Reordering preserves ID; duplication generates a fresh ID. Delete then restore uses original history. Raw cells never execute or render active markup.

Define canonical encoding (versioned UTF-8 JSON, sorted object keys, ordered arrays, finite floats, unambiguous types, duplicate-key rejection). Source digest includes ordered cell IDs, types, sources, execution-affecting metadata and parameter declaration, excludes execution counters, timestamps, outputs and UI-only fields. Content digest includes retained semantic document including outputs and foreign metadata. Raw file SHA-256 measures bytes, not semantic equality. Revision identity binds parent(s) and content; identical content can be committed as different history events with explicit parent identity. Hashes are integrity identifiers, not signatures or authorization. Avoid mutable notebook objects escaping store boundaries. Unknown schema version must not default to current. Imported execution counts/outputs labeled historical and unverified, regardless of claimed metadata trust.

### 3.2 Execution semantics and trust boundary

Opening, editing, rendering, searching, diffing and verifying integrity are nonexecuting actions. A visible explicit approval binds current source digest, environment fingerprint, project root and execution mode; approval for a source revision is invalidated by code changes, interpreter changes or imported executable content. Trusted SDK callers explicitly authorize execution; CLI requires an explicit execution subcommand and acknowledgement (e.g. `--allow-code-execution`), no inferred approval from file path. Browser server listens only on loopback; reject unapproved Host/Origin, enforce per-session random credentials and CSRF protection for mutations, no wildcard CORS, strict CSP, no tokens in output/logs/remote referrers. Protect Jupyter connection files and bind kernel channels to loopback; no notebook-supplied kernelspec launch command. Use explicitly selected interpreter resolved and confirmed locally, with program-generated arguments; no shell interpolation or automatic interpreter discovery execution. Do not expose a generic terminal, arbitrary file-serving endpoint, raw kernel sockets or a remote code execution API. Kernel arbitrary Python can still read/write local files and use the network under user permissions. Document this prominently; do not claim a sandbox or OS-enforced offline restrictions. Trusted scientific examples must run without network; browser and service do not fetch remote content. Kernel code can deliberately bypass cooperative timeouts, spawn children or change state; containment of hostile code is out of scope.

Cell lifecycle: queued -> running -> succeeded | error | timed_out | interrupted | kernel_lost | cancelled | protocol_error. Terminal records immutable; a rerun is a new request. Kernel session epoch changes after restart; request correlation includes epoch and Jupyter message ID, ignores stale events and logs unattributed messages separately. One execution at a time per kernel. Correlate shell reply and IOPub terminal idle status with the request parent, preserve relevant output messages in observed receive order, do not mark success on idle alone. Account for late asynchronous outputs explicitly; do not falsely attach them to a new cell. Handle dead/missing kernel, timeout, unsupported stdin and unexpected messages; keep partial outputs and status. Use monotonic clocks for deadlines. Queue cancellation never pretends executed code was undone. Running interrupt sends supported Jupyter interrupt and waits bounded grace; if necessary shut down/kill managed kernel, mark affected attempts, create a fresh epoch only on explicit restart. No automatic replay after crash. Clean up managed children on normal shutdown; disclose OS/process-tree limitations. Close channels and resources on failure paths.

Interactive execution snapshots exact source at dispatch. Editing during execution does not change request; completion associates with original revision and flags displayed source as stale. Conservatively mark subsequent outputs stale after source/order/type changes or kernel restart; dynamic Python dependencies cannot be inferred soundly. Track per-session executed cell sequence and document order, detect out-of-order execution, duplicate executions and gaps. Do not assert reproducibility from execution count alone. Fresh-run mode freezes source and parameters, launches new kernel, runs code in document order with default stop-on-first-error; optional explicit continue-on-error preserves failed cells and labels run partial/error. Skipped cells identified; Markdown/raw never sent. Inputs are explicit immutable hashes, project workspace is a documented cwd, and arbitrary undeclared reads/writes may still occur; do not claim complete dependency capture. No hidden parameter injection through raw string concatenation: serialize finite JSON parameters safely, validate names or expose one typed `parameters` object. Parameter changes create different run-plan identity. Capture only whitelisted environment info, never all environment variables/secrets. Record source, input artifacts, execution order, interpreter, resolved packages, platform, seed declaration, output status, timings and warnings. Seed helpers cannot control all third-party randomness.

### 3.3 Output reducer and safe rendering

Preserve Jupyter output categories: stream (stdout/stderr), execute_result, display_data, error; handle clear_output with wait semantics, and update_display_data by display ID within session, including updates to multiple registered locations. Store event ledger separately from current projection, clear output without deleting immutable history. Map display IDs to epoch-qualified targets; reject malformed updates; define policy for unsupported comms and unknown messages. Never execute MIME HTML or JS. Stable reduction of synthetic event sequences independent of polling batch size. Bound text length, number of events, binary bytes, JSON depth/array length and image pixels; validate base64 and image header/content via vetted decoder with decompression limits before rendering. If quota exceeded, retain bounded prefix or metadata and explicit omitted/truncated counts; keep draining/discarding or interrupt per policy, no unbounded buffering. Distinguish application-level caps from memory used before a library receives an oversized wire message. Renderer escapes text and code, sanitizes Markdown links and strips active HTML, CSS and remote resources; raw output can be downloaded only with user action and warning if potentially active. JSON is rendered as text or bounded table; plain-text fallback if rich MIME unsupported. SVG allowlist or locally rasterize trusted bounded safe subset; no external references, animation, script, foreignObject. Error tracebacks escape HTML and preserve text; avoid indiscriminate secret redaction claims. Static math renderer packaged locally; fail safely on unsupported macros and invalid syntax. No automatic widget comm execution in initial release.

### 3.4 Persistence, recovery and replay

Use content-addressed blobs, atomic stage/fsync/replace (directory fsync where supported), transactional SQLite references or equivalent manifest commit, exclusive project writer ownership and optimistic revision compare-and-swap. Durable source autosave journal independent of full revisions, recover with explicit user choice; no last-writer-wins loss. Journal contains base revision and editor patch/snapshot with hash. Crash between writing blob and committing reference yields harmless orphan; verify referenced bytes, quarantine corruption, report orphan and GC only unreferenced explicitly. Restore creates new revision; backups are consistent snapshots, not copy of live WAL without coordination. Imported ZIP paths must be relative normalized, no symlinks, no duplicates, no case-fold collisions on Windows, no traversal or unbounded expansion. Manifest declares exact sizes and hashes; verify before publish. Protect against archive bombs and partial writes. No execution during verify/import. Live kernel heap and arbitrary side effects cannot be restored by notebook save. On service restart mark unresolved executions interrupted/kernel_lost after ownership check; preserve completed records; never silently restart code.

Reproducibility comparison distinguishes raw byte equality, canonical semantic equality, typed numerical tolerance, mismatch, and incomparable. Compare ordered cell IDs/statuses, output category, MIME, dtype/shape/units when declared, text, missingness and nonfinite classifications before numeric values. For declared finite numerical arrays use `abs(a-b) <= atol + rtol*abs(reference)` with finite nonnegative tolerances and explicit reference side, report max absolute/relative error and indices. Compare integer/categorical/text exactly; do not silently coerce strings, booleans or 64-bit integers to float. JSON object order canonical; array order significant. PNG bytes may differ due to fonts/metadata; exact content hash is the default, optional explicitly labeled pixel comparison only after decoded dimensions/color convention match. Never equate visually similar plots with scientific numeric equivalence. Volatile timestamps may be excluded only via declared named fields, not blanket regex. Truncation, unsupported MIME, environment mismatch and undeclared nondeterminism reported. Rerun is explicit fresh execution, not returning cached outputs. Evidence bundles carry original and normalized notebook, plan, run manifest, declared inputs, output records, checksums and safe report; replay never installs a package automatically or trusts bundled binaries.

## 4. SDK, CLI and project layout

Illustrative interfaces (adapt names consistently, document signatures and error types):

```python
from aethernotebook import Workspace, RunPlan
ws = Workspace.open('research')
rev = ws.import_notebook('oscillator.ipynb')  # inert
approval = ws.approve_execution(rev.id, environment='local-python')
run = ws.run_clean(RunPlan(revision_id=rev.id, environment='local-python'),
                   approval=approval)
ws.export_bundle(run.id, 'oscillator-evidence.zip')
```

Actual CLI: `aethernotebook doctor`, `new`, `import`, `inspect`, `validate`, `diff`, `history`, `restore`, `environments`, `run --allow-code-execution`, `export --format ipynb|html|py`, `bundle`, `verify`, `replay --allow-code-execution`, `serve`. Add `--json` for machine-readable diagnostics. Consistent exit codes: 0 success, 2 invalid request, 3 execution error/partial, 4 integrity or replay divergence, 5 environment/resource failure (choose explicit documented map). CLI must preserve failure reports even with nonzero exit. Browser asynchronous endpoints for project/revision edits, session/queue status, run/interrupt/restart, events and artifacts. Never expose raw filesystem path input to an HTTP request. Explicitly approved local project selection via launcher/CLI; uploads bounded and named safely.

Project layout: manifest + versioned schema; `revisions/`, `objects/sha256/`, `runs/`, `journal/`, `inputs/`, `exports/`, local DB/lock as applicable. Kernel cwd a separate workspace folder; service metadata is not a security boundary from trusted code. Connection credentials in private temporary directories, not exportable. Separate UI preference state from revision hashes. Preserve `.ipynb` source compatibility through read/write and Jupyter independent validation.

## 5. Initial release — 30 mandatory packages

Every package below includes implementation, automated tests, concise user/developer documentation, requirement-to-evidence mapping, and a coherent commit. Dependencies denote prerequisites, not permission to skip functionality. Every package is OPEN. Evidence must name source SHA, commands, actual environment, observed result and relevant artifact hashes. A wrapper-only or test-only patch cannot satisfy absent functionality.

### Campaign A — Notebook foundation and document contracts

#### A1 — Installable architecture and capability diagnostics
**Dependencies:** —. **Implement:** src-layout package, pinned compatible dependencies, optional oracle/test extras, bundled assets, `doctor` reporting interpreter, OS, kernel availability, formats, limits and feature flags. Record selected libraries, versions and ownership boundaries in ADRs. A1 must not install remote extensions or require another Aether project. Define one SDK service and CLI entry point. **Acceptance:** fresh wheel build/import and CLI smoke on development runner, dependency check, missing-kernel diagnostic, offline static asset smoke, no startup downloads. Native matrix remains mandatory at F5. Verify imported module resolves inside installed environment rather than checkout.

#### A2 — Typed notebook, cell and revision model
**Dependencies:** A1. **Implement:** strict internal models and limits from §3, canonical serialization, separate source/content/raw digests; immutable IDs, code/Markdown/raw kinds, ordered cells, bounded opaque foreign metadata. Define explicit validation errors and version migration registry. **Acceptance:** reject duplicate keys, IDs, nonfinite JSON, unsupported internal schema, wrong types, oversized strings and metadata depth; preserve Unicode, indentation, empty lines, trailing newline, raw cells and cell ordering. Independent canonical fixtures verify digest stability under object-key reorder and sensitivity to cell order/source. No silent loss or mutable aliasing.

#### A3 — Standards-compatible inert import and export
**Dependencies:** A2. **Implement:** bounded `.ipynb` v4 importer using strict JSON then nbformat validation; original byte artifact; explicit old-ID migration; metadata/attachments/output preservation; export valid notebook without native sidecar dependency. Unsupported future features fail with report rather than lossy downgrade. Preserve historical execution counts but label them imported. **Acceptance:** independent nbformat read/write validation, v4.5 roundtrip including IDs and rich outputs, older v4 fixture with deterministic ID mapping, Unicode and multiline source, duplicate IDs and malformed base64 rejection; imported malicious kernelspec/HTML/code does not execute or initiate requests. Compare original raw hash separately from semantic roundtrip.

#### A4 — Atomic revision store and workspace
**Dependencies:** A2,A3. **Implement:** content-addressed artifacts, transactional revision graph, workspace metadata, optimistic expected-head checks, single writer coordination, autosave journal, recovery, explicit restore, contained paths and consistent backup. Save imported originals as immutable data. **Acceptance:** concurrent stale update fails without losing newer revision; restore creates descendant; crash injection before/after blob rename and head publication; missing/corrupt referenced blob flagged; interrupted journal recovery preserves source; malicious relative/absolute/symlink paths refused by managed file APIs. Document that trusted kernels are outside file API containment.

#### A5 — Shared SDK/CLI editing and inspection
**Dependencies:** A1–A4. **Implement:** create/open/import/validate/edit/inspect/history/diff/restore methods and CLI, machine-readable result/error envelopes; simple inert gallery fixture, source and metadata changes through common model. Record schemas and SDK signatures. **Acceptance:** CLI and SDK operations produce equivalent document/content hashes; invalid edit leaves head unchanged; no implicit execution in any inspection command; installable fixture works in a clean environment. A1–A5 contract gate before execution subsystem.

### Campaign B — Real local kernel execution

#### B1 — Interpreter approval and supervised kernel lifecycle
**Dependencies:** A5. **Implement:** list current interpreter and explicitly registered local Python paths, display resolved executable/version/fingerprint; invoke only approved paths through generated argument arrays. Use Jupyter KernelManager and ipykernel, own private loopback connection files, startup handshake, health, shutdown and epoch IDs. Track process handles, close channels on all terminal paths. **Acceptance:** actual Python evaluates `2+3` in selected environment, state persists within one kernel and is absent in fresh kernel; missing ipykernel, invalid executable, startup timeout and exit yield actionable states. No imported kernelspec argv honored; no execution during registration/import without permission. Test session isolation and shutdown.

#### B2 — Correlated execution protocol
**Dependencies:** B1. **Implement:** serialized queue per kernel; freeze source and revision, request ID, Jupyter msg_id/epoch; collect correlated shell/IOPub, busy/idle, errors and ordered messages. Return terminal result only when defined protocol conditions met, report late/orphan messages. Support real `execute_result`, streams and exception tracebacks; stdin disabled with clear diagnostics. **Acceptance:** dependent cells, out-of-order manual execution, re-execution and actual Python exception; injected unrelated parent IDs/stale epoch do not overwrite cell; idle alone not success; shell error and partial stream retained. Use mock message sequences only for adversarial protocol cases, actual kernel for functional acceptance.

#### B3 — Interrupt, timeout, cancellation and death
**Dependencies:** B2. **Implement:** monotonic deadlines; cancel queued requests; interrupt running kernel with grace and managed shutdown escalation; restart creates new epoch, never auto-reexecutes. Distinct states for error, timeout, kernel death, interruption and cancellation. Stop accepting requests during shutdown. **Acceptance:** real bounded long-running cell interrupted; queued sentinel never executes when cancelled; timeout leaves explicit status and partial output; kernel killed externally detected; service returns promptly; fresh restart can execute new code without old namespace. Race tests verify exactly one terminal record, no claim of side-effect rollback. Test Windows interrupt behavior explicitly at F5.

#### B4 — Output event reducer and quota control
**Dependencies:** B2,B3. **Implement:** immutable bounded event ledger, projection of streams, display_data, execute_result, error, clear_output(wait), update_display_data including multiple display targets; epoch-qualified display IDs; unsupported comms reported/inert. Enforce quotas, explicit truncation, bounded queues and backpressure/drain policy. **Acceptance:** compare expected reductions for synthetic streams, deferred clear, display update before/after restart and randomized batching. Real IPython display handle updates and Matplotlib image capture. Output flood does not create unbounded retained data; truncation visible, final status not silently complete evidence. Raw message transport memory limitation documented.

#### B5 — Interactive execution provenance and staleness
**Dependencies:** B1–B4,A4. **Implement:** revision-linked execution records, session sequence, execution counts, current/stale/historical output badges, source snapshot, edit-during-run detection, conservative invalidation following reorder/delete/restart, explicit clear display operation with retained history. **Acceptance:** cell output never attached to newly edited source; rerun history immutable; later outputs marked stale after predecessor edit; out-of-order run flagged, not declared reproducible; crash/restart retains completed records and marks unresolved ones interrupted. Verify B1–B5 with real native kernel integration tests.

### Campaign C — Reproducible scientific execution

#### C1 — Frozen run plans and declared parameters
**Dependencies:** A4,B5. **Implement:** versioned run plans referencing immutable document, interpreter fingerprint, ordered code IDs, input hashes, finite typed JSON parameter mapping, seed declarations, time/output budgets and error policy. Approval binds digest/environment/root. Provide safe explicit parameter object at start of fresh kernel and helper to record NumPy/Python seeds; no interpolation of arbitrary user strings into source. **Acceptance:** parameter and input changes alter plan digest; worker paths/timestamps do not; quotes/newlines in parameters stay data; reject invalid/nonfinite parameters, tampered inputs, unapproved source edits and environment change. Demonstrate deterministic seeded example; label unspecified RNG sources.

#### C2 — Fresh-kernel run-all engine
**Dependencies:** C1,B1–B4. **Implement:** fresh isolated kernel process per run, top-to-bottom code order with Markdown/raw skipped, capture every attempted/unattempted cell, default stop-on-error and explicit continue policy. Respect per-cell and campaign time budgets; no auto-use of interactive heap. Provide streaming status and durable output records. **Acceptance:** interactive mutation `x=99` cannot contaminate clean run assigning `x=2`; dependency notebook returns known result; run with first error halts later side-effect marker, continue mode executes later cells but labels run partial; timeout stops default run. Independent nbclient execution of supported fixtures with same source/environment confirms cell values and statuses, not merely wrapper parity.

#### C3 — Environment and input provenance
**Dependencies:** C1,C2. **Implement:** whitelist interpreter version/platform/package inventory, resolved package fingerprints, declared input file metadata and raw hashes, original notebook hash, explicit working directory policy, run-start/end environment capture where practical. Ingest copies into artifact store before execution, verify staged copies. No automatic environment capture of secrets or recreation via package install. **Acceptance:** altered input detected before run; same logical input in different path compares by declared mapping; changed dependency/interpreter flagged on replay; no secret-like environment variable appears in default manifest; file with Unicode name works on both OSs. Explicit warning that arbitrary code may read undeclared inputs or mutate environment.

#### C4 — Verification, comparison and clean replay
**Dependencies:** C2,C3,B4. **Implement:** exact raw and semantic comparison, typed numerical outputs/tolerance policy, missing/nonfinite/status/shape checks, per-cell divergence report, fresh authorized replay with environment check. Unsupported rich data incomparable, not equal. Provide output comparisons for canonical JSON and text, exact image digests, optional qualified numeric arrays. **Acceptance:** independent hand values at tolerance boundary, one-ULP differences, integer >2^53, bool vs number, shape mismatch, stale output and error vs success; deliberate nondeterministic notebook diverges; fresh seeded notebook agrees; modifying source/input cannot be hidden by tolerance. Report truncation and environment mismatch explicitly.

#### C5 — Scientific execution gallery and oracle gate
**Dependencies:** C1–C4. **Implement:** executable real examples covering linear systems, integration, oscillators, FFT, ODE, regression, symbolic manipulation, images, deterministic random sampling, data loading and exceptions. Provide original licensed fixtures and expected outputs with assumptions. Add independent reference calculations and oracle nbclient runner for standard notebook semantics. **Acceptance:** all core examples validate and execute offline; documented intentional failure example fails correctly; numerical values independently checked; exact vs tolerance comparison labels correct. No gallery may merely display precomputed results. Record baseline runtimes for later F4, not premature speed claims.

### Campaign D — Scientific output, documentation and interchange

#### D1 — Safe Markdown, mathematical text and code presentation
**Dependencies:** A3,B4. **Implement:** locally packaged Markdown parser with HTML disabled/sanitized, math rendering with safe options, headings, lists, tables, code fences, safe links and local bounded attachments. Raw cells rendered as escaped text. Provide source/preview toggles, keyboard access and accessible math fallback. **Acceptance:** nested Markdown and formulas render, Unicode and invalid LaTeX handled, scripts/events/javascript links/remote images/HTML and active SVG do not execute or fetch; imported output trust flag cannot bypass rules; malicious markdown test uses sentinel and browser request interception.

#### D2 — Rich scientific output renderer
**Dependencies:** B4,D1. **Implement:** escaped stdout/stderr/traceback, bounded JSON explorer, safe table view, validated image display with zoom and download, static SVG safe subset or rasterized fallback. MIME selection deterministic; preserve unsupported payload inertly, explain limitations. Provide text fallback for every admitted output type. **Acceptance:** actual NumPy/Matplotlib/pandas notebook yields text, table or safe fallback, PNG and error; compare numeric displayed values with output records; malformed image, huge pixel dimensions and invalid JSON fail safely; no script execution from MIME. Test display updates and deferred clears in browser.

#### D3 — Notebook comparison and revision navigation
**Dependencies:** A4,B5,C4. **Implement:** align cells by ID, detect added/deleted/moved/type/source/metadata/output changes; unified text diff and summary, side-by-side output comparison with provenance; restore selected historical content as new revision. Distinguish imported outputs from actual runs. **Acceptance:** move does not appear as unrelated delete/add; duplicate content different IDs distinct; Unicode and blank lines preserved; stale output not falsely compared as current; restoring history preserves all earlier revisions. Diff algorithm bounded with fallback for huge lines.

#### D4 — Export notebook, script and static publication
**Dependencies:** A3,D1,D2,C3. **Implement:** validated `.ipynb` export, Python script with deterministic cell markers and comments for Markdown/raw, report HTML containing sanitized local render, provenance, outputs and failure summaries; self-contained with licensed embedded assets or static math. IPython magic export explicitly unsupported/plain text if not executable as ordinary Python; no silent transformation. **Acceptance:** nbformat independent validator; script fixture executed explicitly yields same known scalar, unsupported magics noted; static report opens offline and shows errors and staleness; no remote requests or executable imported payload. Preserve raw vs normalized distinction.

#### D5 — Portable evidence bundles and archive integrity
**Dependencies:** C4,D3,D4. **Implement:** ZIP manifest with version, document, original import, run plan, actual records, declared inputs, output blobs, reports and hashes; deterministic logical manifest independent of zip timestamps. Safe bounded verifier/importer, no execution during integrity check; explicit replay requires renewed approval. **Acceptance:** tamper any input/output/manifests causes failure; traversal, duplicate entries, symlink, case collisions, excessive ratios/size rejected; roundtrip into fresh project retains IDs/statuses/hashes; imported notebook remains inert; independently replay deterministic fixture. No bundle contains live connection credentials or automatic executable hooks.

### Campaign E — Editable scientific notebook workstation

#### E1 — Local workbench and complete editor
**Dependencies:** A5,B5,C2,D1,D2. **Implement:** loopback server and packaged browser UI, document list within selected project, editable ordered cells, insert/delete/duplicate/reorder/type switch, source/preview, undo/redo for bounded edits, search, line navigation, keyboard focus, clear dirty state and accessible confirmations. Shared API validates edits and revisions. **Acceptance:** actual browser creates notebook, types multiline Python, runs it, saves, reloads and reorders; UI/SDK/CLI digest parity; stale edit conflict displayed with recovery path. No unapproved path traversal, cross-origin mutation, imported HTML execution or startup network activity. Test keyboard operation without mouse for core actions.

#### E2 — Interactive execution controls and outputs
**Dependencies:** E1,B1–B5,D2. **Implement:** approved environment chooser, start/interrupt/restart/shutdown, run selected/run below/run all with explicit semantics, queue status, incremental output, elapsed time, stop-on-error and clear display, stale badges, scroll/focus and accessible error summaries. Distinguish clean and interactive modes prominently. **Acceptance:** native browser executes stateful two-cell notebook, sees real figure and traceback, interrupts long cell, restarts and observes missing prior variable; edits during execution produce stale indicator; refresh restores session state view without starting new execution. Assert actual result artifacts equal SDK records.

#### E3 — Research plan, replay and artifact UI
**Dependencies:** E1,C1–C4,D5. **Implement:** visual parameter/input manifest editor, explicit approval dialog, clean-run progress, input integrity checks, comparison/tolerance report, output and evidence downloads. Disable unsupported actions with reason; keep run failures visible. **Acceptance:** browser imports declared local CSV, freezes plan, runs known numeric result in fresh kernel, compares against rerun, changes parameter and detects divergence; downloaded ZIP verified via CLI; no silent install or remote data upload. Approval invalidated by revision change.

#### E4 — Autosave, history, recovery and project management
**Dependencies:** E1,E2,D3,A4. **Implement:** revision timeline, diff and restore UI, autosave journal, explicit recovery dialogue, bounded workspace artifact explorer with safe downloads, project diagnostics and disk quota. Clean shutdown and recovery views. **Acceptance:** browser edits without manual save, simulate service restart, recover journal only on explicit choice; previous saved version intact; concurrent tab conflict does not lose either draft; cancelled run and prior successful outputs survive restart; corrupted reference shown as failure. No implicit live Python restoration.

#### E5 — Guided scientific examples and workstation gate
**Dependencies:** E1–E4,C5. **Implement:** at least 18 editable offline notebooks, grouped by domain and workflow, actual source, explanatory Markdown, units where relevant, expected numeric references, seeded and deliberate failure cases. Integrated search, quick start and accessible help for trust, environments, stale results and reproducibility. **Acceptance:** gallery schema validates all, each executes with declared expected status, references checked; representative native browser flows for editing, plotting, interruption, recovery, clean replay and export; verify keyboard controls, responsive layout and no external fetch. Include actual screenshots, not mockups, in F4 evidence.

### Campaign F — Evidence, packaging and release qualification

#### F1 — End-to-end scientific and interchange verification
**Dependencies:** E5,D5. **Implement:** test harness spanning SDK/CLI/browser and independent nbformat/nbclient, property tests for identity and event reducers, numeric fixtures, cross-version notebook roundtrip and archive replay. Preserve negative results and counterexamples as regression fixtures. **Acceptance:** all mandatory example families run from installed package; native independent oracle checks ordered results, error status and rich MIME classes; semantic ZIP replay; no asserted full Jupyter extension compatibility. Every hard criterion has named test or reproducible inspection evidence, not just a generic CI badge.

#### F2 — Security, recovery and resource adversarial qualification
**Dependencies:** F1,B3,D5. **Implement:** threat model and abuse test suite: untrusted import, stale approvals, origin/host/CSRF, path containment, archive bounds, active MIME, huge outputs, dead kernel, cancellation races, crashed service, disk errors, stale epochs and orphan artifacts. Fuzz parsers/reducers with bounded inputs. **Acceptance:** synthetic malicious notebook never executes on open, remote requests blocked by rendering, no credential leakage in report, real timeout/interruption and cleanup under supported cases, recovery preserves completed results; document explicitly that approved arbitrary local Python is not confined. Do not weaken security to make browser tests green.

#### F3 — Native packaging and offline qualification machinery
**Dependencies:** F1,F2,A1. **Implement:** wheel builder, platform-specific resolved dependency inventories, clean no-index install from pre-acquired wheelhouse, smoke from outside checkout, browser test setup, CI scripts for Ubuntu/Windows × Python 3.11/3.12. Capture executable paths, logs, manifests, versions, checksums and screenshots. Test offline service and examples with request routing/network guards that permit local kernel IPC; external browser acquisition separate from runtime. **Acceptance:** qualification procedure itself works in scoped development environment and includes all four matrix definitions, release gates for missing browser/kernel test rather than skips. Native full matrix executed at F5. Do not claim OS-wide egress isolation or redistributable installer.

#### F4 — Performance, documentation and rights
**Dependencies:** F1–F3. **Implement:** benchmark script for notebook import/diff, kernel startup, many small cells, output reduction, render/export, save/recovery and clean replay. Three or more repeats after parity verification, raw timings, environment, CPU/thread counts, peak memory where available; separate process RSS from Python allocations. Produce graphical README with actual scientific outputs and actual UI screenshots, architecture diagrams, install/usage/trust notes, license, third-party notices and asset inventories. **Acceptance:** run benchmarks and preserve raw results linked to SHA, no performance claim without matching workload; document known limits and licensing review scope; verify README links/assets and example commands. Record historical revision if later changes occur.

#### F5 — Exact-SHA mandatory release gate
**Dependencies:** F1–F4. **Implement:** audit all 30 packages, freeze release candidate, execute full matrix only at final qualification, independent reruns and adversarial gates; publish closure ledger, release notes, report, checkpoint and evidence manifests. **Acceptance:** four native jobs pass installed-wheel, real kernel lifecycle, notebook fixtures, native browser, interruption, clean replay and offline checks; no required test skipped. Source SHA, command, environment and artifact hashes observed; repair failures and rerun affected final matrix at new source SHA. Any blocked criterion remains BLOCKED, never blanket verified. Docs-only descendant may reference qualified source with diff proof, not pretend wheel was built from descendant. No merge/tag or G–L execution without explicit approval.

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

## 7. Mandatory gallery and independent reference fixtures

All gallery notebooks must contain editable executable source and explanatory Markdown, not saved output masquerading as computation. On fresh execution each fixture has expected status and independent numerical or behavioral reference. For mathematical comparisons below, qualify an appropriate tolerance for the actual algorithm; the given bounds are proposed acceptance thresholds for well-conditioned float64 cases, not general error guarantees. Do not silently relax thresholds. Preserve reference source, command, environment and output hashes in the repository. User can change parameters without modifying the engine.

| Gallery ID | Domain and experiment | Reference and acceptance |
|---|---|---|
| NB01 | Notebook state and order | `x=2`, then `x=x+3`, then `x` yields 5 on clean run. Rerunning middle cell in same session yields 8; fresh run again 5. Show history and explain state. |
| NB02 | Linear algebra | Solve [[3,1],[1,2]] x=[9,8]; exact solution [2,3], residual infinity norm <= 1e-12; show matrix dimensions. |
| NB03 | Eigenvalues | Symmetric matrix [[2,1],[1,2]] eigenvalues 1,3; orthonormal eigenvectors and residual; compare invariant subspaces/sign-independent vectors, not sign-specific raw values. |
| NB04 | Numerical integration | Integrate x^2 on [0,1]; exact 1/3; Simpson rule with valid even subdivisions and SciPy quadrature, error <= 1e-10 for this polynomial. |
| NB05 | Harmonic oscillator | x(t)=2 cos(3t), v=-6 sin(3t), mass=1 kg, spring constant=9 N/m; energy E=18 J invariant within 1e-10 in analytic samples. Plot time in seconds. |
| NB06 | ODE | dy/dt=-2y, y(0)=3, y(1)=3 exp(-2); numerical solver with declared tolerances, abs error <= 1e-6. Preserve solver status. |
| NB07 | FFT | N=128, sampling frequency 128 Hz, sin(2π*8*t); positive-frequency peak 8 Hz and one-sided amplitude 1 (exclude DC/Nyquist double scaling), abs amplitude error <= 1e-12. |
| NB08 | Probability | Seeded uniform samples; replay exact within qualified identical RNG implementation; theoretical mean 1/2 and variance 1/12 shown as references, not hard exact sample assertions. |
| NB09 | Regression | x=[0,1,2,3], y=[1,3,5,7]; OLS slope 2, intercept 1, residual approximately zero. No inferential claim from noiseless toy observations. |
| NB10 | Symbolic calculus | Differentiate x^3 sin(x); reference 3x² sin(x)+x³ cos(x), verify symbolic difference simplifies to zero. |
| NB11 | Data table | CSV with `sample,value` rows A,1; B,2; C,3; raw SHA-256 verified; typed numeric sum 6 and mean 2; no automatic missing fill. |
| NB12 | Image and visualization | Plot known parabola on declared grid; validate PNG decode and numeric array/axis values separately. Do not use image similarity as numeric proof. |
| NB13 | Rich display updates | Display a handle with `first`, update to `second`, clear with wait then display `third`; compare current projection and immutable event ledger. |
| NB14 | Parameterized notebook | Declared a=2, b=3 gives a*b=6; changed a=4 gives 12, different plan digest; strings containing quotes/newlines remain inert data. |
| NB15 | Intentional exception | Print marker then raise ValueError; partial stdout and traceback saved; following cell not executed under default policy. Explicit continue produces partial/error run with later output. |
| NB16 | Reproducibility counterexample | Read undeclared dynamic local value or use deliberately changed input to cause detectable output divergence; no statistical reliance on chance. Show limitations of environment capture. |
| NB17 | Markdown/math/report | Headings, code fence, formula, local attachment, scientific table; export sanitized HTML and validate offline with browser. Include escaped raw cell, not executable markup. |
| NB18 | Revision and evidence | Edit a source cell, compare versions, recover old revision as new descendant, execute clean and bundle; verify ZIP and replay in a distinct project without losing history. |

Additional mandatory non-gallery adversarial fixture groups:

1. **Notebook format:** duplicate JSON key; duplicate cell ID; legacy missing IDs; unsupported format version; mixed string/list sources; CRLF and Unicode; unknown metadata and inert MIME; original raw SHA-256 differs when serialization changes but content digest agrees under declared canonicalization. Test explicit refusal for future unsupported features instead of forced downgrade.
2. **Trust:** imported notebook has code writing a harmless marker in temporary project plus fake trusted metadata and hostile kernelspec. Import/preview/diff/verify never create marker or spawn kernel. Explicit authorized execution of safe marker code only in disposable temp directory. Mutating HTTP request from invalid Origin/Host/token rejected, genuine local client accepted. Malicious HTML/Markdown includes script, event handler, SVG external reference and remote image; assert no browser sentinel or external network route. Never run actual malicious code from unknown notebooks as a test.
3. **Protocol:** message sequence `busy(A), stream(B), idle(A), execute_reply(A,ok)` retains only correlated A events; B orphan; idle alone not success. Test reverse arrival order of shell reply and idle, channel timeout, stale epoch, output before error and late asynchronous output. Synthetic event reducer must be independent of polling batch partition; use actual kernel to validate protocol assumptions.
4. **Lifecycle:** start real kernel; execute; queue sentinel; cancel sentinel; interrupt long `sleep`; timeout; kill managed kernel in disposable environment; restart; observe prior namespace absent. Distinct states retained with no automatic replay. On Windows and Ubuntu test documented termination path, capture process exit and cleanup evidence. Do not guarantee containment of arbitrary subprocess descendants.
5. **Storage:** crash injection at stage/write/rename/transaction/head boundaries, concurrent expected-head conflict, disk-full simulation, corrupt blob, orphan cleanup preview, autosave recovery and restore descendant. Prove by inspection and tests that a committed reference never points at a not-yet-written blob under supported local-filesystem assumptions.
6. **Quota:** preflight cell count/source size, malformed deep JSON, output count/text flood, giant image dimensions, ZIP duplicate/traversal/casefold collision/symlink/oversized expanded size, late output after quota. Record retained size and explicit omitted data; test bounded application memory separately from wire buffering and external kernel memory.
7. **Replay:** compare finite float, signed zero policy, integer 9007199254740993 vs 9007199254740992, Boolean vs 1, null vs 0, missing vs nonfinite, array shape/dtype, Unicode text, image hash, unsupported MIME, stale source, failed cell and truncation. For `reference=100`, `atol=0.01`, `rtol=0.001`, allowed absolute error=0.11; 100.10 passes and 100.12 fails. Boundary comparison must use a documented floating policy, not arbitrary widening.
8. **Browser and offline:** native browser edits and executes notebooks, verifies real outputs, saves/reloads, interrupts, imports untrusted document without execution, runs clean parameterized plan, exports verified bundle and safe HTML. Capture actual screenshots; route all requests except explicitly allowed loopback to test failure. Kernel scientific fixtures require no external input or network; do not describe this as isolation of arbitrary Python.

## 8. Benchmark and release evidence plan

Run workloads on declared reference CPU/environment with pinned versions, warmup policy, repeat count >=3 and raw data. Record wall time, process CPU time where meaningful, Python allocation peak and process RSS when supported (separately report service, kernel and browser). Report whether disk cache is warm, thread counts and data sizes. Compare semantic results before timing; output capture cannot be skipped simply to improve latency. These are workloads to measure, not claims about current performance or mandatory hardware speed guarantees.

| Workload | Fixed workload / measurement | Correctness gate |
|---|---|---|
| Import | 1,000 cells, 1 MiB source, 5 MiB admitted outputs | cell/order/source digest parity with nbformat |
| Kernel start | 3 fresh starts from approved venv | real handshake, `2+3`, shutdown and no leaked managed kernel |
| Small-cell throughput | 100 cells increment `x`, capture results | ordered results 1..100 and final x=100 |
| Output projection | 10,000 bounded events, mixed display updates and streams | exact oracle projection and ledger order |
| Scientific run | 128-point FFT, ODE, 128x128 well-conditioned SPD solve, PNG | known peak, analytical ODE, scaled residual and validated image |
| Save/diff | 1,000 cells, change 10 IDs' sources and move 5 | exactly correct change classification, unchanged cell identities |
| Export/replay | 18-gallery bundle and report; fresh independent run | semantic result/status/manifest parity and declared failures |
| Recovery | 100 completed records + one interrupted write and unsaved draft | committed evidence intact, draft recoverable, interrupted explicit |

Suggested scaled residual for linear solves: `||Ax-b||∞/(||A||∞||x||∞+||b||∞)` when denominator is positive, absolute residual otherwise. Use seeded SPD construction `A=M.T@M+n*I` with fixed dimensions and stored generator parameters. Do not assert condition number from construction alone; measure and report. Record benchmark source SHA; later source changes invalidate performance attribution unless rerun or justified separate unchanged benchmark revision. Historical results remain in archive.

## 9. Development and qualification discipline

### 9.1 Execution sequence

- Inspect actual repository, branch, README, instructions, package files, CI, existing functionality and evidence. If empty, initialize only the authorized target. Do not overwrite validated existing work without explicit reason and regression tests. Create a development branch from verified main or use verified legitimate successor; record origin SHA. No main merge or tag under this specification alone.
- Core-code-first: A document and persistence, B actual kernels and outputs, C reproducibility, D rendering and exchange, E genuine UI, F evidence and release. Tests demonstrate functionality but are not a substitute for functionality. Implement incrementally in dependency order, preserving prior contracts and negative results. Keep scoped development CI low-cost, selecting affected modules and one native environment; full native matrix at F5 and L5 only except justified targeted platform repair. Do not disable required checks, weaken validation or convert failures into skips for green badges.
- On every verified increment commit coherent changes and update CHECKPOINT.md with branch/head, packages and evidence, next dependencies, known limits and failed runs. Prefer independent mathematical oracles, upstream interchange validators and native real-kernel tests over same-code parity alone. Execute actual tools when available; distinguish unavailable capabilities and proposed tests.
- All 30 initial packages must be individually qualified. State register: OPEN, IMPLEMENTED_UNVERIFIED, VERIFIED, BLOCKED, USER_ACCEPTED_DEVIATION. User acceptance must be explicit, not inferred from silence. A package cannot be VERIFIED solely from a broad CI success. Map every acceptance anchor to exact test/inspection evidence, command, environment and source SHA. Preserve any skipped optional path with its reason and avoid claiming unsupported functionality. A required feature missing is BLOCKED, not optional by agent decision.
- F5 freezes exact candidate SHA and full Ubuntu/Windows × Python 3.11/3.12 matrix, from clean wheel installed outside source tree. Separate dependencies acquisition from no-index installation and offline runtime. Execute real kernels and Chromium browser with local asset checks; mandatory tests do not skip. Repeat critical independent scientific and protocol fixtures. Record artifacts with SHA-256, native wheel, resolved dependency inventory, XML logs, screenshots and reports. If actual binary artifacts cannot be downloaded, disclose which evidence was inspected (logs/manifests vs artifact bodies). Docs-only descendants can refer to qualified source with diff proof; do not assert identical wheel bytes if not rebuilt. No fictitious performance or certification claims.

### 9.2 Required repository deliverables

`README.md` graphical scientific outputs and actual UI screenshots, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `AGENTS.md`, `CLAUDE.md`, `pyproject.toml`, qualified constraints/lock files, `src/aethernotebook/`, examples, tests, scripts, `.github/workflows/`, `docs/MASTER_HANDOFF_V1.md` (this exact specification), `docs/ADVANCED_ROADMAP.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY_AND_TRUST.md`, `docs/NOTEBOOK_FORMAT.md`, `docs/EXECUTION.md`, `docs/REPRODUCIBILITY.md`, `docs/INSTALL.md`, `docs/REQUIREMENTS.md`, `docs/QUALIFICATION_REPORT.md`, `docs/RELEASE_NOTES.md`, `docs/evidence/`, `CHECKPOINT.md`.

README should clearly explain deliberate differentiation from JupyterLab rather than claiming superior performance or complete plugin compatibility. Include actual gallery plots and native UI screenshots, scientific workflow diagram, installation on both OSs, Python version support, trust warning (arbitrary local Python), quick start, interactive vs clean run and replay, artifact portability, known limits and advanced roadmap. No misleading mockups presented as actual output. Static conceptual illustrations allowed if labeled. License chosen with user authority and rights review; include runtime/assets notices and upstream attribution. No credentials in screenshots, logs or bundles. No public release/version tag before explicit approval.

### 9.3 Requirement and checkpoint templates

Register row: `ID | dependency IDs | exact acceptance criterion | state | implementation paths | test/inspection command | source SHA | environment | result | artifact link/hash | blocker/limits`. Multiple rows per package when necessary. Package status equals weakest mandatory criterion. Initialize all 60 OPEN, and preserve G–L as OPEN after F5. Append evidence without erasing failures.

Checkpoint: date; repository/branch/main origin/head; last exact tested SHA; completed and remaining package IDs; active test commands; observed CI run links/status; failed paths; actual evidence artifacts; current security and scientific assumptions; next executable package and dependency check. Never claim background work or promise unexecuted completion. If tooling/session prevents continuation, commit verified increments and handoff durable remaining work.

### 9.4 Suggested AGENTS.md

```
# AetherNotebook agent contract
Read docs/MASTER_HANDOFF_V1.md and CHECKPOINT.md before work.
Preserve notebook source and cell IDs, immutable revisions and evidence.
Use real Jupyter kernels via supported libraries; never execute on import.
Approved Python runs with local user rights; no sandbox or OS-offline claims.
Never trust imported kernelspec, HTML, MIME, or project metadata as authorization.
Use one shared SDK/CLI/browser service; no mock scientific outputs.
Default clean runs stop on first error; preserve partial outputs and all failures.
No automatic replay, package acquisition, arbitrary file serving or remote access.
Keep core independent of every other Aether repository.
Run scoped CI during development; complete exact-SHA native matrix at F5/L5 only.
Record actual commands, environment, SHA, status and hashes; no fabricated evidence.
Do not start G–L, merge or tag without explicit authorization.
```

### 9.5 Suggested CLAUDE.md

```
Follow AGENTS.md and the master specification; recover the verified checkpoint.
Core-code-first: document invariants, real kernel lifecycle, reproducibility, UI.
Preserve scientific behavior and trust boundaries; do not weaken gates for CI.
Use independent nbformat/nbclient and analytical fixtures where appropriate.
Challenge message races, stale results, import/preview safety, and crash recovery.
Treat interactive Python state as non-recoverable unless explicitly replayed.
No blanket assertions of compatibility, security, reproducibility or performance.
Preserve history and all 30 advanced packages; no autonomous main merge or tag.
```

## 10. Starting prompt for a fresh implementation session

Execute the attached AetherNotebook Master Implementation Handoff v1.0 end to end.

Activate Trillion Protocol.

Use @UCS-Pro R7, @Trillion Developer++, @Algorithm Foundry, @Cognitive Expansion Operator v2.0, @OmO Controller, @Aether Synthesis, Adversarial Reviewer, Assurance Kernel and any other relevant available skills.

Target repository: https://github.com/SaridakisStamatisChristos/AetherNotebook

Inspect the actual repository, current branch, existing code, instructions and CI. Implement Campaigns A–F in full, covering all 30 subcampaigns A1–F5 in their specified dependency order.

Follow our core-code-first philosophy. Reuse mature libraries, particularly nbformat, jupyter_client, ipykernel, nbclient and qualified numerical libraries. Deliver a genuinely usable local-first, offline, CPU-capable notebook workstation on native Windows and Ubuntu with Python SDK, CLI, editable code/Markdown/raw cells, real local kernel execution, rich scientific outputs, revision history, clean-kernel execution, explicit parameter/input provenance, safe notebook interchange and portable research bundles.

Preserve exact source, stable cell identity, message correlation, kernel epochs, immutable execution evidence, explicit failure states, staleness and numerical reproducibility. Never execute imported notebooks or trust imported kernelspec/HTML/MIME automatically. Explicitly approved local Python is arbitrary code with user permissions, not sandboxed. Keep rendering inert and browser/service loopback-only. Do not claim exactly-once execution, state rollback, restored Python heap or complete capture of arbitrary Python dependencies.

AetherNotebook must remain independently installable, without mandatory dependencies on any other Aether repository, GPU, cloud or remote notebook service. Work autonomously; implement missing functionality, not merely tests. Execute scoped CI during development, repair real failures, commit verified increments and maintain durable checkpoints.

Execute full native release qualification at F5. Verify all 30 mandatory subcampaigns individually and provide the complete requirement and evidence register. Include a graphical README using actual scientific outputs and UI screenshots, architecture diagrams, a suitable license, third-party notices, reproducible examples and benchmark evidence. Preserve this complete master specification and all 30 advanced G–L subcampaigns in the repository.

Do not start G–L, merge to main or create a release tag without explicit approval. Do not return prematurely while executable work remains. Never claim unavailable plugin execution or unobserved evidence.

## 11. Design status

This handoff specifies proposed architecture, boundaries, resource limits, sample fixtures and acceptance criteria. The architecture reuses established upstream formats/protocols; exact dependency compatibility, implementation behavior, performance, native browser usability and security posture await actual implementation and qualification. All 60 packages are initially OPEN. No repository action was taken to prepare this handoff. No claim is made of general Jupyter ecosystem compatibility or security isolation of user code. The advanced scope deliberately avoids mandatory external kernels, execution of imported active widgets, or automatic package acquisition. Any deviation requires evidence and explicit approval where it changes mandatory behavior.
