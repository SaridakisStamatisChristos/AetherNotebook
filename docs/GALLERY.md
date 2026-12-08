# Scientific gallery

All 18 notebooks are original MIT-licensed source fixtures, packaged in the wheel and editable. Opening is inert. Explicit clean-run approval is required; the science extra provides dependencies. `gallery.open_example` returns the revision and declared plan defaults. References are analytical, hand calculated, or stated statistical checks; exact seeded replay and tolerance checks have distinct semantics. Scoped CI records per-example runtimes in JUnit properties (not performance claims).

- **NB01 — State and execution order** (Foundations): A fresh kernel assigns x=2, adds 3 and returns 5; repeated interactive increment returns 8.
- **NB02 — Linear system** (Linear algebra): Solve a symmetric positive definite 2×2 system. The hand solution is (2,3).
- **NB03 — Symmetric eigenvalues** (Linear algebra): Eigenvectors (1,−1) and (1,1) have eigenvalues 1 and 3. Orthogonality residual should vanish.
- **NB04 — Quadrature of x²** (Numerical methods): Integrate x² on [0,1]. Antiderivative gives 1/3; Simpson is exact for quadratic polynomials.
- **NB05 — Harmonic oscillator** (Physics): Unit mass, angular frequency 3 rad/s, amplitude 2 m. Energy E=(v²+9x²)/2=18 J.
- **NB06 — Exponential decay ODE** (Numerical methods): Solve dy/dt=−2y with y(0)=1 to t=1 s; analytic y=e⁻².
- **NB07 — FFT frequency recovery** (Signal processing): Sample a unit-amplitude 8 Hz sinusoid at 128 Hz for one second. Exact FFT peak: 8 Hz, amplitude 1.
- **NB08 — Seeded uniform samples** (Statistics): PCG64 seed 42. A finite sample approximates theoretical mean 1/2 and variance 1/12; exact replay uses the same generator and environment.
- **NB09 — Linear regression** (Statistics): Fit y=2x+1 to exact data; slope 2, intercept 1.
- **NB10 — Symbolic derivative** (Mathematics): Differentiate x³+2x and integrate the derivative. At x=2 derivative is 14.
- **NB11 — Declared CSV input** (Data science): Load the declared local CSV containing 1,2,3; sum 6 and mean 2. Input path is supplied by the frozen plan.
- **NB12 — Scientific plot** (Visualization): Plot y=x² on a known grid. The maximum is 4, minimum 0.
- **NB13 — Display update and deferred clear** (Workflows): Update a display, then clear it on the next output. Immutable events retain prior evidence.
- **NB14 — Parameterized multiplication** (Reproducibility): Frozen parameters a=2,b=3 yield 6; change a to 4 to obtain 12.
- **NB15 — Intentional failure** (Workflows): The first cell raises a known ValueError after printing a marker. Default stop policy skips the last cell.
- **NB16 — Input identity and divergence** (Reproducibility): Read a declared immutable text input. Replacing the input changes the plan digest.
- **NB17 — Markdown and mathematical notes** (Mathematics): A report with Unicode, a formula and a table. $E=mc^2$.

| x | x² |
|---|---|
| 2 | 4 |
- **NB18 — Revision and evidence workflow** (Reproducibility): Sum a short sequence, then export its run evidence and replay in a fresh project.
