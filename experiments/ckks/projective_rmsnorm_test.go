package refresh

import (
	"math"
	"testing"
)

// TestProjectiveRMSNormCKKS compares encrypted CKKS evaluation of RMSNorm(n / d; eps) on
// a single-head cut (public d in [0.5, 2.0], h=8, eps=0.05) across:
//   - Baseline (explicit reciprocal): approximate 1/d via 3 Newton-Raphson iterations
//     from public midpoint y0=0.8, multiply x = n * inv(d), form mean(x^2)+eps,
//     approximate invSqrt via 4 Newton iterations, multiply x * invSqrt.
//   - Projective (n, d): skip 1/d completely; form S = mean(n^2) + eps*d^2, approximate
//     invSqrt(S) via 4 Newton iterations, multiply n * invSqrt(S).
//   - Residual merge gate: add two projective branches (n1, d1) and (n2, d2) via
//     (d2*n1 + d1*n2, d1*d2), measuring extra level consumption and wider S range.
//   - Negative-d falsifier: d = -1.25 flips sign in projective RMSNorm as proved in Lean.
func TestProjectiveRMSNormCKKS(t *testing.T) {
	const h = rmsSlots
	const eps = 0.05
	n1 := []float64{0.45, -0.30, 0.60, -0.15, 0.25, -0.50, 0.35, -0.20}
	d1 := 1.25

	fixture := newRMSFixture(t, 26)
	eval := fixture.eval
	encryptVec, encryptScalar, decodeHead := fixture.encryptVec, fixture.encryptScalar, fixture.decodeHead
	mulRescale, mulConstRescale, meanSq := fixture.mul, fixture.scalarRescale, fixture.meanSquare
	newtonInv, newtonInvSqrt := fixture.inv, fixture.invRoot

	idealRMSNorm := func(x []float64) []float64 {
		ms := 0.0
		for _, v := range x {
			ms += v * v
		}
		ms /= float64(len(x))
		inv := 1.0 / math.Sqrt(ms+eps)
		out := make([]float64, len(x))
		for i, v := range x {
			out[i] = v * inv
		}
		return out
	}
	maxErr := func(a, b []float64) float64 {
		d, err := realSlotMaxError(a, b)
		return must(t, d, err)
	}

	// ---- 1. Baseline explicit reciprocal + RMSNorm ----
	ctN1 := encryptVec(n1)
	ctD1 := encryptScalar(d1)
	startLvl := ctN1.Level()

	ctInvD := newtonInv(ctD1, 0.8, 3) // 6 levels
	ctX := mulRescale(ctN1, ctInvD)   // +1 level
	ctMeanX2 := meanSq(ctX)           // +2 levels
	ctSx, err := eval.AddNew(ctMeanX2, eps)
	if err != nil {
		t.Fatalf("add eps: %v", err)
	}
	ctInvSqrtX := newtonInvSqrt(ctSx, 2.0, 4)
	ctOutBase := mulRescale(ctX, ctInvSqrtX)
	baseDepth := startLvl - ctOutBase.Level()
	gotBase := decodeHead(ctOutBase)

	// ---- 2. Projective RMSNorm (no 1/d!) ----
	ctN1p := encryptVec(n1)
	ctD1p := encryptScalar(d1)
	ctMeanN2 := meanSq(ctN1p)
	ctD1Sq := mulRescale(ctD1p, ctD1p)
	ctEpsD2 := mulConstRescale(ctD1Sq, eps)
	ctSp, err := eval.AddNew(ctMeanN2, ctEpsD2)
	if err != nil {
		t.Fatalf("add proj S: %v", err)
	}
	ctInvSqrtP := newtonInvSqrt(ctSp, 1.5, 4)
	ctOutProj := mulRescale(ctN1p, ctInvSqrtP)
	projDepth := startLvl - ctOutProj.Level()
	gotProj := decodeHead(ctOutProj)

	xIdeal := make([]float64, h)
	for i := range n1 {
		xIdeal[i] = n1[i] / d1
	}
	wantSingle := idealRMSNorm(xIdeal)
	errBase := maxErr(gotBase, wantSingle)
	errProj := maxErr(gotProj, wantSingle)

	// ---- 3. Adversarial residual merge: (n1/d1) + (n2/d2) = (d2*n1 + d1*n2) / (d1*d2) ----
	// Constructive residual addition (n2 = n1) with d1=1.8, d2=1.9 (both inside [0.5, 2.0]):
	// cross-multiplication scales S quadratically to ~2.5, pushing S*y0^2 > 3 so the
	// single-head initializer y0=1.5 DIVERGES in Newton-Raphson!
	const d1Merge = 1.8
	const d2Merge = 1.9
	ctN1r := encryptVec(n1)
	ctD1r := encryptScalar(d1Merge)
	ctN2r := encryptVec(n1)
	ctD2r := encryptScalar(d2Merge)
	t1 := mulRescale(ctD2r, ctN1r)
	t2 := mulRescale(ctD1r, ctN2r)
	ctNmerge, err := eval.AddNew(t1, t2)
	if err != nil {
		t.Fatalf("add merged n: %v", err)
	}
	ctDmerge := mulRescale(ctD1r, ctD2r)
	ctMeanMerge := meanSq(ctNmerge)
	ctDmergeSq := mulRescale(ctDmerge, ctDmerge)
	ctEpsDmergeSq := mulConstRescale(ctDmergeSq, eps)
	ctSmerge, err := eval.AddNew(ctMeanMerge, ctEpsDmergeSq)
	if err != nil {
		t.Fatalf("add Smerge: %v", err)
	}
	ctInvSqrtMergeUnretuned := newtonInvSqrt(ctSmerge, 1.5, 4)
	gotMergeUnretuned := decodeHead(mulRescale(ctNmerge, ctInvSqrtMergeUnretuned))
	ctInvSqrtMergeRetuned := newtonInvSqrt(ctSmerge, 0.6, 5)
	ctOutMerge := mulRescale(ctNmerge, ctInvSqrtMergeRetuned)
	mergeDepth := startLvl - ctOutMerge.Level()
	gotMerge := decodeHead(ctOutMerge)

	xMergeIdeal := make([]float64, h)
	for i := range n1 {
		xMergeIdeal[i] = n1[i]/d1Merge + n1[i]/d2Merge
	}
	wantMerge := idealRMSNorm(xMergeIdeal)
	errMerge4 := maxErr(gotMergeUnretuned, wantMerge)
	errMerge := maxErr(gotMerge, wantMerge)

	// ---- 4. Negative-denominator falsifier (d = -1.25 flips sign!) ----
	ctNneg := encryptVec(n1)
	ctDneg := encryptScalar(-d1)
	ctMeanNeg := meanSq(ctNneg)
	ctDnegSq := mulRescale(ctDneg, ctDneg)
	ctEpsDnegSq := mulConstRescale(ctDnegSq, eps)
	ctSneg, err := eval.AddNew(ctMeanNeg, ctEpsDnegSq)
	ctSneg = must(t, ctSneg, err)
	ctInvSqrtNeg := newtonInvSqrt(ctSneg, 1.5, 4)
	ctOutNeg := mulRescale(ctNneg, ctInvSqrtNeg)
	gotNeg := decodeHead(ctOutNeg)
	xNegIdeal := make([]float64, h)
	for i := range n1 {
		xNegIdeal[i] = n1[i] / (-d1)
	}
	wantNeg := idealRMSNorm(xNegIdeal)
	errNegWrong := maxErr(gotNeg, wantNeg)
	// Confirm gotNeg approximates -wantNeg
	negWantNeg := make([]float64, h)
	for i := range wantNeg {
		negWantNeg[i] = -wantNeg[i]
	}
	errNegFlipped := maxErr(gotNeg, negWantNeg)

	if errBase > 1e-4 || errProj > 1e-4 || errMerge > 1e-4 {
		t.Fatalf("RMSNorm error too large: base=%.3e proj=%.3e merge=%.3e", errBase, errProj, errMerge)
	}
	if projDepth >= baseDepth {
		t.Fatalf("expected projective RMSNorm to consume strictly fewer levels than explicit reciprocal: proj=%d base=%d", projDepth, baseDepth)
	}
	if mergeDepth <= projDepth {
		t.Fatalf("expected cross-denominator residual merge to consume extra depth: merge=%d proj=%d", mergeDepth, projDepth)
	}
	if errMerge4 < 1e-2 {
		t.Fatalf("expected unretuned single-head y0=1.5 to suffer domain-shift failure after cross-denom merge: err=%.3e", errMerge4)
	}
	if errNegWrong < 1.0 || errNegFlipped > 1e-4 {
		t.Fatalf("expected negative-d falsifier to flip sign cleanly: wrong=%.3e flipped=%.3e", errNegWrong, errNegFlipped)
	}

	// ---- 5. Domain-extreme Newton falsifier (d=0.50, small n -> S_proj=0.0125; y0=1.5 4-iter fails!) ----
	nTiny := []float64{0.01, -0.01, 0.01, -0.01, 0.01, -0.01, 0.01, -0.01}
	ctNtiny := encryptVec(nTiny)
	ctDlow := encryptScalar(0.50)
	ctMeanTiny := meanSq(ctNtiny)
	ctDlowSq := mulRescale(ctDlow, ctDlow)
	ctEpsDlowSq := mulConstRescale(ctDlowSq, eps)
	ctSlow, err := eval.AddNew(ctMeanTiny, ctEpsDlowSq)
	ctSlow = must(t, ctSlow, err)
	ctInvSqrtLow := newtonInvSqrt(ctSlow, 1.5, 4)
	gotLow := decodeHead(mulRescale(ctNtiny, ctInvSqrtLow))
	xLowIdeal := make([]float64, h)
	for i := range nTiny {
		xLowIdeal[i] = nTiny[i] / 0.50
	}
	errLowDomain := maxErr(gotLow, idealRMSNorm(xLowIdeal))
	if errLowDomain < 1e-2 {
		t.Fatalf("expected fixed-4-iter Newton y0=1.5 to fail at domain extreme d=0.50, n~0: err=%.3e", errLowDomain)
	}

	t.Logf("Baseline explicit 1/d + RMSNorm (midpoint d=1.25): depth=%d err=%.3e", baseDepth, errBase)
	t.Logf("Projective (n, d) RMSNorm (midpoint d=1.25):       depth=%d err=%.3e (saved %d levels vs midpoint Newton)", projDepth, errProj, baseDepth-projDepth)
	t.Logf("Projective domain-extreme falsifier (d=0.50, n~0.01, same y0=1.5 4-iter): err=%.3e (fails uniform convergence)", errLowDomain)
	t.Logf("Projective + 1 merge (d1=1.8,d2=1.9, unretuned y0=1.5 4-iter): err=%.3e (diverged out of Newton basin)", errMerge4)
	t.Logf("Projective + 1 merge (d1=1.8,d2=1.9, retuned y0=0.6 5-iter):   depth=%d err=%.3e (+%d levels over single-head)", mergeDepth, errMerge, mergeDepth-projDepth)
	t.Logf("Negative-d falsifier (d=-1.25):  err_vs_true=%.3e err_vs_negated=%.3e", errNegWrong, errNegFlipped)
}
