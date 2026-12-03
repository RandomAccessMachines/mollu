# Batch 235 · Sparse packed extraction preserves the phase but the direct selector bank exceeds budget

The B166 coefficient ciphertext supports exact key-free extraction to three rank-16, degree-1,024 module panels. The direct BatchBoot Algorithms 2–3 port is rejected for the B168 workload. One admissible unsigned support arrangement already needs **176,160,768 B** in fresh mask-seeded selector bodies at the original lookup pitch, against **64,493,158 B** for the complete B168 bank. A lower-degree common-bank model can bring the serialized-body subtotal inside the cap, while the same schedule still visits more than 48 billion logical coefficients before the return. This batch supplies an exact phase result and a scoped cost rejection. [Frozen protocol](235-sparse-batch-ingress-spec.md) · [Raw exact receipt](../../benchmarks/batch-235-sparse-batch-ingress.json)

## The three actual modules

The public B166 coefficient layout is at degree 16,384. It places each job at `16·label+g`, for residues `g=0,1,2` carrying 112, 112 and 32 jobs. With `Y=X^16` and `a=Σ_b X^b A_b(Y)`, write the secret similarly as `s=Σ_b X^b S_b(Y)`. In the plus-phase convention the selected module phase is

```text
B_g(Y) + Σ_(b=0)^15 Y^[g<b] A_((g−b) mod 16)(Y) S_b(Y),
Y^1024 = −1.
```

The same equation holds after separately rounding the two original ciphertext polynomials from the active source prime `2303098641060364289` to the existing 32,768-address turn. This gives different mask coordinates to different output lanes. For a phase term supported at position `j` of a module secret, use the exact operator `T_j M_{±A} T_−j`, where `M_A` adds the public mask exponent coefficientwise and `T_j` is the signed outer shift. Consecutive shifts telescope to the encrypted support gaps used by BatchBoot. The negative contribution uses the other signed stream. Translated to BatchBoot's minus convention, the mask sign reverses. Antiperiodic outer wrap reverses the inner monomial exponent. This matches the ideal operation of masked polynomial multiplication for one output monomial per lane. [BatchBoot, §§2.2 and 4.2, Algorithms 2–3](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf) · [B166 source](166-projected-return.md) · [B178 native boundary](178-module-sign-return.md)

The exact test issues three groups of encrypted query, previous-key and current-key F20 polynomials in the archived layout. It evaluates the low-limb tensor with noiseless evaluation rows, all three fused Galois actions across two key identities and the dense-to-sparse switch algebra before taking any scalar address. The diagnostic key and masks exercise the ciphertext equations with an ideal Q1 rescale and zero switching error. All 256 selected F40 phases match the independently supplied B154 reference, and all rounded addresses satisfy the original B201 chart. The module computation also matches all 3,072 ambient coordinates in a separate alternating-sign control. Dropping the factor `Y` corrupts 112 selected addresses.

| Head-0 witness | Coefficient | Rounded signed address | B201 high/fine codes |
|---|---:|---:|---|
| Tokens (259, 421) | 0 | 5,770 | (65,534, 21,503) |
| Tokens (423, 111) | 432 | 459 | (27,555, −12,551) |

Both come from the same packed ciphertext and residue-zero module. Reusing coefficient zero's mask column at 432 changes the second address to 10,982 despite preserving its body. Using the same complete mask polynomial across lanes is valid. The necessary antiperiodic coefficient selections differ. [Exact oracle](../../experiments/sparse_batch_ingress.py)

## Paid scope

The pinned archive's B037/B038 path checks stock centering and zero-exponent behavior at degree 2,048. The original smoke also rounded every (64)-bit mask to zero. Its C issuer assigns references to four ordinary/tau zero-one templates. A branch's shared-object pattern reveals public information about the selector and offers no comparable hidden-support key budget. B039 instead issues seven fresh RGSW spectra per radix-four digit, with four ordinary branches, three transformed nonzero-offset branches and the ordinary zero-offset branch reused in the transformed case. The B235 budget grants that direct protected geometry, a single gadget digit, rank one and ordinary mask-only seeding. Variable width and sign privacy require additional treatment. [Pinned archive](https://doi.org/10.5281/zenodo.17936945) · [B037/B038 audit](../decisions/batches-037-038.md) · [B039 fresh issuance](../../experiments/batchboot_signed_main.c)

The B166 H32 support law admits all 32 nonzero entries in one module component at outer indices 31, 62, …, 992. Those 32 gaps need 96 radix-four digits before the endpoint. Every full-degree fresh RGSW body costs `2·16384·8` bytes with a single torus limb. Even discarding the endpoint and all signed, layout and privacy overhead, this realizes the 176,160,768 B body subtotal. Expanded coefficient words cost 352,321,536 B. The fixed-width unsigned control permits 32 support gaps and 16 endpoints at five radix-four digits each. One hidden ten-bit rotation can read any of the 1,024 outer positions for a selected output. Supporting just the 256 named positions therefore requires a different encrypted selection method.

| Direct fixed-width model | Count |
|---|---:|
| Three outer panels, dense positions | 3,072 |
| Degree-16,384 external products | 2,949,120 |
| Logical carrier coefficient visits | 48,318,382,080 |
| Same-coefficient work with degree-512 strands | 94,371,840 external products |

The lower-geometry strand stress gives **55,968,464 B** before headers and unresolved setup or privacy material. It combines compatible reused degree-512 rows across the full logical carrier, seed bodies across all three qPR limbs and the return below. The coefficient visits are about 14.1× the B229 gain-and-carry work model. They describe arithmetic traversal, separate from FFT count, physical traffic, CPU latency and security. The measured B168 CPU median of 206.968 ms was diagnostic, so it supplies a workload target without giving a speed ratio to this exact model. [B229 independent-address work](229-packed-selector.md) · [B168 measured workload](168-shared-weighted.md)

## Return cost and decision

The charged model grants a canonical (P t^{-1}) gain at coefficient zero under a degree-16,384 secret of the form (v(X^2)), with (v) the B221 degree-8,192 receiver key. It uses q=87,961,108,481, P=4,503,599,627,763,713 and R=2,305,843,009,211,662,337. Each scalar takes a normalized full Trace before an even-limb extraction. This extraction preserves the phase under the stated key embedding. Then the public query Lagrange polynomial places the gain at indices `512·ell+head` in the appropriate panel. The exact program checks all 1,536 field-and-fragment gain values. It also counts 14 distinct full-cap Trace keys (22,020,096 B expanded or 11,010,048 B seeded bodies), 21,504 Galois applications, 1,536 public interpolation products, and B221's 262,240 B shared relin. The latter serves the existing 12 QP tensors, 12 low relinearizations and six encrypted skip additions. The 3,408,496 B source bank comes from B178's actual relin, low switch and two Trace keys. A stock torus rotor does not supply this odd-field input. Physical centered gain lifts, output error and the joint transcript of the embedded secret remain open for this modeled return. B228's available protected receiver covers one real head, one field and 64 active plus 448 padded coefficients. [B221 receiver](221-split-residual.md) · [B228 protected receiver](228-fused-constant-projection.md)

B221's tail also uses six encrypted high-branch mean additions and 12 centered degree-two lowerings. Independent review identified a cheaper return within the same embedded-secret model. Extract both even limbs first, then project to the constant using a 13-step Trace at degree 8,192. Both orders select the same ideal constant, and the oracle checks both prime limbs on all small-ring basis polynomials. This order requires **19,968** Galois applications and **10,223,616 B** expanded Trace payload, or **5,111,808 B** of seeded bodies. It reduces the optimistic small-strand subtotal to **50,070,224 B**. The distinct switching errors and the packed weighted precision gate remain open. The initial direct-bank rejection and the EMP coefficient visits are unaffected.

Retain the exact sparse module extraction. Close the fresh full-degree BatchBoot port at the measured incumbent's key cap, and leave the fixed-width small-strand variant unallocated on its arithmetic model. A distinct sparse producer would have to restrict the live outer positions without revealing support, or avoid the encrypted outer shift entirely. The first useful gate is a two-lane exact phase check at that changed boundary with the real mask columns still distinct and an explicit odd-field return. No native timing or matched-security comparison was run.

## Reproduce

Use the repository's pinned BatchBoot archive from B037, with the existing SHA-256 recorded in the exact receipt. The replay ran under an ordinary one-CPU allocator lease on macOS ARM64.

```sh
python3.12 -B tools/research_resources.py run \
  --owner mollu-b235-sparse-ingress --kind experiment --cpu 1 --ram-mib 512 \
  --scratch-mib 32 --wait-seconds 30 -- python3.12 -B \
  -m experiments.sparse_batch_ingress --batchboot "$MOLLU_BATCHBOOT_ARCHIVE" --verify
```
