"""Modal app for the D3PO Table-4 (Appendix D) reproduction.

One run = one (env, condition, seed) at 1.5e6 steps + HV/EU/SP eval, on cpu=2.
CPU-only by design (the paper's App. I ran CPU-only; MuJoCo stepping + a 2x64
MLP dominate - a GPU would waste credits).

Setup (once):
  pip install modal && modal setup
  mkdir -p vendor
  git clone https://github.com/TanmayAmbadkar/reward-decomposition vendor/reward-decomposition
  git -C vendor/reward-decomposition checkout a119ee1a9728c6cbd1c4336e65a80a681d2c9372

Pilot (1 run: Hopper, full, seed 1 - validates the whole pipeline, ~$0.30):
  modal run modal_app.py --pilot

Full matrix (45 runs, ~$12-20 of credit):
  modal run modal_app.py --max_parallel 10

Sensitivity (full condition at the paper's stated lambda_div=0.01, alpha=1; 1 run):
  modal run modal_app.py --sensitivity

Results:
  modal volume get d3po-table3-results /results ./d3po_results
  cat d3po_results/table.md
"""
import json
import os
import subprocess
import sys

import modal

app = modal.App("d3po-table3-repro")
# v2 volume: background persistence, no reliance on per-container commit
vol = modal.Volume.from_name("d3po-table3-results", create_if_missing=True, version=2)
HERE = os.path.dirname(os.path.abspath(__file__))

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git")
    # torch 2.6.0 CPU wheel (paper's pin) - avoids a 2.5 GB CUDA download
    .pip_install("torch==2.6.0", extra_options="--index-url https://download.pytorch.org/whl/cpu")
    .pip_install(
        "gymnasium==1.0.0",          # authors' requirements.txt @ a119ee1a
        "func_to_script==0.1.0",
        "numpy==2.3.3",
        "scipy==1.16.2",
        "pandas==2.3.3",
        "torchbnn==1.2",
        "tqdm==4.67.1",
        "imageio==2.37.0",
        "matplotlib==3.10.6",
        "tensorboard",               # imported at module level by ppo/ppo.py
        "mujoco>=3.2,<3.6",          # not in authors' requirements.txt; needed by the v5 envs
        # Explicit deps of the two --no-deps packages below (both declare
        # numpy<2.0, but the authors' frozen env ran numpy 2.3.3 - stale metadata).
        "pygame>=2.1.3",             # mo_gymnasium base dep
        "pymoo>=0.6.0",              # morl_baselines hypervolume
        "wandb>=0.14.0",
        "moviepy",
        "seaborn",
        "cvxpy",
        "fire",
    )
    # morl_baselines and mo_gymnasium both declare numpy<2.0, but the authors'
    # frozen requirements.txt ran them with numpy 2.3.3, so their constraint
    # metadata is stale. Keep the authors' pins; install these two without
    # re-checking deps, and satisfy their deps explicitly above.
    .pip_install("morl_baselines==1.1.0", extra_options="--no-deps")
    .pip_install("mo_gymnasium==1.3.1", extra_options="--no-deps")
    .add_local_dir(HERE, "/root", ignore=modal.FilePatternMatcher("**/*.venv*"))
)

# Paper Table-4 envs; Hopper/Ant use the 2-objective ids ('-3d' envs are the bare v5 ids).
ENVS = ["mo-hopper-2d-v4", "mo-ant-2d-v4", "mo-humanoid-v5"]
CONDITIONS = ["full", "no_lsw", "no_diversity"]
SEEDS = [1, 2, 3, 4, 5]


@app.function(image=image, cpu=2, memory=8192, timeout=3 * 3600,
              volumes={"/results": vol}, max_containers=20)
def run_one(env_id: str, condition: str, seed: int, steps: int, alpha: float,
            lambda_div: float, norm_obs: str) -> dict:
    out_dir = f"/results/{env_id}/{condition}/seed{seed}"
    cmd = [
        sys.executable, "-m", "d3po_run",
        "--env_id", env_id, "--condition", condition, "--seed", str(seed),
        "--steps", str(steps), "--alpha", str(alpha), "--lambda_div", str(lambda_div),
        "--norm_obs", norm_obs, "--out_dir", out_dir,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd="/root")
    sys.stdout.write(proc.stdout[-6000:])
    sys.stderr.write(proc.stderr[-6000:])
    if proc.returncode != 0:
        raise RuntimeError(f"run failed for {env_id}/{condition}/seed{seed} (see stderr above)")
    vol.commit()
    with open(os.path.join(out_dir, "metrics.json")) as f:
        return json.load(f)


@app.function(image=image, cpu=1, timeout=600, volumes={"/results": vol})
def aggregate() -> str:
    proc = subprocess.run([sys.executable, "-m", "d3po_agg", "--results_dir", "/results"],
                          capture_output=True, text=True, cwd="/root")
    print(proc.stdout)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-4000:])
    vol.commit()
    return "wrote /results/table.md and /results/table.csv"


@app.local_entrypoint()
def main(
    pilot: bool = False,
    sensitivity: bool = False,
    envs: str = "mo-hopper-2d-v4,mo-ant-2d-v4,mo-humanoid-v5",
    conditions: str = "full,no_lsw,no_diversity",
    seeds: str = "1,2,3,4,5",
    steps: int = 1_500_000,
    alpha: float = 0.1,        # pinned-code value; paper App. I says 1
    lambda_div: float = 1.0,   # pinned-code value; paper App. I says 0.01
    norm_obs: str = "paper",   # paper says True; pass "code" for pinned default False
    max_parallel: int = 10,
    skip_agg: bool = False,
):
    env_list = envs.split(",") if envs else []
    cond_list = conditions.split(",") if conditions else []
    seed_list = [int(s) for s in seeds.split(",")] if seeds else []
    if pilot:
        env_list, cond_list, seed_list = [ENVS[0]], ["full"], [1]
    specs = [(e, c, s, steps, alpha, lambda_div, norm_obs)
             for e in env_list for c in cond_list for s in seed_list]
    if sensitivity:
        specs.append((ENVS[0], "full", 1, steps, 1.0, 0.01, norm_obs))
    print(f"{len(specs)} run(s)")
    results = run_one.starmap(specs, return_exceptions=True)
    ok = [r for r in results if not isinstance(r, Exception)]
    bad = [r for r in results if isinstance(r, Exception)]
    print(f"finished: {len(ok)} ok, {len(bad)} failed")
    for r in ok:
        print(
            f"  {r['env_id']}/{r['condition']}/seed{r['seed']}: "
            f"HV={r['hypervolume']:.6g} EU={r['expected_utility']:.6g} "
            f"SP={r['sparsity']:.6g} front={r['n_front']} collapsed={r['collapsed']}"
        )
    for r in bad:
        print(f"  FAILED: {r!r}")
    if not skip_agg:
        aggregate.remote()
