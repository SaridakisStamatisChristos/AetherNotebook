# Scoped observation — A1–A3

Source d80698f35b89808e5bf5e57c98ac3b9e0f440d1f, [run 48093043381](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48093043381), job 147571590664, Ubuntu CPython 3.12.16.
- pip install .[test], python -m build --wheel, force-reinstall wheel, pip check: passed.
- Import outside checkout resolved to installed site-packages/aethernotebook/__init__.py, CLI doctor passed.
- python -m pytest -q --junitxml=tests.xml: 14 passed in 0.17s. Tests A1–A3 included.
- pip freeze captured; artifact 16181528360, runner-reported ZIP SHA-256 19d6696bb18886c6ac0360d5f3912d33205920568a391547fe1bc791fa81a45a. Logs inspected, artifact bodies not yet inspected. No native Windows/3.11 or offline wheelhouse claim.
