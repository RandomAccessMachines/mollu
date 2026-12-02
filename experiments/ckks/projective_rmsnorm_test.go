package refresh

import (
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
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
	const h = 8
	const eps = 0.05
	n1 := []float64{0.45, -0.30, 0.60, -0.15, 0.25, -0.50, 0.35, -0.20}
	d1 := 1.25

	// Deep enough leveled CKKS chain (no bootstrap needed to compare exact level consumption).
	logQ := make([]int, 26)
	logQ[0] = 55
	for i := 1; i < len(logQ); i++ {
		logQ[i] = 40
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN:            11,
		LogQ:            logQ,
		LogP:            []int{61, 61},
		LogDefaultScale: 40,
		RingType:        ring.Standard,
		Xs:              ring.Ternary{H: 64},
	})
	if err != nil {
		t.Fatalf("ckks params: %v", err)
	}
	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	rlk := kgen.GenRelinearizationKeyNew(sk)
	galEls := []uint64{
		params.GaloisElement(1),
		params.GaloisElement(2),
		params.GaloisElement(4),
	}
	gks := kgen.GenGaloisKeysNew(galEls, sk)
	evk := rlwe.NewMemEvaluationKeySet(rlk, gks...)
	eval := ckks.NewEvaluator(params, evk)
	enc := ckks.NewEncoder(params)
	encryptor := rlwe.NewEncryptor(params, sk)
	decryptor := rlwe.NewDecryptor(params, sk)

	encryptVec := func(vals []float64) *rlwe.Ciphertext {
		buf := make([]float64, params.MaxSlots())
		// Replicate across blocks of h so cyclic shifts 1,2,4 sum cleanly over h=8
		for i := 0; i < len(buf); i++ {
			buf[i] = vals[i%h]
		}
		pt := ckks.NewPlaintext(params, params.MaxLevel())
		if err := enc.Encode(buf, pt); err != nil {
			t.Fatalf("encode: %v", err)
		}
		ct, err := encryptor.EncryptNew(pt)
		if err != nil {
			t.Fatalf("encrypt: %v", err)
		}
		return ct
	}
	encryptScalar := func(v float64) *rlwe.Ciphertext {
		s := make([]float64, h)
		for i := range s {
			s[i] = v
		}
		return encryptVec(s)
	}
	decodeHead := func(ct *rlwe.Ciphertext) []float64 {
		out := make([]float64, params.MaxSlots())
		if err := enc.Decode(decryptor.DecryptNew(ct), out); err != nil {
			t.Fatalf("decode: %v", err)
		}
		return out[:h]
	}

	mulRescale := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
		res, err := eval.MulRelinNew(a, b)
		if err != nil {
			t.Fatalf("mulRelin: %v", err)
		}
		if err := eval.Rescale(res, res); err != nil {
			t.Fatalf("rescale: %v", err)
		}
		return res
	}
	mulConstRescale := func(a *rlwe.Ciphertext, c float64) *rlwe.Ciphertext {
		res, err := eval.MulNew(a, c)
		if err != nil {
			t.Fatalf("mulConst: %v", err)
		}
		if err := eval.Rescale(res, res); err != nil {
			t.Fatalf("rescaleConst: %v", err)
		}
		return res
	}
	meanSq := func(v *rlwe.Ciphertext) *rlwe.Ciphertext {
		sq := mulRescale(v, v)
		acc := sq.CopyNew()
		for _, rot := range []int{1, 2, 4} {
			r, err := eval.RotateNew(acc, rot)
			if err != nil {
				t.Fatalf("rotate %d: %v", rot, err)
			}
			if err := eval.Add(acc, r, acc); err != nil {
				t.Fatalf("add rot: %v", err)
			}
		}
		return mulConstRescale(acc, 1.0/float64(h))
	}

	// Encrypted Newton-Raphson for 1/d: y_{k+1} = y_k * (2 - d * y_k)
	newtonInv := func(d *rlwe.Ciphertext, y0 float64, iters int) *rlwe.Ciphertext {
		y := encryptScalar(y0)
		for i := 0; i < iters; i++ {
			dy := mulRescale(d, y)
			// 2 - dy
			negDy, err := eval.MulNew(dy, -1.0)
			if err != nil {
				t.Fatalf("neg: %v", err)
			}
			twoMinus, err := eval.AddNew(negDy, 2.0)
			if err != nil {
				t.Fatalf("add2: %v", err)
			}
			y = mulRescale(y, twoMinus)
		}
		return y
	}

	// Encrypted Newton-Raphson for 1/sqrt(S): y_{k+1} = 0.5 * y_k * (3 - S * y_k^2)
	newtonInvSqrt := func(s *rlwe.Ciphertext, y0 float64, iters int) *rlwe.Ciphertext {
		y := encryptScalar(y0)
		for i := 0; i < iters; i++ {
			y2 := mulRescale(y, y)
			sy2 := mulRescale(s, y2)
			negSy2, err := eval.MulNew(sy2, -1.0)
			if err != nil {
				t.Fatalf("neg: %v", err)
			}
			threeMinus, err := eval.AddNew(negSy2, 3.0)
			if err != nil {
				t.Fatalf("add3: %v", err)
			}
			halfY := mulConstRescale(y, 0.5)
			y = mulRescale(halfY, threeMinus)
		}
		return y
	}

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
		m := 0.0
		for i := range a {
			if d := math.Abs(a[i] - b[i]); d > m {
				m = d
			}
		}
		return m
	}

	// ---- 1. Baseline explicit reciprocal + RMSNorm ----
	ctN1 := encryptVec(n1)
	ctD1 := encryptScalar(d1)
	startLvl := ctN1.Level()

	ctInvD := newtonInv(ctD1, 0.8, 3)         // 6 levels
	ctX := mulRescale(ctN1, ctInvD)           // +1 level
	ctMeanX2 := meanSq(ctX)                   // +2 levels
	ctSx, err := eval.AddNew(ctMeanX2, eps)
	if err != nil {
		t.Fatalf("add eps: %v", err)
	}
	ctInvSqrtX := newtonInvSqrt(ctSx, 2.0, 4) // +12 levels (Wait: check depth!)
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
	ctSneg, _ := eval.AddNew(ctMeanNeg, ctEpsDnegSq)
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
	ctSlow, _ := eval.AddNew(ctMeanTiny, ctEpsDlowSq)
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
