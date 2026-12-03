# Batch 135 · Feature-panel fan-out

Frozen 2026-12-03 KST before implementation and timing at
`6dff150` plus the B134 protocol. The scalar two-token gate
depends on query and head. Its value is the same for all
projected features in any given query and head. Test whether
sharing the expensive encrypted gate across feature panels is
faster and smaller than evaluating the B132 layout unchanged.
Include native real conjugate-invariant CKKS as a strong
control. The result is a terminal encrypted attention subcut
on prepared scalar gaps and projected values.
[B132 contract](132-terminal-packed-ckks.md) · [Kim–Song real CKKS](https://eprint.iacr.org/2018/952)

For `Q` query lanes and `F` features per panel, use the
physical slot `query + Q*feature + Q*F*head`. Each panel
has all eight heads. A public output manifest maps its
query and feature intervals back to the same 32×64 tensor.
Every repeated head copy must pass the output gate. The
two-panel result consists of two ordinary terminal ciphertexts.
An application requiring one merged encrypted tensor needs a
separate, priced conversion. The ingress provides one
encrypted gap per query group and ordinary encrypted
difference and mean operands per value panel. It supplies no
secret-dependent powers or outputs.

| Arm | Physical ring | Query lanes | Features per panel | Gates / folds |
| --- | --- | ---: | ---: | ---: |
| A · Standard | degree 32,768 standard | 32 | 64 | 1 / 1 |
| B · Query split | degree 16,384 standard | 16 | 64 | 2 / 2 |
| C · Feature split | degree 16,384 standard | 32 | 32 | 1 / 2 |
| D · Native real | degree 16,384 conjugate-invariant | 32 | 64 | 1 / 1 |

Keep the exact ordered Q12 through Q19, P, tuned gate input
scale, 47-degree gate, rounded unary inputs and B132 maximum
absolute complex error `1/2000`. Trim only the unused Q20
from all arms. Inputs start at level 7, level 1 and level 0
respectively. Return degree one, level 0 and scale `2^34` with
the native batching and transform metadata. Provision one
level-7 relin key and the three native level-0 head rotations
per key block and arm. The receiving side checks the complete
32×64 tensor and all repeated layout slots.

Use four fresh independent key blocks and arm orders
`A B D C`, `B C A D`, `C D B A`, `D A C B`. Warm up each
arm with a separate encryption of the archived disjoint,
repeated warmup pair. Measure one 32-query packet per
arm and block on the frozen B132 roster. Fix `GOMAXPROCS=2`,
`GOGC=100` and `GOMEMLIMIT=2000MiB`. Encrypted key draws stay
fresh. Timing includes complete polynomial, value products,
rescale, addition and head folds. Record preparation including
encoding/encrypting, key generation, exact native serialized
request, reply and bank bytes, allocation and GC, and separate
total process CPU and wall time. Hashing/decoding is outside
the timers. Preserve gate failures. Report matched arm ratios
by block and median. Use diagnostic CPU unless a confirmation
window is independently established. Moduli and logical
semantics match. Security implications of each ring and key
transcript are unresolved.

Choose the cheapest accurate standard- and real-CKKS
comparison after recording all arms. To pursue the feature
split as an improvement, require at least 5% lower median
paired online CPU than every accurate control and faster time
in each block, with no increase in serialized key plus input
plus output bytes. A loss against native real is grounds to
use native real as the new terminal comparator. A single
faster component or a gain only against A cannot settle the
research question.

## Frozen Lean targets

The formal plan uses finite top-level head, query and feature
indices and a product `(panel, localFeature)` on the output.
Arithmetic takes place in a commutative semiring. Prove:

1. For all `lanes features heads : ℕ` and
   `q < lanes`, `f < features`, `h < heads`, integer slot
   rotation by `r * (lanes*features)` modulo the number of
   slots equals the packed index with head `(h+r) % heads`,
   preserving the physical query and feature.
2. The ideal eight-head value fold for each query and
   feature equals the corresponding panel evaluation using
   the shared evaluated gate. This is an arbitrary-head
   statement, with a feature bijection from panel/local to
   logical features. The gate weights and value/mean entries
   are arbitrary. No claim of CKKS bit identity or security is
   implied.
