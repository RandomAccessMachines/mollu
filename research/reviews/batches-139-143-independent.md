# Independent review of the bin-local native campaign

Separate contexts reviewed the plaintext algebra, key
dependencies, security interpretation and raw native data.
The exact Python oracle and receipt audit compare slot
digests in the Go tests to independently reconstructed
ideal values. The audit covered the two warmup and
occupied modes, exact prime values, stage scales,
phase-residual units, recorded source and executable
hashes, and the serialized per-level key closures.
[Exact slot oracle](../../experiments/stories_bin_local_fold.py) ·
[Persisted native replay](../../benchmarks/batches-139-143-bin-local-native-replay.json)

- **Mask and scale.** A compact inverse DFT derives the
  head-fast mask at `Y=X^2048`. The effective signed
  coefficient lift has absolute sum 1,495,138 and matches
  every native mask slot. The Q0 plaintext lift uses
  `t^-1` because native BGV multiplication supplies the
  compensating factor `t`. The centered Q2 lookup
  diagonals instead act as direct ring multipliers. The
  code implements both conventions and restores the
  terminal metadata scale to one.
- **Composed graph.** Iterated babies and giant Horner's
  negative diagonal pre-shift agree with the direct map
  on nonconstant exact slot inputs. The two four-term
  folds cover the full 16-term selector group. Halevi and
  Shoup already specify the generic minimal-key
  composition in §§4.5 and 6.3.
  [Primary source](https://www.shoup.net/papers/matmul.pdf#page=11)
- **Failures.** B139 and B140 pass every recorded stage
  through gathering and fail at `head_masked`. The B142
  first occupied output loses all slots with internal
  stages untimed. Its last warmup first fails at the final
  broadcast output. Its residual 3,198,767,263 exceeds
  the sufficient 3,008,239,715 phase guard. The original
  receipts preserve both outcomes and all timings.
  [B142 receipt](../../benchmarks/batch-142-bin-local-paired-raw.json)
- **Final sample.** An independent harness checked all
  four paired orders, the eight extra phase draws, the
  16 distinct key-bank digests and each recorded exact
  digest. B143 passes both cohorts. Q0 and P changed
  together after B142, with Q0/P about one instead of
  one-half. The largest sampled native output residual
  was 5,251,371,433 against the sufficient 12,032,958,864
  phase guard. The sample comprises 12 independent BGV
  keys, each with two packets, so it does not give a
  service-level tail bound.
  [B143 receipt](../../benchmarks/batch-143-bin-local-broadcast-raw.json)
- **Time and wire.** Independent medians reproduce
  64.8835/185.6415 ms online CPU and paired ratio
  0.34907059. The BGV bank saves 3,669,528 B; each packet
  costs 1,049,848 B more. The wire saving lasts through
  the third packet. Allocation churn and public encoded
  operands are tracked separately from wire. Kernel
  speed covers prepared inputs and the specified terminal
  result.
- **Security scope.** Relinearization rows encrypt a
  quadratic same-key message. Galois rows expose
  automorphic relations under an automorphed secret. The
  composed bank is a smaller declared subset of such
  material. Their constructions still need a joint
  security analysis. The B143 profile's raw QP width is
  approximately 240 bits and the CKKS profile is 328.413
  bits. Equal ring dimension or ordinary parameter
  guidance alone leaves concrete equivalence open. A
  raw unmasked release would also expose neighboring
  head mixtures to a decryptor. The archived tests use
  the masked all-slot output.
  [Pinned Lattigo key generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go)

The issuer-side clear gap, consistent bin and rounded
unary prerequisites limit the comparison. An encrypted
producer and a subsequent encrypted consumer must remain
in scope for a model-level architecture comparison.
