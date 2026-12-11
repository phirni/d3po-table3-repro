# Decisive confound test: no-LSW with diversity at the paper's λ_div = 0.01

Question: the pinned code hardcodes `lambda_diversity = 1.0` (paper App. I states 0.01).
Our standard no_lsw arm keeps diversity ON at λ=1.0 — could that strong regularizer be
masking the collapse the paper reports (no_lsw → HV 1.50×10⁵, SP 0*, collapse)?

Method: condition `no_lsw_paper` = the authors' own no-LSW patch (enable
`adv_mb = w_mb * adv_mb`, neutralize the LSW multiply, diversity kept) with
`lambda_diversity = 0.01`, Humanoid-2d, 1.5e6 steps, seeds 1–5.

Result (n=5):

| seed | HV | EU | SP | n_front | collapsed |
|---|---|---|---|---|---|
| 1 | 359,143 (3.59×10⁵) | 495.5 | 73.1 (0.0073×10⁴) | 7 | no |
| 2 | 351,638 (3.52×10⁵) | 490.2 | 84.7 (0.0085×10⁴) | 6 | no |
| 3 | 383,000 (3.83×10⁵) | 515.5 | 12.9 (0.0013×10⁴) | 26 | no |
| 4 | 366,720 (3.67×10⁵) | 502.8 | 98.0 (0.0098×10⁴) | 11 | no |
| 5 | 384,786 (3.85×10⁵) | 517.0 | 52.3 (0.0052×10⁴) | 11 | no |

Mean ± std (n=5): HV 3.69 ± 0.13 ×10⁵, EU 5.04 ± 0.11 ×10², SP 0.006 ± 0.003 ×10⁴.

Conclusion: no collapse at any seed; statistically indistinguishable from full
(3.70 ± 0.08) and from no_lsw at λ=1.0 (3.72 ± 0.06). The paper's reported no-LSW
degradation (1.50 ± 0.17, collapse) is not reproduced under either reading of λ_div.
Combined with the reversed Ant ordering, the Table-4 ablation claim does not
reproduce from the released artifact.
