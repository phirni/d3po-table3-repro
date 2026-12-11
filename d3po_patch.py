"""Turn the pinned repo's comment-level ablations into conditions.

The pinned commit a119ee1a implements no-LSW / no-diversity as comments in
ppo/ppo.py, not as flags. This module applies byte-exact string patches so the
edited lines are exactly the ones the authors wrote. If any target string is
missing (repo not at the pinned commit), it refuses loudly instead of
silently patching nothing.
"""

PINNED_COMMIT = "a119ee1a9728c6cbd1c4336e65a80a681d2c9372"
PPO_PY = os.path.join("ppo", "ppo.py")

import os

# Byte-exact lines from ppo/ppo.py @ a119ee1a (update_policy).
OLD_LAMBDA = "        self.lambda_diversity = 1.0\n"
OLD_NOISE = "        self.noise_level = 0.1\n"
OLD_NO_LSW_ENABLE = "                # adv_mb = w_mb * adv_mb  # ENABLE TO REMOVE LSW\n"
OLD_LSW = (
    "                policy_losses = policy_losses * torch.abs(w_mb) # ENABLE FOR LSW\n"
)


def apply_to_repo(repo_dir: str, condition: str, lambda_div: float, noise: float) -> dict:
    """Patch ppo/ppo.py in repo_dir in place for the given condition.

    condition: full | full_paper | no_lsw | no_diversity
      - full:          LSW on, diversity on, lambda_diversity = lambda_div (code truth: 1.0)
      - full_paper:    LSW on, diversity on, but with the paper's stated lambda_div (0.01)
      - no_lsw:        enable `adv_mb = w_mb * adv_mb`, neutralize the LSW multiply,
                       diversity KEPT on (App. D: "we do not remove the diversity loss")
      - no_diversity:  lambda_diversity = 0, LSW kept
    """
    if condition not in ("full", "full_paper", "no_lsw", "no_lsw_paper", "no_diversity"):
        raise ValueError(f"unknown condition {condition!r}")

    path = os.path.join(repo_dir, PPO_PY)
    with open(path) as f:
        src = f.read()

    effective_lambda = 0.0 if condition == "no_diversity" else lambda_div
    edits = [
        (
            OLD_LAMBDA,
            f"        self.lambda_diversity = {effective_lambda!r}  # patched from 1.0 ({condition})\n",
        ),
        (OLD_NOISE, f"        self.noise_level = {noise!r}  # patched from 0.1\n"),
    ]
    if condition in ("no_lsw", "no_lsw_paper"):
        edits.append(
            (
                OLD_NO_LSW_ENABLE,
                "                adv_mb = w_mb * adv_mb  # ENABLE TO REMOVE LSW (patched: enabled)\n",
            )
        )
        edits.append(
            (
                OLD_LSW,
                "                policy_losses = policy_losses * torch.ones_like(torch.abs(w_mb)) # ENABLE FOR LSW (patched: LSW removed, diversity kept)\n",
            )
        )

    applied = []
    for old, new in edits:
        count = src.count(old)
        if count != 1:
            raise RuntimeError(
                f"patch target {old!r} appears {count}x (expected 1) in {path}. "
                f"The vendored repo is not at pinned commit {PINNED_COMMIT}? Re-run: "
                f"git -C vendor/reward-decomposition checkout {PINNED_COMMIT}"
            )
        src = src.replace(old, new)
        applied.append(new.strip())

    with open(path, "w") as f:
        f.write(src)
    return {"file": path, "applied": applied}
