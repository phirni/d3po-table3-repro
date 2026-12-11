# Socratic study guide — everything the D³PO reproduction teaches

How to use: cover the answer, read the question, say what you remember, then check.
Every answer anchors to this project's real numbers so you have somewhere to re-hang
a forgotten idea. The numbers live in `results/table_final.md` and
`results/per_seed_final.csv`; the artifact list is in the README above them.

---

## 1. What problem was the paper trying to solve?

- *Q:* An RL agent usually maximizes **one** number. The D³PO paper says "preference
  conditioned multi-objective RL." Unpack every word: what are the objectives, what is
  the preference, and why would one policy need to be many?
- *Hint:* A robot with one reward is told exactly what to want. A robot with many
  rewards (speed **and** efficiency) has to be told how to trade them off — and the
  tradeoff must change at runtime without retraining.
- *A:* Environments like `mo-hopper-2d-v4` return a **vector** reward (2 components)
  each step instead of a scalar. A preference vector **w** (sampled, here Dirichlet)
  says how much the user values each component. Conditioning the policy on w makes one
  network encode a whole family of policies — one per tradeoff. That's why the paper
  calls it "decomposed": the conditioning is supposed to decompose the policy across
  the objectives.

## 2. Why do we score a family of policies with HV, EU, and SP — three numbers?

- *Q:* If you only report "average return," what do you miss about a policy family?
- *Hint:* Think of plotting each learned policy as a point in "speed vs efficiency"
  space. What could go wrong that an average can't see?
- *A:* Three failure modes, three metrics.
  - **HV (hypervolume):** how much space the learned set dominates. Covers "are the
    points good?"
  - **EU (expected utility):** average value to a user with a random preference
    (E[w·G]). Covers "for a random tradeoff you might want, is there a good policy?"
  - **SP (sparsity):** how spread out the front points are. Covers "are they *the same*
    point repeated?" — a collapsed policy set can score high HV on one seed.
  In this project: Humanoid HV ×10⁵ (3.70 vs paper 3.76), EU ×10², SP ×10⁴; Hopper SP
  ×10²; Ant SP ×10³. The **scales differ per env** because the return magnitudes do —
  a table that mixes scales silently is unreadable, which is why `d3po_agg.py` labels
  each cell with its scale.
- *Memory hook:* **Good, Usable, Spread** = HV, EU, SP.

## 3. What are the paper's two "special ingredients," mechanically?

- *Q:* "Late-stage weighting" and "diversity regularization" — what do they do to the
  PPO loss, concretely?
- *Hint:* PPO's loss is `min(ratio·A, clip(ratio)·A)`. Where would w or diversity plug in?
- *A:* Read the authors' own comment lines in `ppo/ppo.py` (that's how we know):
  - **LSW:** multiply the policy losses by `|w|` — preference weighting scales each
    minibatch's advantage by how much that preference cares. "Late-stage" because it
    applies to the advantage in the update.
  - **Diversity:** add `lambda_diversity * noise` to the action distribution
    (`noise_level=0.1`, λ pinned in code at **1.0**, paper states **0.01**) so policies
    for different w don't collapse onto each other.
  The **entire Table-4 claim** is that removing either degrades HV/EU and collapses
  the front. Our result: on Humanoid it changes nothing (3.72 / 3.78 vs 3.70 full).

## 4. What does one "run" actually do, end to end?

- *Q:* From `modal run modal_app.py` to a number in the table — what happens in a
  container, in order?
- *A:* One (env, condition, seed) →
  1. `d3po_patch.py` clones the author repo at pinned commit `a119ee1a` and applies
     **byte-exact string patches** (the ablations are comments in their code — enabling
     them edits exactly the lines the authors wrote, nothing else);
  2. `d3po_run.py` trains PPO for **1.5e6 steps** with the preference-conditioned
     network (2×64 hidden layers, per paper Appendix I);
  3. `d3po_eval.py` replays the authors' `eval_morl.py`: **1024 episodes**, Dirichlet
     ω, γ=0.99, deterministic policy, HV reference `[-100,-100]`, crowd-distance cap
     2048;
  4. writes `metrics.json` + `fronts.npz` to the volume.
  50 runs × ~25 min on 2-vCPU containers = the whole study in one afternoon.
- *Memory hook:* **patch → train → grade → save.**

## 5. How do you read "3.72 ± 0.06 (n=5)" like a scientist?

- *Q:* What does the ± mean here, what does n=5 buy you, and when does 3.72 ≠ 3.70 matter?
- *A:* It's mean ± std over 5 seeds. Seeds control *all* stochasticity (env init, net
  init, rollout sampling). Std ~0.06 says the training is fairly stable; a gap between
  two cells is real when it's bigger than the stds. Our Humanoid full 3.70±0.08 vs
  no_lsw 3.72±0.06 — the difference is **inside** the noise (Welch t ≈ −0.46), which
  is the statistical heart of the falsification. Contrast Hopper's no_div SP
  2.445±3.935: std 1.6× the mean = one wild seed, not a stable effect.
- *Memory hook:* **difference < noise ⇒ "no evidence of a difference," not "same."**

## 6. What does "falsified" mean — and what did it take to earn the word?

- *Q:* Your harness matched the paper on the full condition. Why couldn't you stop
  there and say "reproduced"?
- *Hint:* The claim has two parts: the method works, AND the components cause it.
- *A:* Reproducing the full row validates the **harness**, not the **claim**. The
  claim is about the ablations. To reject it responsibly you must close the obvious
  counter-explanations ("confounds"):
  1. *maybe our λ was wrong* — the code hardcodes 1.0, the paper says 0.01 → we ran
     the **no_lsw_paper** arm at 0.01: still 3.69±0.13, no collapse (5/5);
  2. *maybe env version* — documented as the leading explanation of the Hopper/Ant
     level gap (below), but it cannot explain a missing Humanoid collapse;
  3. *seed luck* — 0 collapses in 15 Humanoid ablation runs makes that implausible.
  Only after both hyperparameter readings failed did "falsified" become the right word.
- *Memory hook:* **a verdict is a conclusion plus the confounds it closed.**

## 7. Why did Hopper and Ant come out lower when Humanoid matched?

- *Q:* One env matched to 2%, two envs were −11% and −14%, same code, same seeds. What
  single design decision explains that pattern best?
- *A:* **Environment identity.** For Humanoid we ran the exact id the paper names
  (`mo-humanoid-v5`). For Hopper/Ant, the paper's "2d" label matches more than one
  registered env variant, and we had to pick (`mo-*-2d-v4`). The v4-vs-v5 physics and
  reward construction differ slightly; a wrong pick produces exactly this pattern —
  same ordering, uniform level shift, on those two envs only. We can't confirm it
  because the released repo has no configs or logs — which is itself the point: the
  paper's table cannot be re-derived from its artifact, and that limitation is stated
  in the README rather than hidden.

## 8. What is the difference between a bug, a confound, and a finding?

- *Q:* During this project you hit: a NameError from import order, a stale uploaded
  file, a canceled Modal input, a KeyError in aggregation, a TimeLimit wrapper hiding
  `reward_space`. Sort them.
- *A:* **Bugs** (yours to fix, reproduce-then-fix): NameError = import below first use;
  aggregator bugs = group the raw rows before reshaping; wrapper attr = read
  `env.unwrapped.reward_space`. **Process errors** (state, not logic): stale local
  file vs Hub version (verify with grep/head before launching); Ctrl-C killing a
  Modal input (never interrupt a monitoring shell). **Findings** (write down, don't
  fix): full-vs-ablation gaps that aren't there; reversed Ant ordering.
  The discipline: for every failure ask *is this my code, my state, or the world?* —
  only one of the three deserves code changes.
- *Memory hook:* **code / state / world.**

## 9. Why is everything byte-exact, pinned, and public?

- *Q:* Why not just write your own PPO? Why suffer comment-level patches and a pinned
  commit?
- *A:* A reproduction must not re-implement the thing it tests — a rewrite tests *your*
  version of the method, not the paper's. So: pin the author repo to a commit,
  patch exactly the lines they marked, pin every dependency version
  (`requirements.txt` + Dockerfile), replicate their eval code's constants, and publish
  code + configs + raw per-run artifacts so anyone can audit any number. When your
  result contradicts the paper, "maybe you implemented it differently" is the first
  defense the authors will raise — pinning is how you answer it in one link.

## 10. What can 5 seeds actually prove?

- *Q:* The paper printed intervals from 5 seeds (Appendix I). You also used 5. What is
  such a study licensed to conclude, and what would you do next with more budget?
- *A:* Five seeds can show: a large, consistent effect (paper's 1.50 vs 3.76) or its
  clear absence (ours: overlapping distributions, zero collapses). It cannot resolve
  small ordering differences (Ant's reversal is inside seed noise — say so). Escalation
  ladder if budget allowed: more seeds on the ambiguous cells first; the alternate env
  ids (`2obj-v5`) for Hopper/Ant to close the level gap; then the full 5e6-step
  Table-1 budget. *Smallest thing that answers the question first* is the rule —
  a pilot run validated the pipeline for ~$0.30 before 45 runs existed.

## 11. Connect the dots — the one-paragraph version

- *Q:* Without notes: what did this project do, what did it find, and why should
  anyone believe it?
- *A:* Using the authors' pinned code on Modal CPU, we ran the paper's reduced-budget
  ablation (3 envs × 3 conditions × 5 seeds × 1.5e6 steps + a 5-seed λ-confound arm),
  grading with their own eval protocol (HV/EU/SP). The full method reproduced
  (Humanoid essentially exact), but the ablation claim did not: removing LSW or the
  diversity regularizer changed nothing on Humanoid under either λ reading (no
  collapse in 20 runs), Ant's ordering reversed inside seed noise, only Hopper matched
  the claimed direction. It's believable because everything is pinned, byte-exact,
  5-seed documented, and public: code, per-seed identities, raw fronts, agent trace.

---

## Pocket reference (for the "I knew this yesterday" moments)

- **MO-RL** = vector rewards + preference w → one policy family.
- **Pareto front** = set of optimal tradeoff points; **collapse** = ≤1 unique point.
- **HV/EU/SP** = good / usable / spread. **Low SP ≠ good front** (a single point has
  SP=0).
- **PPO** = clipped-surrogate actor-critic; advantages A drive updates; w plugs into
  A (LSW); diversity plugs into the action distribution.
- **Ablation** = remove a component, keep everything else. Byte-exact patches are how
  you keep "everything else" true.
- **±std over seeds** = the noise floor; claims live above it or not at all.
- **Repro verdicts**: verified / falsified / inconclusive — earned by closing
  confounds, not by matching one number.
- **Debug taxonomy**: code / state / world.
- **Env ids matter**: `2d` ≠ `2obj-v5`; write down which id produced every number.
- **pinned commit**: `a119ee1a9728c6cbd1c4336e65a80a681d2c9372`.
