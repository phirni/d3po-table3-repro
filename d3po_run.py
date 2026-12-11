"""One Table-4 cell of the D3PO ablation: train one (env, condition, seed) run
for 1.5e6 steps with the authors' pinned PPO, then evaluate HV/EU/SP exactly
like their eval_morl.py.

Run as: python -m d3po_run --env_id mo-hopper-v5 --condition full --seed 1 ...

Setup mirrors main_ppo.py @ a119ee1a with explicit kwargs (the pinned CLI cannot
express the ablations). Deviations are listed in README.md.
"""
import argparse
import json
import os
import pickle
import random
import shutil
import sys
import time

EVAL_GAMMA = 0.99          # main_ppo eval_gamma, eval_morl gamma
TRAIN_GAMMA = 0.995        # main_ppo default
NUM_ENVS = 4               # Appendix I
NUM_ROLLOUT_STEPS = 2048
UPDATE_EPOCHS = 10
NUM_MINIBATCHES = 32
LR = 3e-4
GAE_LAMBDA = 0.95
CLIP = 0.2
VF_COEF = 0.5
MAX_GRAD_NORM = 0.5

# Paper's Table-4 envs: Hopper-2d, Ant-2d (2 objectives, cost folded into the
# others) and Humanoid-2d (mo-humanoid-v5 is natively 2-objective). The bare
# mo-hopper-v5 / mo-ant-v5 ids are the paper's 3-objective '-3d' envs.
VALID_ENVS = ("mo-hopper-2d-v4", "mo-ant-2d-v4", "mo-humanoid-v5")
VALID_CONDITIONS = ("full", "full_paper", "no_lsw", "no_lsw_paper", "no_diversity")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--env_id", required=True, choices=VALID_ENVS)
    p.add_argument("--condition", required=True, choices=VALID_CONDITIONS)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--steps", type=int, default=1_500_000)
    p.add_argument("--alpha", type=float, default=0.1,
                   help="diversity_scale (PPO arg). Pinned code default 0.1; paper App. I says 1.")
    p.add_argument("--lambda_div", type=float, default=1.0,
                   help="lambda_diversity. Pinned code hardcodes 1.0; paper App. I says 0.01.")
    p.add_argument("--noise", type=float, default=0.1)
    p.add_argument("--norm_obs", default="paper", choices=["paper", "code"],
                   help="normalize_observations: paper App. I says True; pinned code default False.")
    p.add_argument("--repo_src", default="/root/vendor/reward-decomposition")
    p.add_argument("--out_dir", required=True)
    return p.parse_args()


def main():
    args = parse_args()

    import numpy as np
    import torch

    torch.set_num_threads(1)
    os.environ.setdefault("OMP_NUM_THREADS", "1")

    norm_obs = args.norm_obs == "paper"  # paper: True; pinned code default: False

    # Fresh copy of the pinned repo per process, patched for this condition.
    work = "/tmp/d3po__%s__%s__seed%d" % (
        args.env_id.replace("/", "_"), args.condition, args.seed
    )
    if os.path.exists(work):
        shutil.rmtree(work)
    shutil.copytree(args.repo_src, work)
    sys.path.insert(0, work)
    os.chdir(work)

    from d3po_patch import PINNED_COMMIT, apply_to_repo
    patch_report = apply_to_repo(
        work, condition=args.condition, lambda_div=args.lambda_div, noise=args.noise
    )
    print("[patch] " + json.dumps(patch_report), flush=True)

    # Imports only after the source patch is on disk (fresh process, clean cache).
    import gymnasium as gym
    import mo_gymnasium as mo_gym
    from morl_baselines.common.pareto import ParetoArchive
    from ppo.agent import ContinuousAgent
    from ppo.ppo import PPO, PPOLogger
    from ppo.utils import RunningMeanStd

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.backends.cudnn.deterministic = True

    run_name = f"{args.env_id}__{args.condition}__seed{args.seed}"

    # Env setup identical to main_ppo.py, minus RecordVideo (rendering only).
    envs = mo_gym.wrappers.vector.MOSyncVectorEnv(
        [lambda: mo_gym.make(args.env_id) for _ in range(NUM_ENVS)]
    )
    if norm_obs:
        envs = gym.wrappers.vector.NormalizeObservation(envs)
    envs = mo_gym.wrappers.vector.MORecordEpisodeStatistics(envs, gamma=EVAL_GAMMA)

    reward_size = envs.rewards_shape[-1]
    assert reward_size == 2, f"Table-4 envs are 2-objective; got {reward_size}"

    agent = ContinuousAgent(envs, rpo_alpha=None, reward_size=reward_size)
    optimizer = [
        torch.optim.Adam(agent.actor.parameters(), lr=LR, eps=1e-5),
        torch.optim.Adam(agent.critic.parameters(), lr=LR, eps=1e-5),
    ]
    reward_rms = RunningMeanStd(reward_size)
    logger = PPOLogger(run_name, use_tensorboard=False, reward_size=reward_size)

    ppo = PPO(
        agent=agent,
        reward_size=reward_size,
        optimizer=optimizer,
        learning_rate=LR,
        num_rollout_steps=NUM_ROLLOUT_STEPS,
        num_envs=NUM_ENVS,
        gamma=TRAIN_GAMMA,
        gae_lambda=GAE_LAMBDA,
        surrogate_clip_threshold=CLIP,
        entropy_loss_coefficient=0.0,
        value_function_loss_coefficient=VF_COEF,
        policy_gradient_loss_coefficient=1.0,
        max_grad_norm=MAX_GRAD_NORM,
        update_epochs=UPDATE_EPOCHS,
        num_minibatches=NUM_MINIBATCHES,
        normalize_advantages=True,
        reward_rms=reward_rms,
        clip_value_function_loss=False,
        target_kl=None,
        anneal_lr=False,
        envs=envs,
        env_is_discrete=False,
        seed=args.seed,
        logger=logger,
        convex=True,
        negative=False,
        scalar_reward=False,
        pareto_archive=ParetoArchive(),
        diversity_scale=args.alpha,
    )

    t0 = time.time()
    trained_agent = ppo.learn(args.steps)
    wall_train = time.time() - t0
    sps = args.steps / wall_train
    print(f"[train] done: {wall_train:.0f}s wall, {sps:.0f} steps/s", flush=True)

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    model_path = os.path.join(out_dir, "model.rl_model")
    torch.save(trained_agent.state_dict(), model_path)

    norm_stats_path = None
    if norm_obs:
        try:
            obs_rms = envs.env.obs_rms
        except AttributeError as e:
            raise RuntimeError(
                "normalize_observations on but envs.env.obs_rms missing "
                f"(gymnasium/mo_gymnasium version drift?): {e}"
            )
        norm_stats_path = os.path.join(out_dir, "norm_stats.pkl")
        with open(norm_stats_path, "wb") as f:
            pickle.dump(obs_rms, f)

    with open(os.path.join(out_dir, "pareto_archive.pkl"), "wb") as f:
        pickle.dump(ppo.pareto_archive, f)

    hparams = dict(
        env_id=args.env_id, condition=args.condition, seed=args.seed,
        steps=args.steps, alpha=args.alpha, lambda_div=args.lambda_div,
        noise=args.noise, norm_obs=norm_obs,
        num_envs=NUM_ENVS, num_rollout_steps=NUM_ROLLOUT_STEPS,
        update_epochs=UPDATE_EPOCHS, num_minibatches=NUM_MINIBATCHES,
        lr=LR, train_gamma=TRAIN_GAMMA, eval_gamma=EVAL_GAMMA,
        gae_lambda=GAE_LAMBDA, clip=CLIP, entropy=0.0, vf_coef=VF_COEF,
        normalize_advantages=True, normalize_rewards=True,
        clip_vf=False, max_grad_norm=MAX_GRAD_NORM, anneal_lr=False,
        repo_commit="a119ee1a9728c6cbd1c4336e65a80a681d2c9372",
        patch=patch_report["applied"],
    )
    with open(os.path.join(out_dir, "hparams.json"), "w") as f:
        json.dump(hparams, f, indent=2)

    envs.close()

    from d3po_eval import evaluate
    metrics = evaluate(
        env_id=args.env_id,
        model_path=model_path,
        norm_stats_path=norm_stats_path,
        reward_size=reward_size,
        out_dir=out_dir,
    )
    metrics.update(hparams)
    metrics["wall_train_s"] = round(wall_train, 1)
    metrics["sps"] = round(sps, 1)
    with open(os.path.join(out_dir, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    print(
        "[metrics] "
        + json.dumps(
            {
                k: metrics[k]
                for k in ("env_id", "condition", "seed", "hypervolume",
                          "expected_utility", "sparsity", "n_front", "collapsed")
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
