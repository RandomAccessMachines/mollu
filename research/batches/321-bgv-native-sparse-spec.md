# B321 · Exact small-message packing for the N8192 BGV control

Frozen on 2026-12-04 before execution. Start with B316's Q
basis and split `T = 147457`, full rank-8192 standard secret
ring and empty P. Use the same 4,096 logical queries through
the model. Encode in the degree-4096 message ring and embed
by `Y = X²`. Decode by averaging each pair of roots of `Y`
from the decrypted full-ring phase, then using the smaller
native message decoder. Preserve both divisions, three frame
sizes and original scale tags. This changes ingress and release
representations with the original masked ambient arithmetic.

Use one transparent B301 fixture and new independent key draws
on B303, B301 twice, and `mollu/b316/fresh/v1`. Check all
hidden states, original scores, live contrast and terminal
field square with canonical integer release at the same exact
gate. Save full ambient phase arrays and use the smaller
CRT slot ordering to check actual release. Track even and odd
wraps separately. An odd coefficient can affect the even square
through a cross component. No latency or security claim is part
of this qualification. Preserve the B316 incumbent as measured
correctness evidence regardless of the outcome.
