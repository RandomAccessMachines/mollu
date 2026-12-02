package refresh

import (
	"math"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
)

// TestConjugateInvariantRealRefresh compares matched real-slot execution of
//
//	affine -> square activation -> refresh -> affine
//
// under symmetric online timers (Encode/Encrypt/Decrypt/Decode excluded from all arms):
//  1. Arm 1 (Standard separate): ring.Standard (LogN=11), 2 separate 64-slot cts (2 bootstraps);
//  2. Arm 1b (Standard packed counter-baseline): ring.Standard (LogN=11), packs both 64-slot
//     real vectors into one 128-slot ciphertext (1 bootstrap, no DomainSwitcher keys);
//  3. Arm 2 (CI single): ring.ConjugateInvariant (LogN=10, half residual degree), 1 ct;
//  4. Arm 3 (CI paired): ring.ConjugateInvariant (LogN=10), 2 cts via BootstrapMany (1 Std refresh).
//
// Security note: LogN=10 CI vs LogN=11 Standard is equal-slot, NOT equal-security; at equal
// lattice dimension N, CI gives 2x more real slots per ciphertext (same ciphertext byte size).
func TestConjugateInvariantRealRefresh(t *testing.T) {
	const logSlots = 6
	const numSlots = 1 << logSlots // 64 real slots per vector

	inA := make([]float64, numSlots)
	inB := make([]float64, numSlots)
	w1 := make([]float64, numSlots)
	b1 := make([]float64, numSlots)
	w2 := make([]float64, numSlots)
	b2 := make([]float64, numSlots)
	for i := 0; i < numSlots; i++ {
		u := float64(i)/float64(numSlots) - 0.5
		inA[i] = 0.25 * math.Cos(2.0*math.Pi*u)
		inB[i] = 0.22 * math.Sin(2.0*math.Pi*u)
		w1[i] = 0.6 + 0.1*math.Sin(float64(i))
		b1[i] = 0.05 * math.Cos(float64(i))
		w2[i] = 0.7 - 0.1*math.Cos(float64(i))
		b2[i] = -0.04 * math.Sin(float64(i))
	}

	idealCut := func(x []float64) []float64 {
		out := make([]float64, len(x))
		for i := range x {
			h := w1[i]*x[i] + b1[i]
			act := h * h
			out[i] = w2[i]*act + b2[i]
		}
		return out
	}
	wantA := idealCut(inA)
	wantB := idealCut(inB)

	logNStd := 11
	logNCI := 10
	logQ := []int{55, 40, 40, 40}
	logP := []int{61}
	btpLit := bootstrapping.ParametersLiteral{
		LogN:     utils.Pointy(logNStd),
		LogP:     []int{61, 61},
		Xs:       ring.Ternary{H: 64},
		LogSlots: utils.Pointy(logSlots),
	}

	// ---- Standard CKKS setup (LogN=11) ----
	stdParams, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN:            logNStd,
		LogQ:            logQ,
		LogP:            logP,
		LogDefaultScale: 40,
		RingType:        ring.Standard,
		Xs:              ring.Ternary{H: 64},
	})
	if err != nil {
		t.Fatalf("standard params: %v", err)
	}
	stdBtpParams, err := bootstrapping.NewParametersFromLiteral(stdParams, btpLit)
	if err != nil {
		t.Fatalf("standard btp params: %v", err)
	}
	stdKgen := rlwe.NewKeyGenerator(stdParams)
	stdSk := stdKgen.GenSecretKeyNew()
	stdRlk := stdKgen.GenRelinearizationKeyNew(stdSk)
	stdBtpKeys, _, err := stdBtpParams.GenEvaluationKeys(stdSk)
	if err != nil {
		t.Fatalf("standard btp keys: %v", err)
	}
	stdEval := ckks.NewEvaluator(stdParams, rlwe.NewMemEvaluationKeySet(stdRlk))
	stdBtpEval, err := bootstrapping.NewEvaluator(stdBtpParams, stdBtpKeys)
	if err != nil {
		t.Fatalf("standard btp eval: %v", err)
	}
	stdEnc := ckks.NewEncoder(stdParams)
	stdEncryptor := rlwe.NewEncryptor(stdParams, stdSk)
	stdDecryptor := rlwe.NewDecryptor(stdParams, stdSk)

	// Arm 1: Standard CKKS separate (online timer excludes encode/encrypt/decrypt/decode)
	runStandardCut := func(vals []float64) ([]float64, int, time.Duration) {
		pt := ckks.NewPlaintext(stdParams, stdParams.MaxLevel())
		pt.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
		if err := stdEnc.Encode(vals, pt); err != nil {
			t.Fatalf("std encode: %v", err)
		}
		ct, err := stdEncryptor.EncryptNew(pt)
		if err != nil {
			t.Fatalf("std encrypt: %v", err)
		}
		ctBytes := ct.BinarySize()

		start := time.Now()
		ptW1 := ckks.NewPlaintext(stdParams, ct.Level())
		ptW1.LogDimensions = ct.LogDimensions
		_ = stdEnc.Encode(w1, ptW1)
		ct, err = stdEval.MulRelinNew(ct, ptW1)
		if err != nil {
			t.Fatalf("std mul w1: %v", err)
		}
		_ = stdEval.Rescale(ct, ct)
		ptB1 := ckks.NewPlaintext(stdParams, ct.Level())
		ptB1.LogDimensions = ct.LogDimensions
		_ = stdEnc.Encode(b1, ptB1)
		_ = stdEval.Add(ct, ptB1, ct)
		ct, err = stdEval.MulRelinNew(ct, ct)
		if err != nil {
			t.Fatalf("std square: %v", err)
		}
		_ = stdEval.Rescale(ct, ct)
		ct, err = stdBtpEval.Bootstrap(ct)
		if err != nil {
			t.Fatalf("std bootstrap: %v", err)
		}
		ptW2 := ckks.NewPlaintext(stdParams, ct.Level())
		ptW2.LogDimensions = ct.LogDimensions
		_ = stdEnc.Encode(w2, ptW2)
		ct, err = stdEval.MulRelinNew(ct, ptW2)
		if err != nil {
			t.Fatalf("std mul w2: %v", err)
		}
		_ = stdEval.Rescale(ct, ct)
		ptB2 := ckks.NewPlaintext(stdParams, ct.Level())
		ptB2.LogDimensions = ct.LogDimensions
		_ = stdEnc.Encode(b2, ptB2)
		_ = stdEval.Add(ct, ptB2, ct)
		elapsed := time.Since(start)

		dec := make([]float64, numSlots)
		if err := stdEnc.Decode(stdDecryptor.DecryptNew(ct), dec); err != nil {
			t.Fatalf("std decode: %v", err)
		}
		return dec, ctBytes, elapsed
	}

	gotStdA, stdCtBytes, stdDurA := runStandardCut(inA)
	gotStdB, _, stdDurB := runStandardCut(inB)

	// Arm 1b: Optimized Standard CKKS counter-baseline — pack BOTH 64-slot real vectors into
	// one 128-slot (LogSlots=7) Standard ciphertext so 2 real vectors share 1 Standard bootstrap!
	stdPackedBtpParams, err := bootstrapping.NewParametersFromLiteral(stdParams, bootstrapping.ParametersLiteral{
		LogN:     utils.Pointy(logNStd),
		LogP:     []int{61, 61},
		Xs:       ring.Ternary{H: 64},
		LogSlots: utils.Pointy(logSlots + 1),
	})
	if err != nil {
		t.Fatalf("std packed btp params: %v", err)
	}
	stdPackedBtpKeys, _, err := stdPackedBtpParams.GenEvaluationKeys(stdSk)
	if err != nil {
		t.Fatalf("std packed btp keys: %v", err)
	}
	stdPackedBtpEval, err := bootstrapping.NewEvaluator(stdPackedBtpParams, stdPackedBtpKeys)
	if err != nil {
		t.Fatalf("std packed btp eval: %v", err)
	}
	inAB := append(append([]float64(nil), inA...), inB...)
	w1AB := append(append([]float64(nil), w1...), w1...)
	b1AB := append(append([]float64(nil), b1...), b1...)
	w2AB := append(append([]float64(nil), w2...), w2...)
	b2AB := append(append([]float64(nil), b2...), b2...)

	ptAB := ckks.NewPlaintext(stdParams, stdParams.MaxLevel())
	ptAB.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots + 1}
	_ = stdEnc.Encode(inAB, ptAB)
	ctAB, err := stdEncryptor.EncryptNew(ptAB)
	if err != nil {
		t.Fatalf("std packed encrypt: %v", err)
	}
	startStdPacked := time.Now()
	ptW1AB := ckks.NewPlaintext(stdParams, ctAB.Level())
	ptW1AB.LogDimensions = ctAB.LogDimensions
	_ = stdEnc.Encode(w1AB, ptW1AB)
	ctAB, _ = stdEval.MulRelinNew(ctAB, ptW1AB)
	_ = stdEval.Rescale(ctAB, ctAB)
	ptB1AB := ckks.NewPlaintext(stdParams, ctAB.Level())
	ptB1AB.LogDimensions = ctAB.LogDimensions
	_ = stdEnc.Encode(b1AB, ptB1AB)
	_ = stdEval.Add(ctAB, ptB1AB, ctAB)
	ctAB, _ = stdEval.MulRelinNew(ctAB, ctAB)
	_ = stdEval.Rescale(ctAB, ctAB)
	ctAB, err = stdPackedBtpEval.Bootstrap(ctAB)
	if err != nil {
		t.Fatalf("std packed bootstrap: %v", err)
	}
	ptW2AB := ckks.NewPlaintext(stdParams, ctAB.Level())
	ptW2AB.LogDimensions = ctAB.LogDimensions
	_ = stdEnc.Encode(w2AB, ptW2AB)
	ctAB, _ = stdEval.MulRelinNew(ctAB, ptW2AB)
	_ = stdEval.Rescale(ctAB, ctAB)
	ptB2AB := ckks.NewPlaintext(stdParams, ctAB.Level())
	ptB2AB.LogDimensions = ctAB.LogDimensions
	_ = stdEnc.Encode(b2AB, ptB2AB)
	_ = stdEval.Add(ctAB, ptB2AB, ctAB)
	stdPackedDur := time.Since(startStdPacked)
	decAB := make([]float64, 2*numSlots)
	_ = stdEnc.Decode(stdDecryptor.DecryptNew(ctAB), decAB)
	gotStdPackedA := decAB[:numSlots]
	gotStdPackedB := decAB[numSlots:]

	// ---- Conjugate-Invariant CKKS setup (LogN=10) ----
	ciParams, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN:            logNCI,
		LogNthRoot:      logNStd + 1,
		LogQ:            logQ,
		LogP:            logP,
		LogDefaultScale: 40,
		RingType:        ring.ConjugateInvariant,
		Xs:              ring.Ternary{H: 64},
	})
	if err != nil {
		t.Fatalf("ci params: %v", err)
	}
	ciBtpParams, err := bootstrapping.NewParametersFromLiteral(ciParams, btpLit)
	if err != nil {
		t.Fatalf("ci btp params: %v", err)
	}
	ciKgen := rlwe.NewKeyGenerator(ciParams)
	ciSk := ciKgen.GenSecretKeyNew()
	ciRlk := ciKgen.GenRelinearizationKeyNew(ciSk)
	ciBtpKeys, _, err := ciBtpParams.GenEvaluationKeys(ciSk)
	if err != nil {
		t.Fatalf("ci btp keys: %v", err)
	}
	ciEval := ckks.NewEvaluator(ciParams, rlwe.NewMemEvaluationKeySet(ciRlk))
	ciBtpEval, err := bootstrapping.NewEvaluator(ciBtpParams, ciBtpKeys)
	if err != nil {
		t.Fatalf("ci btp eval: %v", err)
	}
	ciEnc := ckks.NewEncoder(ciParams)
	ciEncryptor := rlwe.NewEncryptor(ciParams, ciSk)
	ciDecryptor := rlwe.NewDecryptor(ciParams, ciSk)

	ciEncrypt := func(vals []float64) (*rlwe.Ciphertext, int) {
		pt := ckks.NewPlaintext(ciParams, ciParams.MaxLevel())
		pt.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
		_ = ciEnc.Encode(vals, pt)
		ct, err := ciEncryptor.EncryptNew(pt)
		if err != nil {
			t.Fatalf("ci encrypt: %v", err)
		}
		return ct, ct.BinarySize()
	}
	ciPreOnline := func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
		ptW1 := ckks.NewPlaintext(ciParams, ct.Level())
		ptW1.LogDimensions = ct.LogDimensions
		_ = ciEnc.Encode(w1, ptW1)
		ct, _ = ciEval.MulRelinNew(ct, ptW1)
		_ = ciEval.Rescale(ct, ct)
		ptB1 := ckks.NewPlaintext(ciParams, ct.Level())
		ptB1.LogDimensions = ct.LogDimensions
		_ = ciEnc.Encode(b1, ptB1)
		_ = ciEval.Add(ct, ptB1, ct)
		ct, _ = ciEval.MulRelinNew(ct, ct)
		_ = ciEval.Rescale(ct, ct)
		return ct
	}
	ciPostOnline := func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
		ptW2 := ckks.NewPlaintext(ciParams, ct.Level())
		ptW2.LogDimensions = ct.LogDimensions
		_ = ciEnc.Encode(w2, ptW2)
		ct, _ = ciEval.MulRelinNew(ct, ptW2)
		_ = ciEval.Rescale(ct, ct)
		ptB2 := ckks.NewPlaintext(ciParams, ct.Level())
		ptB2.LogDimensions = ct.LogDimensions
		_ = ciEnc.Encode(b2, ptB2)
		_ = ciEval.Add(ct, ptB2, ct)
		return ct
	}
	ciDecode := func(ct *rlwe.Ciphertext) []float64 {
		dec := make([]float64, numSlots)
		_ = ciEnc.Decode(ciDecryptor.DecryptNew(ct), dec)
		return dec
	}

	// Arm 2: CI single (symmetric online timer: encrypt/decrypt excluded)
	ctSingleIn, ciCtBytes := ciEncrypt(inA)
	startSingle := time.Now()
	ctSingleMid := ciPreOnline(ctSingleIn)
	ctSingleRef, err := ciBtpEval.Bootstrap(ctSingleMid)
	if err != nil {
		t.Fatalf("ci single bootstrap: %v", err)
	}
	ctSingleOut := ciPostOnline(ctSingleRef)
	ciSingleDur := time.Since(startSingle)
	gotCISingleA := ciDecode(ctSingleOut)

	// Arm 3: CI paired via BootstrapMany (symmetric online timer: encrypt/decrypt excluded)
	ctPairInA, _ := ciEncrypt(inA)
	ctPairInB, _ := ciEncrypt(inB)
	startPair := time.Now()
	ctPairMidA := ciPreOnline(ctPairInA)
	ctPairMidB := ciPreOnline(ctPairInB)
	refreshedPair, err := ciBtpEval.BootstrapMany([]rlwe.Ciphertext{*ctPairMidA, *ctPairMidB})
	if err != nil {
		t.Fatalf("ci paired BootstrapMany: %v", err)
	}
	ctPairOutA := ciPostOnline(&refreshedPair[0])
	ctPairOutB := ciPostOnline(&refreshedPair[1])
	ciPairDur := time.Since(startPair)
	gotCIPairA := ciDecode(ctPairOutA)
	gotCIPairB := ciDecode(ctPairOutB)

	maxAbsErr := func(got, want []float64) float64 {
		m := 0.0
		for i := range got {
			if d := math.Abs(got[i] - want[i]); d > m {
				m = d
			}
		}
		return m
	}

	errStdA := maxAbsErr(gotStdA, wantA)
	errStdB := maxAbsErr(gotStdB, wantB)
	errStdPackedA := maxAbsErr(gotStdPackedA, wantA)
	errStdPackedB := maxAbsErr(gotStdPackedB, wantB)
	errCISingle := maxAbsErr(gotCISingleA, wantA)
	errCIPairA := maxAbsErr(gotCIPairA, wantA)
	errCIPairB := maxAbsErr(gotCIPairB, wantB)

	const tol = 5e-4
	for label, e := range map[string]float64{
		"stdA": errStdA, "stdB": errStdB,
		"stdPackedA": errStdPackedA, "stdPackedB": errStdPackedB,
		"ciSingle": errCISingle, "ciPairA": errCIPairA, "ciPairB": errCIPairB,
	} {
		if e > tol {
			t.Fatalf("%s error exceeded tolerance: %g", label, e)
		}
	}
	if ciCtBytes*2 > stdCtBytes+512 {
		t.Fatalf("expected CI ciphertext (~half degree + fixed header) to be ~2x smaller: ci=%d std=%d", ciCtBytes, stdCtBytes)
	}

	stdKeyBytes := stdBtpKeys.BinarySize() + stdRlk.BinarySize()
	stdPackedKeyBytes := stdPackedBtpKeys.BinarySize() + stdRlk.BinarySize()
	ciKeyBytes := ciBtpKeys.BinarySize() + ciRlk.BinarySize()

	t.Logf("Arm 1  Standard separate (2 cts, 2 btp): ctBytes=%d keyBytes=%d errA=%.3e errB=%.3e per-vec=%v",
		stdCtBytes, stdKeyBytes, errStdA, errStdB, (stdDurA+stdDurB)/2)
	t.Logf("Arm 1b Standard 128-slot packed (1 ct, 1 btp): ctBytes=%d keyBytes=%d errA=%.3e errB=%.3e per-vec=%v",
		stdCtBytes, stdPackedKeyBytes, errStdPackedA, errStdPackedB, stdPackedDur/2)
	t.Logf("Arm 2  CI single (1 ct, 1 btp): ctBytes=%d keyBytes=%d errA=%.3e per-vec=%v",
		ciCtBytes, ciKeyBytes, errCISingle, ciSingleDur)
	t.Logf("Arm 3  CI paired (2 cts, BootstrapMany): ctBytes=%d keyBytes=%d errA=%.3e errB=%.3e per-vec=%v",
		ciCtBytes, ciKeyBytes, errCIPairA, errCIPairB, ciPairDur/2)
}
