# Batch 239 · Complete classifier transaction timing protocol

Frozen 2026-12-04 KST after the B238 accuracy run and before collecting
complete transaction timings. Compare the admitted reply paths using
unchanged trained weights, all 512 encrypted inputs, both degree-two
layers and all ten rounded scores. Use the existing N=4,096 and
ordered modulus profiles, with standard CKKS's complex paired reply,
CI-CKKS's direct four-column reply, and BGV's ten-column exact reply.
All three use the same tight-frame codec and an empty evaluation-key
bank. The request uses 64 encrypted columns. The result concerns
this trained classifier, with matched security left open.

Keep the two existing B047 public confirmation batches of 512 distinct
queries each. Within a block, every arm independently issues a fresh
symmetric key and encrypts the same public inputs. Run one disjoint
extrema warmup per arm. Twelve independent blocks visit orders ABC,
BCA, CAB, ACB, CBA and BAC twice, with A=BGV, B=standard CKKS,
C=CI-CKKS. The observation of interest is the full in-process
transaction from public quantization and encryption through opening
the request frame, both encrypted layers, reply combining, both reply
frame directions, decryption, reconstruction and integer release.
Key and plan setup, expected-score validation, and hidden diagnostics
are outside the timer. Capture wall and process CPU time and allocation
volume within the same boundaries. No network duration is inferred.

Execute serially with GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=2200MiB.
The local allocator's exclusive grant and bound process observer are
required for eligible timings. Stop after the first eligible campaign.
Allow three started attempts only for operational or isolation failure.
An accuracy failure closes the series as executed. Score and hidden
gates retain exact BGV output and finite CKKS error at most 0.25. The
paired complex standard reply also retains its joint gate at 0.25.
There must be 72 timed 512-query transactions and 36 passing warmups.
Require 6,946,848 B requests and the B049/B236/B238 reply bytes for
each arm, respectively 1,356,832 B, 296,992 B and 445,472 B.

The primary speed statistic is the median ratio of complete wall
times, using each arm's sum of both held-out batches within a key
block. Process CPU is a parallel check. Keep all block and order
results, absolute times and cutoffs. Use the incumbent 5% paired
median improvement with all block ratios below one, and require a
strict complete-wire reduction for a joint speed-and-wire win. BGV
has higher complete wire than both qualified packed CKKS paths before
timing. This experiment can locate a real runtime tradeoff and cannot
reverse that arithmetic. The smallest qualifying wire arm remains
the standard control for any replacement mechanism.

[Existing complete transaction boundary](049-compact-column-transport.md) ·
[Standard packed reply](236-keyless-packed-reply.md) ·
[Real four-column qualification](238-ci-quarter-reply.md)
