# Third-party notices and rights

Original AetherNotebook source, examples, diagrams, HTML/CSS/JavaScript are MIT-licensed; see LICENSE. User-authored notebook content remains its author's property. There are no vendored remote browser scripts, fonts or runtime CDN assets. The local MathText renderer uses Matplotlib and the installed Matplotlib fonts, subject to their own upstream license terms.

Direct dependencies (license families from upstream package metadata, to be reconciled with the resolved inventory captured in native CI):

| Library | Purpose | Upstream project |
|---|---|---|
| nbformat | Notebook validation | https://github.com/jupyter/nbformat |
| jupyter-client | Kernel protocol | https://github.com/jupyter/jupyter_client |
| ipykernel | Local Python kernel | https://github.com/ipython/ipykernel |
| Pydantic | Typed validation dependency | https://github.com/pydantic/pydantic |
| markdown-it-py | Local Markdown parser | https://github.com/executablebooks/markdown-it-py |
| Pillow | Image decoding | https://github.com/python-pillow/Pillow |
| Matplotlib | Scientific rendering and MathText | https://github.com/matplotlib/matplotlib |
| NumPy, SciPy, pandas, SymPy | Scientific examples | https://numpy.org/ · https://scipy.org/ · https://pandas.pydata.org/ · https://www.sympy.org/ |
| nbclient, pytest, Playwright, build | Development/qualification | https://github.com/jupyter/nbclient · https://pytest.org/ · https://playwright.dev/ · https://pypa-build.readthedocs.io/ |

Dependencies are installed as separate upstream wheels; retain their original notices and license files. The project does not redistribute a combined dependency bundle or Chromium binary. The qualification wheelhouse is an acquisition artifact, not a public release. Native resolved inventories and wheel hashes are recorded in CI evidence; package metadata is evidence of declared license, not a legal opinion or substitute for upstream license texts. No signing or certification is asserted.
