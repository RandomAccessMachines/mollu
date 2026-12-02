# Batch 053 compare the shortest supported prefixes

Freeze after the Batch 052 common-basis measurements and
before this run. Keep the five circuits, fitted polynomials,
step size, captured input features and output gates fixed.
Give every circuit the shortest prefix required by its
implemented schedule. The separate and split library gate
use all eight Q primes. The balanced factored, terminal
complex-step and real complex-step circuits use the first
seven. Keep the same `P=4503599627763713`, ring degree,
packing, scale, key capping rule and level-zero release.
[Common-basis protocol and exact Q order](052-interval-controlled-ffn.md)

Use the same compiled runner and frozen five-arm order.
Use four fresh key blocks, the same disjoint warmup rows,
and the two frozen width-32 evaluation batches per block.
This is a diagnostic comparison of independently tuned
deployments. Ciphertext chain bytes and every key cap are
charged as realized. Keep the common-basis result separate.

The main contrast is real complex-step against the fastest
passing real-output control among separate, split and
factored. Require the same 5% paired median improvement and
favorable median in every key block. Require a material saving
without extra key or wire bytes for the cheaper-and-faster
criterion. Also report real complex-step versus balanced
factoring directly, since the two share the seven-prime prefix.
The terminal comparison has a different release contract.

Preserve all observations and use one run. A gate failure
closes the submitted prefix comparison. A slower control
remains part of the baseline data. Equal ring degree and an
ordered modulus prefix give a precise exposure comparison
within the ordinary encryption law. Rotation and relin
exposures and joint security still require separate treatment.
This run uses the shared CPU and remains diagnostic.

After closing the timing comparison, inspect the degree-six
and degree-eight interpolants already exported by Batch 052
against the original model gates alone. Use the already
released 256-row cohort and hold their coefficient bytes
and complex step fixed. This conditional analysis tests
whether a cheaper approximation merits its own fresh
comparison. It gives no new timing credit.
