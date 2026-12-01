# A public precision and depth catalog

## Abstract

A conservative affine error model yields an exact planner for one refresh decision before a fixed suffix. Lean proves the error recurrence, guarded feasibility, and minimum declared cost. The planner consumes supplied mode certificates. Establishing those certificates on encrypted workloads is a separate research problem.

## Problem and related work

A refresh restores operation budget and can introduce fresh local error. Incoming approximation loss survives. Let the objective be minimum public cost subject to final absolute error at most $B$ and future depth at least $D$. ELASM studies output-aware scaling, DaCapo inserts bootstraps using public plans, and Orbit jointly places rescales and bootstraps. EvalRound+ analyzes a construction that trades modulus consumption against accuracy. The result here selects among a finite declared catalog for one cut. [ELASM](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo), [DaCapo](https://www.usenix.org/conference/usenixsecurity24/presentation/cheon), [Orbit](https://www.usenix.org/conference/usenixsecurity26/presentation/zhou), [EvalRound+](https://eprint.iacr.org/2024/1379)

## Construction and proven claims

Use integer units chosen publicly, e.g. one unit per $2^{-k}$ slot error for a fixed $k$. For a stage gain $g$ and local bound $b$, let $F(E)=gE+b$. Factors compose by $(g_2g_1,g_2b_1+b_2)$. Lean proves that composing these factors equals applying the stage bounds in order and gives an upper bound for every trace covered by the local inequalities.

Let $(g,b)$ be the composed suffix, $E$ the incoming bound and $(e,d,c)$ a catalog entry with refresh perturbation, restored depth and declared cost. Set $u=gE+b$. A mode fits exactly when $d\ge D$, $u\le B$, and either $g=0$ or $e\le\lfloor(B-u)/g\rfloor$. The initial $u\le B$ guard is necessary with truncated natural subtraction. E.g. $g=2$, $E=3$, $b=1$, $B=6$ rejects even $e=0$. A zero gain means the suffix is constant as far as this error bound is concerned. Its local error and depth still matter. [Lean envelope, trace and selection proofs](../Mollu/Precision.lean)

The list scan returns a feasible least-cost entry with an earliest-entry tie break, or none if the catalog is infeasible. Four executable requests select costs $5$, $9$, $12$, and infeasibility. The third request has zero suffix gain and requires the deepest catalog mode. The catalog terms are synthetic declared units. [Lean reference](../experiments/Reference.lean), [Exact results](../benchmarks/exact-batch-001.json)

## Cost, security and open obligations

Composing $L$ stages uses $O(L)$ integer operations. Scanning $M$ modes uses $O(M)$ feasibility and cost comparisons after suffix composition. The representation uses a constant number of value fields per stage or mode. Bit costs, stored input catalog size and the reference implementation's recursive stack are separate. The optimum is over the supplied modes and cost model.

To certify an encrypted application, assign encoding, pre-existing noise, local approximation, key-switching and rounding errors to explicit domains, and bind each mode to input scale, modulus and output level. Gains must upper-bound local sensitivity, which can be very conservative for Softmax or RMSNorm. Restored level is a representation quantity. An operation budget certificate must also count actual level consumption and remaining approximation range. Probabilistic tail estimates and absolute error in complex CKKS require separate analysis.

The selection uses public application bounds and a public catalog. An observable level, key inventory, stopping rule, timing, or selected mode can leak secret-dependent decisions in a different model. A future security game should include those observables and permitted decryption outputs. This catalog proof gives deterministic correctness under its public inputs. [Assumptions](assumptions.json), [Independent review](reviews/batch-001.md)

Next, bound two actual EvalMod variants with an identical declared application domain. If the resulting modes provide a Pareto improvement, compare them against the strongest fixed-mode profile with the same security target. [Agenda](agenda.md)
