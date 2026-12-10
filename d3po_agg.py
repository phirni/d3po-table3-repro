"""Aggregate per-run metrics.json into a Table-4-style matrix (ours vs paper).

Scales match the paper's printed units: HV x1e5, EU x1e2 everywhere;
SP x1e4 (Humanoid), x1e2 (Hopper), x1e3 (Ant). Intervals reported as
mean +/- std over seeds (the paper's intervals are 1 std over 5 seeds per
App. I.1; the brief's "exact printed-interval estimator" is unresolved -
we do not relabel ours as CI).
"""
import argparse
import csv
import json
import os
from collections import defaultdict

import numpy as np

CONDITIONS = ["full", "no_lsw", "no_diversity"]

PAPER = {
    "mo-hopper-2d-v4": {
        "hypervolume": {"full": (1.30, 0.03), "no_lsw": (1.23, 0.03), "no_diversity": (1.22, 0.06)},
        "expected_utility": {"full": (2.47, 0.01), "no_lsw": (2.38, 0.05), "no_diversity": (2.42, 0.05)},
        "sparsity": {"full": (0.26, 0.31), "no_lsw": (0.08, 0.02), "no_diversity": (0.04, 0.02)},
    },
    "mo-ant-2d-v4": {
        "hypervolume": {"full": (1.91, 0.18), "no_lsw": (1.53, 0.11), "no_diversity": (1.86, 0.07)},
        "expected_utility": {"full": (3.14, 0.21), "no_lsw": (2.71, 0.13), "no_diversity": (3.09, 0.06)},
        "sparsity": {"full": (0.66, 0.40), "no_lsw": (0.18, 0.07), "no_diversity": (0.36, 0.09)},
    },
    "mo-humanoid-v5": {
        "hypervolume": {"full": (3.76, 0.11), "no_lsw": (1.50, 0.17), "no_diversity": (2.32, 0.05)},
        "expected_utility": {"full": (5.11, 0.09), "no_lsw": (2.87, 0.22), "no_diversity": (3.83, 0.05)},
        "sparsity": {"full": (0.003, 0.001), "no_lsw": (0.0, None), "no_diversity": (0.0, None)},
    },
}
# Paper SP scales per env; HV and EU scales are the same for all envs.
SP_SCALE = {"mo-humanoid-v5": 1e4, "mo-hopper-2d-v4": 1e2, "mo-ant-2d-v4": 1e3}
METRIC_ROWS = [
    ("hypervolume", "HV", 1e5),
    ("expected_utility", "EU", 1e2),
]
SP_KEYS = {"hypervolume": "hv", "expected_utility": "eu", "sparsity": "sp"}


def main(results_dir: str):
    cells = defaultdict(list)
    per_seed = []
    for root, _dirs, files in os.walk(results_dir):
        if "metrics.json" in files:
            with open(os.path.join(root, "metrics.json")) as f:
                m = json.load(f)
            cells[(m["env_id"], m["condition"])].append(m)
            per_seed.append(m)

    md = [
        "# Table 4 reproduction (ours vs paper)",
        "",
        "Scale: HV x1e5, EU x1e2; SP x1e4 (Humanoid), x1e2 (Hopper), x1e3 (Ant).",
        "Ours = mean +/- std over completed seeds; COLLAPSED marks cells where any",
        "seed's front has <=1 unique point (paper's 0* = collapse).",
        "",
        "| Env | Metric | Cond | Ours | Paper |",
        "|---|---|---|---|---|",
    ]
    for env, cond, m in per_seed:
        pass  # per-seed table goes to CSV only

    for env in ["mo-hopper-2d-v4", "mo-ant-2d-v4", "mo-humanoid-v5"]:
        for met_key, mname, scale in METRIC_ROWS:
            for cond in CONDITIONS:
                ms = cells.get((env, cond), [])
                if ms:
                    vals = np.array([m[met_key] for m in ms]) / scale
                    ours = f"{vals.mean():.2f} ± {vals.std():.2f} (n={len(ms)})"
                    if any(m["collapsed"] for m in ms):
                        ours += " COLLAPSED"
                else:
                    ours = "missing"
                p = PAPER[env][met_key][cond]
                paper = (
                    f"{p[0]:.2f} ± {p[1]:.2f}"
                    if p[1] is not None
                    else f"{p[0]:.2f} (0* collapse)"
                )
                md.append(f"| {env} | {mname} | {cond} | {ours} | {paper} |")
        met_key, mname = "sparsity", "SP"
        scale = SP_SCALE[env]
        for cond in CONDITIONS:
            ms = cells.get((env, cond), [])
            if ms:
                vals = np.array([m[met_key] for m in ms]) / scale
                ours = f"{vals.mean():.3f} ± {vals.std():.3f} (n={len(ms)})"
                if any(m["collapsed"] for m in ms):
                    ours += " COLLAPSED"
            else:
                ours = "missing"
            p = PAPER[env][met_key][cond]
            paper = (
                f"{p[0]:.3f} ± {p[1]:.3f}"
                if p[1] is not None
                else f"{p[0]:.3f} (0* collapse)"
            )
            md.append(f"| {env} | {mname} | {cond} | {ours} | {paper} |")

    table = "\n".join(md) + "\n"
    print(table)
    with open(os.path.join(results_dir, "table.md"), "w") as f:
        f.write(table)
    with open(os.path.join(results_dir, "table.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["env_id", "condition", "seed", "hypervolume", "expected_utility",
                    "sparsity", "n_front", "collapsed", "sps", "wall_train_s"])
        for m in sorted(per_seed, key=lambda m: (m["env_id"], m["condition"], m["seed"])):
            w.writerow([m["env_id"], m["condition"], m["seed"], m["hypervolume"],
                        m["expected_utility"], m["sparsity"], m["n_front"],
                        m["collapsed"], m.get("sps"), m.get("wall_train_s")])
    print(f"[agg] {len(per_seed)} runs aggregated -> table.md, table.csv")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results_dir", default="/results")
    a = p.parse_args()
    main(a.results_dir)
