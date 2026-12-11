<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 2em"><a href="https://hf.co/chat?mode=ml-intern"><img src="https://hf.co/datasets/huggingface/badges/resolve/main/built-with-ml-intern-lg.svg" alt="Built with ML Intern" style="margin:0"></a><a href="https://hf.co/chat?mode=ml-intern&prompt=Aggregate%20my%20D3PO%20reproduction%20results" style="display:inline-flex;align-items:center;gap:5px;padding:4px 12px;border:1.5px solid #eee;border-radius:16px;background:#f9fbfc;color:#c2410c;font-weight:600;font-size:14px;text-decoration:none">Analyze my results ›</a></div>

# D³PO ablation reproduction (arXiv 2602.07764v2, Appendix D / Table 4) on Modal

Reproduces the reduced-budget component ablation ("Table 3" in the task brief; the
published v2 numbers are in **Appendix D, Table 4**): 3 envs × 3 conditions × 5 seeds
× 1.5e6 interaction steps, then HV / EU / SP evaluated exactly like the authors'
`eval_morl.py`.

- Paper: https://arxiv.org/abs/2602.07764v2
- Author code: https://github.com/TanmayAmbadkar/reward-decomposition pinned at `a119ee1a9728c6cbd1c4336e65a80a681d2c9372`

## Files

| File | Role |
|---|---|
| `modal_app.py` | Modal app: pilot / full 45-run matrix / sensitivity run / aggregation |
| `d3po_run.py` | One (env, condition, seed): patch → train 1.5e6 steps → save → eval |
| `d3po_eval.py` | Eval pipeline replicated from the authors' `eval_morl.py` (1024 episodes, Dirichlet ω, γ=0.99, deterministic policy, HV ref `[-100,-100]`, crowd-distance cap 2048) |
| `d3po_patch.py` | Turns the authors' comment-level ablations into conditions (byte-exact string patches) |
| `d3po_agg.py` | Table-4 matrix (ours vs paper, in the paper's printed scales) + per-seed CSV |

## Setup (once)

```bash
pip install modal
modal setup          # or: modal token new

# Get this folder, then vendor the pinned author code:
mkdir -p vendor
git clone https://github.com/TanmayAmbadkar/reward-decomposition vendor/reward-decomposition
git -C vendor/reward-decomposition checkout a119ee1a9728c6cbd1c4336e65a80a681d2c9372
```

## Commands

**Pilot — 1 run, validates the whole pipeline end to end** (Hopper, full condition,
seed 1, 1.5e6 steps + full eval; prints steps/sec, wall time and metrics):

```bash
modal run modal_app.py --pilot
```

**Full matrix — 45 runs** (3 envs × 3 conditions × 5 seeds):

```bash
modal run modal_app.py --max_parallel 10
```

**Sensitivity — full condition with the paper's stated λ_div=0.01, α=1** (Hopper, seed 1):

```bash
modal run modal_app.py --sensitivity
```

**Get results:**

```bash
modal volume get d3po-table3-results /results ./d3po_results
cat d3po_results/table.md
```

## Fixed setup (Appendix I + pinned code)

`num_envs=4`, rollout 2048, `update_epochs=10`, 32 minibatches (batch 8192, minibatch 256),
lr 3e-4, γ_train=0.995, γ_eval=0.99, GAE λ=0.95, clip 0.2, entropy 0, vf 0.5, grad-norm 0.5,
advantages/rewards normalized, vf-clip off, lr not annealed, 2×64 tanh nets,
logstd init −1 (the code uses −1 for all continuous envs), Dirichlet(1) preferences
resampled on episode end, distractor = ω + N(0, 0.1²) L1-normalized.
All three Table-4 envs are 2-objective → 1.5e6 steps each:
`mo-hopper-2d-v4`, `mo-ant-2d-v4`, `mo-humanoid-v5` (Humanoid is natively
2-objective; the bare `mo-hopper-v5`/`mo-ant-v5` ids are the paper's 3-objective
'-3d' envs and will assert-fail).

## The two code/paper discrepancies, and what we do

| Quantity | Pinned code | Paper (App. I) | We use |
|---|---|---|---|
| λ_div (diversity coefficient) | hardcoded **1.0** | 0.01 | **1.0** (code truth) + sensitivity run at 0.01 |
| α (`diversity_scale`) | default **0.1** | 1 | **0.1** (code truth) + sensitivity run at 1.0 |
| noise level | hardcoded 0.1 | (not stated) | 0.1 |
| `normalize_observations` | default **False** | **True** | **True** (paper truth) — flip with `--norm_obs code` |

Both Table 5 and Table 6 of the paper report the HV/EU result is robust across
λ ∈ {0.01…1} and α ∈ {0.1…10}, so the choice should not move the headline matrix;
the sensitivity run checks that on one cell.

## Ablation semantics (from the pinned code's own comments)

- **full**: per-objective clipped surrogates × `|ω|` (LSW) + diversity loss.
- **no_lsw**: enable the authors' `# adv_mb = w_mb * adv_mb  # ENABLE TO REMOVE LSW`
  line and neutralize the LSW multiplication (weights become all-ones); diversity kept —
  exactly as App. D says ("we do not remove the diversity loss").
- **no_diversity**: `lambda_diversity = 0`; LSW kept.

The patches are byte-exact edits of the authors' commented lines; if the vendored repo
is not at the pinned commit, `d3po_patch.py` refuses loudly instead of silently patching
nothing.

## Deviations from the pinned run (all deliberate, none touch learning dynamics)

1. `RecordVideo` removed from the training env wrapper (rendering only; the pinned
   `main_ppo.py` wraps every env in `RecordVideo` even with `capture_video=False`,
   which writes thousands of mp4s per run in the cloud and wastes CPU).
2. Training demo eval (10-episode `load_and_evaluate_model`), TensorBoard logging and
   matplotlib plots skipped. Training-loop math is the authors' `ppo/ppo.py` untouched.
3. Entry point reimplemented (`d3po_run.py` re-issues the same constructor calls as
   `main_ppo.py` with explicit kwargs) because the pinned CLI cannot express the
   ablations; core algorithm, env wrappers and eval are the authors' own.
4. Seeds 1–5 (paper says "five random seeds" but not which).
5. `normalize_observations=True` per the paper (code default is False) — see table above.
6. Eval reproduces `eval_morl.py` **including its quirk**: obs re-normalized without the
   ±10 clip the training wrapper applies. Replicated as-is.
7. Dependency install: `morl_baselines==1.1.0` and `mo_gymnasium==1.3.1` are both
   installed with `--no-deps`. Both declare `numpy<2.0` in their metadata, but the
   authors' own frozen `requirements.txt` pairs them with `numpy==2.3.3` (a clean
   resolve of their freeze is impossible); we keep their pins and satisfy the two
   packages' deps explicitly (pygame, pymoo, wandb, moviepy, seaborn, cvxpy, fire).
   If a runtime ImportError appears from either, fall back to `numpy==1.26.4`
   and drop the `--no-deps`.
8. Env ids: the paper's "Hopper-2d"/"Ant-2d" map to `mo-hopper-2d-v4`/`mo-ant-2d-v4`
   (labels match the ids verbatim; both are registered in the pinned mo_gymnasium
   1.3.1). mo_gymnasium 1.3.1 also registers renamed equivalents `mo-*-2obj-v5`
   (same 2-objective reward structure, v5 physics + contact forces). If you prefer
   the v5 variants, override with `--envs "mo-hopper-2obj-v5,mo-ant-2obj-v5,mo-humanoid-v5"`;
   d3po_eval.py's REF_POINTS must then gain those two keys.

## What this can and cannot establish

- Can: whether the pinned code, run at the paper's stated setup (budgets, seeds,
  hyperparameters, eval pipeline), reproduces Table 4's ordering — full > both ablations
  on HV/EU, and Humanoid SP ≈ 0 for the ablations (collapse), SP > 0 for full on
  Hopper/Ant. Seed-level fronts (npz) are saved per run.
- Cannot: verify the authors' actual runs (no released checkpoints, per-run configs,
  raw logs or Table-4 artifacts exist in the pinned repo — `runs/`/`results/` are
  gitignored and results were removed from history). This is a paper-target
  reimplementation, not checkpoint parity.
- SP caveats from the brief, respected here: HV is computed against the fixed declared
  reference point [-100,-100]; EU = E_ω[ω·G] with Dirichlet ω and γ=0.99 returns; SP is
  spacing over ordered front points; zero SP alone does not certify a good front.

## Results (final: 45/45 matrix + 5/5 confound arm) — see `results/table_final.md` and `results/per_seed_final.csv`

Raw per-run artifacts live under `raw/`: for each of the 50 runs (3 envs x 3 conditions
x 5 seeds, plus the 5-seed `no_lsw_paper` confound arm), `raw/<env>/<condition>/<seed>/`
contains `metrics.json`, `hparams.json`, `fronts.npz` (per-seed Pareto fronts + returns +
weights), `model.rl_model`, `eval_results.pkl`, `norm_stats.pkl` and `pareto_archive.pkl`.

Full-condition fidelity reproduces (Humanoid HV 3.70 vs paper 3.76, EU 5.05 vs 5.11,
SP 0.004 vs 0.003; Hopper -11%, Ant -14%). The claimed ablation effects do NOT
reproduce from the pinned code: on Humanoid all three conditions are statistically
indistinguishable at 5 seeds (no_lsw HV 3.72±0.06 vs full 3.70±0.08) with zero
collapses in 15 runs, against the paper's no_lsw 1.50 / no_div 2.32 with collapse;
on Ant the ordering reverses. Only Hopper shows the claimed direction. **Decisive
confound test (see `results/no_lsw_paper.md`): running no-LSW with diversity at the
paper's stated lambda_div=0.01 instead of the pinned code's 1.0 also does NOT collapse
(5 seeds: HV 3.69±0.13 x1e5, EU 5.04±0.11 x1e2, SP 0.006±0.003 x1e4, fronts of 6–26
points) — the falsification holds under both readings of the hyperparameters.**

## Budget

CPU-only (the paper itself ran CPU-only; a GPU adds nothing — MuJoCo stepping and a
2×64 MLP dominate). At `cpu=2` per container, expect ~45–75 min per run including eval
≈ **$0.25–0.35 per run**, so the full 45-run matrix ≈ **$12–20** of Modal credit, and
the pilot ≈ **$0.30**. Raise `--max_parallel` to finish sooner; total cost barely moves.
