# Table 4 reproduction (ours vs paper) — 43/45 runs

Scale: HV x1e5, EU x1e2; SP x1e4 (Humanoid), x1e2 (Hopper), x1e3 (Ant).
Ours = mean +/- std over completed seeds; COLLAPSED marks cells where any
seed's front has <=1 unique point (paper's 0* = collapse).
Setup: pinned code @ a119ee1a, 1.5e6 steps, 5 seeds, lambda_div=1.0 / alpha=0.1
(pinned-code values), normalize_observations=True (paper). Missing: Ant
no_diversity seeds 4,5.

| Env | Metric | Cond | Ours | Paper |
|---|---|---|---|---|
| mo-hopper-2d-v4 | HV | full | 1.15 ± 0.06 (n=5) | 1.30 ± 0.03 |
| mo-hopper-2d-v4 | HV | no_lsw | 0.97 ± 0.18 (n=5) | 1.23 ± 0.03 |
| mo-hopper-2d-v4 | HV | no_diversity | 1.07 ± 0.27 (n=5) | 1.22 ± 0.06 |
| mo-hopper-2d-v4 | EU | full | 2.27 ± 0.09 (n=5) | 2.47 ± 0.01 |
| mo-hopper-2d-v4 | EU | no_lsw | 2.05 ± 0.29 (n=5) | 2.38 ± 0.05 |
| mo-hopper-2d-v4 | EU | no_diversity | 2.13 ± 0.41 (n=5) | 2.42 ± 0.05 |
| mo-hopper-2d-v4 | SP | full | 0.850 ± 0.923 (n=5) | 0.260 ± 0.310 |
| mo-hopper-2d-v4 | SP | no_lsw | 0.126 ± 0.083 (n=5) | 0.080 ± 0.020 |
| mo-hopper-2d-v4 | SP | no_diversity | 2.445 ± 3.935 (n=5) | 0.040 ± 0.020 |
| mo-ant-2d-v4 | HV | full | 1.64 ± 0.18 (n=5) | 1.91 ± 0.18 |
| mo-ant-2d-v4 | HV | no_lsw | 1.86 ± 0.30 (n=5) | 1.53 ± 0.11 |
| mo-ant-2d-v4 | HV | no_diversity | 2.01 ± 0.27 (n=3) | 1.86 ± 0.07 |
| mo-ant-2d-v4 | EU | full | 2.84 ± 0.21 (n=5) | 3.14 ± 0.21 |
| mo-ant-2d-v4 | EU | no_lsw | 3.05 ± 0.30 (n=5) | 2.71 ± 0.13 |
| mo-ant-2d-v4 | EU | no_diversity | 3.26 ± 0.25 (n=3) | 3.09 ± 0.06 |
| mo-ant-2d-v4 | SP | full | 0.210 ± 0.071 (n=5) | 0.660 ± 0.400 |
| mo-ant-2d-v4 | SP | no_lsw | 0.391 ± 0.108 (n=5) | 0.180 ± 0.070 |
| mo-ant-2d-v4 | SP | no_diversity | 0.631 ± 0.337 (n=3) | 0.360 ± 0.090 |
| mo-humanoid-v5 | HV | full | 3.70 ± 0.08 (n=5) | 3.76 ± 0.11 |
| mo-humanoid-v5 | HV | no_lsw | 3.72 ± 0.06 (n=5) | 1.50 ± 0.17 |
| mo-humanoid-v5 | HV | no_diversity | 3.78 ± 0.08 (n=5) | 2.32 ± 0.05 |
| mo-humanoid-v5 | EU | full | 5.05 ± 0.05 (n=5) | 5.11 ± 0.09 |
| mo-humanoid-v5 | EU | no_lsw | 5.10 ± 0.05 (n=5) | 2.87 ± 0.22 |
| mo-humanoid-v5 | EU | no_diversity | 5.10 ± 0.06 (n=5) | 3.83 ± 0.05 |
| mo-humanoid-v5 | SP | full | 0.004 ± 0.003 (n=5) | 0.003 ± 0.001 |
| mo-humanoid-v5 | SP | no_lsw | 0.004 ± 0.002 (n=5) | 0.000 (0* collapse) |
| mo-humanoid-v5 | SP | no_diversity | 0.003 ± 0.001 (n=5) | 0.000 (0* collapse) |

## Verdict at 43/45 runs

- Full-condition fidelity: reproduces (Humanoid essentially exact; Hopper -11%, Ant -14%).
- Hopper HV/EU ordering (full best): reproduced in direction.
- Ant ordering: reversed (ablations >= full on HV/EU and SP).
- Humanoid ablation collapse (paper's starred zeros): NOT reproduced — 0 collapses in
  15 runs; no_lsw HV 3.72±0.06 vs full 3.70±0.08 (t ~= 0.5), no_div 3.78±0.08.
- Open confound: pinned code hardcodes lambda_diversity=1.0 (paper states 0.01);
  the no_lsw_paper arm (no-LSW at lambda=0.01, 5 Humanoid seeds) tests whether the
  discrepancy is a hyperparameter artifact or a falsification.
