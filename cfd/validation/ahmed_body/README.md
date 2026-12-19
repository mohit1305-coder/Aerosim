# Ahmed Body CFD Benchmark Validation (25° Slant Angle)

## Purpose
Before validating complex production vehicles, AeroSim benchmarks its OpenFOAM `simpleFoam` (`kOmegaSST`) workflow against the standard **Ahmed et al. (1984) / Lienhart & Becker (2003)** 25° rear-slant bluff body experiment.

## Reference Geometry & Operating Point
- Length $L = 1.044\text{ m}$, Width $W = 0.389\text{ m}$, Height $H = 0.288\text{ m}$
- Ground clearance $c = 0.050\text{ m}$
- Frontal area $A = W \times H = 0.1120\text{ m}^2$
- Freestream velocity $U_\infty = 40.0\text{ m/s}$ ($Re_L \approx 2.78 \times 10^6$)
- Published wind-tunnel benchmark drag coefficient: **$C_d \approx 0.285 - 0.299$**

## Mesh Independence Study Protocol
Run `coarse` (base 0.12 m), `medium` (base 0.06 m), and `fine` (base 0.035 m) presets and verify:
1. $y^+$ wall treatment within target range ($30 < y^+ < 150$ for wall functions or $y^+ \approx 1$ for resolved boundary layer).
2. Final 100-iteration standard deviation $\sigma(C_d) < 0.005$.
3. Residual targets: $p < 10^{-4}$, $U < 10^{-5}$, $k/\omega < 10^{-5}$.
4. Mesh quality: max non-orthogonality $< 70^\circ$, max skewness $< 4.0$.
