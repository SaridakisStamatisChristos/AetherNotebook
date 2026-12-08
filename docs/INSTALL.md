# Installation and native qualification

Python 3.11 or 3.12, x86-64, Ubuntu 24.04 or native Windows. Target environments are not claims of qualification until the exact-SHA native report passes.

Ubuntu:
    python3.12 -m venv .venv
    . .venv/bin/activate
    python -m pip install ".[science]"

Windows PowerShell:
    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install ".[science]"
    .\.venv\Scripts\aethernotebook.exe doctor --json

No runtime Node.js, external Jupyter server, GPU, cloud or other Aether repository is necessary. Scientific extras enable all gallery dependencies. Run aethernotebook doctor --json and aethernotebook --project research serve. Open only the local capability URL and never share it.

For offline installation, on a machine matching the target platform and Python, first acquire the wheel and dependencies using scripts/qualify.py acquire. Copy the wheelhouse to the offline target, create a fresh venv, then use pip install --no-index --find-links WHEELHOUSE "PATH_TO_AETHERNOTEBOOK_WHEEL[science]". The qualification script records SHA-256 for each acquired wheel and actual installed dependency versions. Dependency acquisition and Chromium installation for browser tests are separate from offline runtime. No automatic dependency acquisition occurs in the application. Browser test Chromium is a development dependency, not an installed service requirement.

Qualification commands: python scripts/qualify.py acquire, python scripts/qualify.py install, python scripts/qualify.py test --scope full. Run from a checkout with build==1.2.2.post1 installed. Tests execute from outside the source tree against an isolated installed wheel; missing required tests or skipped tests fail qualification. Offline browser route tests reject external requests; they are not a claim that arbitrary user Python is network isolated.
