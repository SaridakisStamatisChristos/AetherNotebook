# Security and trust boundary

AetherNotebook is a local research tool, **not an execution sandbox**. Explicitly approved Python executes with the current user's filesystem, network, process and credential permissions. Only run code and interpreters you trust. A fresh kernel is a fresh Python process, not an isolation boundary. Do not expose the workbench through a reverse proxy or public interface.

| Boundary | Defense | Residual risk |
|---|---|---|
| Imported notebooks | Inert JSON and nbformat validation; original bytes stored; no imported kernelspec launch | Source may be harmful if explicitly approved |
| Interpreter | Explicit local executable registration/probe and fingerprint; generated Jupyter launch specification | Executables and installed packages must be trusted |
| Browser | Loopback binding, exact Host and Origin, random capability, CSP, no external scripts/fonts, no arbitrary path endpoint | Local processes and user-approved code are privileged |
| Output | Escape text; HTML/JS/custom MIME inactive; validated raster; restrictive static SVG; Markdown HTML off; sandboxed display frames | Rendering budgets are not OS resource limits |
| Storage | SQLite transaction, immutable hash-addressed blobs, CAS heads, journals and explicit recovery | Hashes are integrity evidence, not authenticity or signatures |
| Evidence ZIP | No extraction to arbitrary paths; size/count/ratio limits, portable names, no duplicate/symlink entries; hash validation | A malicious author can create a self-consistent bundle; external report content remains untrusted |
| Execution | Serial requests, parent message and epoch correlation, terminal evidence, explicit interrupt/restart, no automatic replay | Kernel can ignore interruption, spawn processes, read undeclared inputs |
| Provenance | Whitelisted environment inventory and explicit input copies/hash observations | Approved Python can print secrets or mutate environment; no universal redaction |
 
Do not distribute raw outputs containing credentials. Treat the private launch URL as a capability; it is printed only for an explicitly requested no-browser launch. Normal launch prints the origin, not the token. No imported HTML is executed, including trust metadata from Jupyter. Only regenerate reports from validated data. Do not open an arbitrary report extracted from an untrusted ZIP.

Regression anchors: tests/test_a3.py, test_a4.py, test_b2.py through test_b5.py, test_c3.py, test_d1.py, test_d2.py, test_d5.py, test_e1.py, test_e4.py, test_f2.py. Native verification status is recorded separately; this document is a threat model, not a penetration-test certification.
