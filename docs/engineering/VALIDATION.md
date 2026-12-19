# AeroSim Engineering Validation & Provenance Standard

## 1. Strict Data Provenance Separation
AeroSim tags all aerodynamic quantities with one of four provenance classes:
1. `THEORETICAL` — Analytical equations ($F_d = \frac{1}{2}\rho C_d(\psi) A V_r^2$, moist-air density, vector wind decomposition).
2. `NUMERICAL_CFD` — Genuine OpenFOAM (`simpleFoam` / `pimpleFoam`) Navier-Stokes solver outputs validated against residual convergence, tail $C_d$ stability, and `checkMesh` quality thresholds.
3. `EXPERIMENTAL` — Direct load-cell / wind-tunnel balance force measurements or road-load coast-down extraction (never claiming GPS + anemometer alone directly measure aerodynamic force).
4. `AI_PREDICTED` — Machine learning surrogate predictions with explicit applicability domain warnings, uncertainty bounds, and dataset provenance (`SYNTHETIC_DEV` vs `VALIDATED_CFD` / `EXPERIMENTAL`).

## 2. Coordinate System Convention
- Vehicle frame: `+X` forward, `+Y` starboard (right), `+Z` upward.
- Wind bearing $\theta_w$: meteorological angle FROM which wind blows ($0^\circ$ = headwind, $90^\circ$ = starboard crosswind, $180^\circ$ = tailwind).
- Relative air velocity: $\mathbf{V}_{rel} = \mathbf{V}_{vehicle} - \mathbf{V}_{wind}$.

## 3. CFD Benchmark Reference
See `cfd/validation/ahmed_body/README.md` and `ahmed_body_25deg.geo` for the 25° slant Ahmed body wind-tunnel validation target ($C_d \approx 0.285 - 0.299$).
