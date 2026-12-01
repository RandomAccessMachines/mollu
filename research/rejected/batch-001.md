# Batch 001 counterexamples

These failures are preserved to constrain subsequent candidates.

| Hypothesis | Witness | Disposition |
| --- | --- | --- |
| The formal sumset always equals the active product support | Four cyclic slots. $(I-R^2)(I+R^2)=I-R^4=0$ even though both factors have support $\{0,2\}$. | Exact sumset equality needs a noncancellation condition. |
| Combining two public linear layers always reduces online work | Sixteen slots, supports $\{0,1,2,3\}$ and $\{0,4,8,12\}$, all mask entries positive. Separate BSGS takes four rotations and eight masks. One-layer fusion takes at least six rotations and sixteen masks. | Fewer levels can cost more operations and keys. A 128-slot encrypted variant reproduces the direction. |
| A public linear map can move through arbitrary nonlinear refresh work | For $f(x)=x^2$ and $A(x)=2x$, input $1$ gives $f(A(1))=4$ and $A(f(1))=2$. | Fusion crosses adjacent linear factors only in the accepted model. |
| Rescale can be freely moved across a linear map | Doubling after rounding $1/2$ yields 0 or 2 depending on the tie rule. Rounding after doubling $1/2$ yields 1. | Finite rounding cannot be justified by the exact slot identity. |
| Coefficient convolution is multiplicative under a general matrix secret | $s=E_{11}$, $r=E_{12}$, operands $(0,1)$ and $(r,0)$. The product phase is $sr=r$. The convolution phase is $rs=0$. | Refuted. The universal property forces centrality. |
| Precision eligibility checked by truncated residual alone | $g=2$, $E=3$, $b=1$, $B=6$, and refresh error $e=0$. Truncation yields allowance 0 although the required bound is 7. | Reject when incoming spent budget exceeds the limit before dividing. |
| The same public mask can be published in two gadget rows without revealing the payload | $q=31$, $B=7$, $s=1-X$, $a=5+3X$, $e_0=1-X$, $e_1=-1+X$. Row subtraction and rounding give $s^2=-2X$. | Refuted for the specified correlated distribution. |
| Integer spacing may be exactly twice the error-difference bound | $d=4$, $E=1$, $t=0$, difference error $2$. Integer rounding of $(d\,t+2+d/2)/d$ gives 1. | The strict inequality $d>4E$ matters. |
| Public BSGS rebasing reduces rotations for every support | If offset zero is active, both canonical role sets include zero. Translation loses at least one of those identities unless it is zero. | No rotation-first win for this family. |

[Exact finite regressions](../../experiments/test_finite.py), [Encrypted CPU evidence](../../benchmarks/README.md), [Lean algebra](../../Mollu.lean), [Independent review](../reviews/batch-001.md)
