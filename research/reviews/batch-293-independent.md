# Independent review · B293 first-order power feedback

The public feedback pilot passes. Both proposed shortcuts for materializing its correction at the original scale fail exact noiseless ring checks. The failures concern the selected payload and canonical representative rules. A carried numerator still works algebraically at its larger scale. [Frozen pilot](../batches/293-error-feedback-spec.md) · [Counterexample replay](../../experiments/replay_b293_auxiliary_lowering.py)

## Public precision result

I replayed source `87120072bd5f01ae5a907cb40c29c3a621fbfcb9` on Python 3.12.12 and macOS arm64. The twenty archived positions give maximum upper error summaries of `0.0270147226143` for the stored powers, `0.0004081058219` for the ideal powers, and `0.0004081055981` for the first-order correction. The directed bounds reject the first and qualify the other two at `5e-4`. Receipt SHA-256 is `fcd48420df4e1f511f0cda71644eaa848180e81011844d9633a7eec7023926d8`. [Public pilot receipt](../../benchmarks/batch-293-error-feedback-pilot.json)

For the predecessor's stored value \(p\) and its error \(\delta=p-t\) relative to the ideal value \(t\), the next local error is \(4p\delta-2\delta^2+\eta\). The corrected recurrence keeps \(4pE+\eta\). It leaves \(-2\delta^2\) and the propagated difference between \(E\) and \(\delta\). The pilot supplies each exact \(\eta\). A retained rescale remainder accounts for a term in \(\eta\). Earlier relinearization and the encoding of the Chebyshev constant can contribute separately. A complex packing identity can carry the propagation term once the correction has compatible phase and scale. [Feedback handoff](../handoffs/first-order-power-feedback.md)

## Auxiliary lowering counterexamples

For componentwise centered rescaling, write \(U=dV+R\) with \(R\) the centered coefficient residues modulo \(d\). Write \(\nu\) for the intended phase of \(V\) at scale \(S\) and \(\rho\) for the remainder phase. Even granting compatible lifts and no other residuals, the next Chebyshev square needs the first-order term \(4\nu\rho/(dS^2)\). A hypothetical row with \(h=\lfloor P/d\rfloor\) replaces the ideal factor \(1/d\) with \(h/P=1/d-(P\bmod d)/(Pd)\). For pre-lowering phase \(hW+\epsilon\) with \(W=4\nu\rho\), the output phase is congruent to \((hW+\epsilon-\sigma)/P\) modulo the retained basis in compatible integer representatives. Here \(\sigma\) is the phase of the componentwise centered P remainders. In the zero-mask and zero-error case this is the rounded quotient of \(hW\) by P. Take \(d=5,P=13,U=11\). Then \(V=2,R=1,W=8\) and the desired rounded quotient is 2, while the proposed one is 1. The nonzero ratio defect \(dh-P=-3\) produces this mismatch without any lift ambiguity. The stock gadget issuer multiplies by P and only writes the payload into Q coordinates. The proposed row also needs a defined P-limb payload and its own joint exposure analysis. [Pinned gadget definition](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/gadgetciphertext.go#L172-L237) · [Pinned lowering](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L213-L256)

Taking \(P=d\) fixes the scalar ratio. The map from \((V,R)\) to \((U,R)\) has determinant \(d\). Thus \(V\mapsto V+MK\) preserves the original data modulo \(dM\) and can change its d-limb. Centering each component makes one computable choice of lift. Its phase can still differ from the intended small phase by a multiple of \(M\).

In \(\mathbb Z[X]/(X^2+1)\) use \(s=X\), \(d=5\), \(M=41\), and \(R=(1,0)\). Both rows below have centered source components, source phase \(-4\) modulo 205, and reduced phase \(-1\) modulo 41. The desired correction is \(\operatorname{round}(-4/5)=-1\). The experiment uses exact centered lowering.

| Canonical lifting rule | V components | Lifted product phase | Correction after component lowering |
|---|---|---:|---:|
| Lift factors before multiplication | \((20,-20X)\) | 160 | −9 |
| Multiply at M and lift the resulting components | \((5,6X)\) | 37 | 7 |

In the first row both divisions by five are exact, isolating the wrap effect from ordinary rounding. For \(M=40k+1\) the two errors are \(\pm(M-1)/5\) despite the same small intended phases. The replay checks 32 such moduli. The displayed case uses distinct splitting primes. The undivided numerator \(d(2\nu^2-S^2)+4\nu\rho\) is invariant modulo M to both lift choices. It is 1 in both examples at \(S=1\). Its scale is \(dS^2\). Thus a numerator-first representation still requires sufficient centered headroom and a compatible next operation. The witnesses do not rule out an explicit carry mechanism or a different encrypted circuit. [Exact ring checks](../../experiments/replay_b293_auxiliary_lowering.py)

Both commands passed in the checked environment. This review used public arithmetic and source inspection. Encrypted accuracy, related-key security, amortized cost and end-to-end integration remain open.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b293_error_feedback.py --verify
python3.12 -B experiments/replay_b293_auxiliary_lowering.py
```
