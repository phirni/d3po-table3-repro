"""Evaluation pipeline replicated line-for-line from the authors' eval_morl.py
(pinned commit a119ee1a), with env/paths parameterized and plots dropped.

Nothing in the metric math is changed:
- 16 sync envs, max_episode_steps=1000
- 1024 episodes, Dirichlet(1) weights resampled per episode
- returns discounted manually with gamma=0.99
- deterministic actions; obs re-normalized with the training RunningMeanStd
  (eval_morl does NOT clip to +/-10 here, though the training wrapper does -
  replicated as-is)
- O(n^2) Pareto mask, crowd-distance selection to <=2048 points
- hypervolume(ref_point, filtered_front), sparsity(front), expected_utility(front, weights)
"""
import os
import pickle

import numpy as np

REF_POINTS = {
    "mo-humanoid-v5": [-100.0, -100.0],
    "mo-ant-2d-v4": [-100.0, -100.0],
    "mo-hopper-2d-v4": [-100.0, -100.0],
}
NUM_EVAL_ENVS = 16
EPISODES = 1024
EVAL_GAMMA = 0.99
N_TO_SELECT = 2048


def evaluate(env_id: str, model_path: str, norm_stats_path, reward_size: int, out_dir: str):
    import torch
    import mo_gymnasium as mo_gym
    from ppo.agent import ContinuousAgent
    from morl_baselines.common.performance_indicators import (
        hypervolume,
        sparsity,
        expected_utility,
    )

    ref_point = np.array(REF_POINTS[env_id])

    vec_envs = mo_gym.wrappers.vector.MOSyncVectorEnv(
        [lambda: mo_gym.make(env_id, max_episode_steps=1000) for _ in range(NUM_EVAL_ENVS)]
    )
    if norm_stats_path is not None:
        norm_stats = pickle.load(open(norm_stats_path, "rb"))
        mean = norm_stats.mean
        std = np.sqrt(norm_stats.var)
    else:
        mean = np.zeros(vec_envs.single_observation_space.shape)
        std = np.ones(vec_envs.single_observation_space.shape)
    vec_envs = mo_gym.wrappers.vector.MORecordEpisodeStatistics(vec_envs)

    env_temp = mo_gym.make(env_id)
    eval_agent = ContinuousAgent(env_temp, reward_size=reward_size).to("cpu")
    eval_agent.load_state_dict(torch.load(model_path, map_location="cpu"))

    rewards_list = []
    weights_list = []

    obs, _ = vec_envs.reset()
    curr_weights = torch.distributions.dirichlet.Dirichlet(torch.ones(reward_size)).sample(
        (NUM_EVAL_ENVS,)
    )
    env_rewards = np.zeros((NUM_EVAL_ENVS, reward_size))
    gammas = np.ones((NUM_EVAL_ENVS, 1))

    episodes_collected = 0
    while episodes_collected < EPISODES:
        obs = (obs - mean) / (std + 1e-8)
        actions, _ = eval_agent.predict(obs, curr_weights, deterministic=True, device="cpu")
        next_obs, rews, dones, truncs, infos = vec_envs.step(actions)
        env_rewards += gammas * rews
        gammas *= EVAL_GAMMA
        terminations = np.logical_or(dones, truncs)
        if np.any(terminations):
            rewards_list.append(env_rewards[terminations])
            weights_list.append(curr_weights[terminations].cpu().numpy())
            episodes_collected += sum(terminations)
            env_rewards[terminations] = 0
            gammas[terminations] = 1.0
            curr_weights[terminations] = torch.distributions.dirichlet.Dirichlet(
                torch.ones(reward_size)
            ).sample((int(np.sum(terminations)),))
        obs = next_obs

    rewards_list = np.vstack(rewards_list)
    weights_list = np.vstack(weights_list)

    # Authors' O(n^2) Pareto mask (maximization), verbatim.
    def pareto_front(points: np.ndarray) -> np.ndarray:
        n_points = points.shape[0]
        is_efficient = np.ones(n_points, dtype=bool)
        for i in range(n_points):
            for j in range(n_points):
                if all(points[j] >= points[i]) and any(points[j] > points[i]):
                    is_efficient[i] = False
                    break
        return is_efficient

    # Authors' crowd-distance selection, verbatim.
    def select_points_by_crowd_distance(pareto_points, n_to_select):
        num_points, num_objectives = pareto_points.shape
        if n_to_select >= num_points:
            return pareto_points
        crowding_distances = np.zeros(num_points)
        for i in range(num_objectives):
            sorted_indices = np.argsort(pareto_points[:, i])
            sorted_points = pareto_points[sorted_indices]
            crowding_distances[sorted_indices[0]] = np.inf
            crowding_distances[sorted_indices[-1]] = np.inf
            min_val = sorted_points[0, i]
            max_val = sorted_points[-1, i]
            if max_val == min_val:
                continue
            for j in range(1, num_points - 1):
                distance = sorted_points[j + 1, i] - sorted_points[j - 1, i]
                normalized_distance = distance / (max_val - min_val)
                crowding_distances[sorted_indices[j]] += normalized_distance
        top_n_indices = np.argsort(crowding_distances)[::-1]
        selected_indices = top_n_indices[:n_to_select]
        return pareto_points[selected_indices]

    mask = pareto_front(rewards_list)
    front = rewards_list[mask]
    filtered_front = select_points_by_crowd_distance(front, N_TO_SELECT)

    hv = hypervolume(ref_point=ref_point, points=filtered_front)
    sprs = sparsity(front)
    eu = expected_utility(front, weights_list)

    n_front = int(front.shape[0])
    collapsed = bool(n_front <= 1)

    with open(os.path.join(out_dir, "fronts.npz"), "wb") as f:
        np.savez_compressed(
            f, rewards=rewards_list, weights=weights_list, mask=mask, front=front
        )
    with open(os.path.join(out_dir, "eval_results.pkl"), "wb") as f:
        pickle.dump(
            {
                "rewards": rewards_list,
                "weights": weights_list,
                "mask": mask,
                "pareto_front": front,
                "hypervolume": hv,
                "sparsity": sprs,
                "expected_utility": eu,
            },
            f,
        )

    metrics = dict(
        hypervolume=float(hv),
        sparsity=float(sprs),
        expected_utility=float(eu),
        n_front=n_front,
        n_points_hv=int(filtered_front.shape[0]),
        collapsed=collapsed,
        ref_point=list(map(float, ref_point)),
        eval_gamma=EVAL_GAMMA,
        eval_episodes=EPISODES,
        eval_envs=NUM_EVAL_ENVS,
        n_to_select=N_TO_SELECT,
        front_preview=front[:64].tolist(),
    )
    return metrics
