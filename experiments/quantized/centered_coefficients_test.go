package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func coefficientDigitsDecodeResidue(r *ring.Ring, ntt ring.Poly) []int64 {
	q := r.SubRings[0].Modulus
	coefficient := r.NewPoly()
	r.INTT(ntt, coefficient)
	words := make([]int64, r.N())
	for i, word := range coefficient.Coeffs[0] {
		words[i] = int64(word)
		if word > q/2 {
			words[i] -= int64(q)
		}
	}
	return words
}

func coefficientDigitsDecodedError(t *testing.T, a *coefficientDigitsArm, input *rlwe.Ciphertext, f centeredDigitsFixture, expected []int64) float64 {
	t.Helper()
	outputs := a.evaluate(input)
	worst := 0.0
	for group, output := range outputs {
		scores, err := a.decode(a.decryptor.DecryptNew(output), a.stride)
		checkSignedCKKSError(t, err)
		for local, score := range scores {
			i := group*a.stride + local
			worst = max(worst, math.Abs(score+float64(f.Midpoint[i])-float64(expected[i])))
		}
	}
	if math.IsNaN(worst) || math.IsInf(worst, 0) {
		t.Fatal("nonfinite decoded error")
	}
	return worst
}

func TestBatch044SignedLiftIsolation(t *testing.T) {
	path := os.Getenv("MOLLU_COEFFICIENT_044_ISOLATION")
	if path == "" {
		t.Skip("set MOLLU_COEFFICIENT_044_ISOLATION to an unused JSON path")
	}
	f, modelHash := loadCenteredDigits(t)
	points := append(append([]centeredDigitsCase{}, f.Cases[:24]...), f.ExtremalCases...)
	var results []map[string]any
	for _, qSize := range []int{52, 56, 60} {
		p := coefficientDigitsBase(t, 12, qSize)
		canonical := newCoefficientDigitsArm(t, p, f, "bgv", 5)
		centered := newCoefficientDigitsLift(t, p, f, "bgv", 5, digitsT, true)
		centered.decryptor = canonical.decryptor
		centered.encryptor = canonical.encryptor
		r := canonical.ringQ
		poly := r.NewPoly()
		r.MulScalar(canonical.operands[0].edge.Value, digitsT, poly)
		unsignedEdge := coefficientDigitsDecodeResidue(r, poly)
		r.MulScalar(centered.operands[0].edge.Value, digitsT, poly)
		signedEdge := coefficientDigitsDecodeResidue(r, poly)
		negativeCount := 0
		var example map[string]any
		for i, signed := range signedEdge {
			want := signed
			if signed < 0 {
				want += digitsT
				negativeCount++
				if example == nil {
					example = map[string]any{"index": i, "signed": signed, "unsigned": unsignedEdge[i]}
				}
			}
			if unsignedEdge[i] != want {
				t.Fatalf("mask embeddings at residue %d differ by something other than the lift of a signed word", i)
			}
		}
		if negativeCount == 0 {
			t.Fatal("no negative edge representatives were exercised")
		}
		var nativeFailures, centeredFailures, signedFailures int
		var nativeWorst, centeredWorst, signedWorst float64
		var freshPeak int64
		for _, point := range points {
			words := coefficientDigitsInput(point.Pixels, p.N(), 5)
			plaintext, err := canonical.encode(words, 0)
			checkSignedCKKSError(t, err)
			input, err := canonical.encryptor.EncryptNew(plaintext)
			checkSignedCKKSError(t, err)
			native := coefficientDigitsDecodedError(t, canonical, input, f, point.Scores)
			counterfactual := coefficientDigitsDecodedError(t, centered, input, f, point.Scores)
			if native != 0 {
				nativeFailures++
			}
			if counterfactual != 0 {
				centeredFailures++
			}
			nativeWorst, centeredWorst = max(nativeWorst, native), max(centeredWorst, counterfactual)
			plaintext, err = centered.encode(words, 0)
			checkSignedCKKSError(t, err)
			input, err = centered.encryptor.EncryptNew(plaintext)
			checkSignedCKKSError(t, err)
			freshPeak = max(freshPeak, coefficientDigitsFreshError(t, centered, input, plaintext))
			fullyCentered := coefficientDigitsDecodedError(t, centered, input, f, point.Scores)
			if fullyCentered != 0 {
				signedFailures++
			}
			signedWorst = max(signedWorst, fullyCentered)
		}
		results = append(results, map[string]any{
			"q": p.Q(), "q_log_request": qSize, "mask_negative_coefficients_checked": negativeCount, "representative_example": example,
			"records_per_arm": len(points), "canonical_masks_failed": nativeFailures, "canonical_masks_max_error": nativeWorst,
			"centered_masks_same_ct_failed": centeredFailures, "centered_masks_same_ct_max_error": centeredWorst,
			"centered_masks_and_input_failed": signedFailures, "centered_masks_and_input_max_error": signedWorst,
			"maximum_fresh_centered_error": freshPeak,
		})
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-044-signed-lift-isolation/v1", "model_sha256": fmt.Sprintf("%x", modelHash), "results": results,
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
		"ring_degree": 4096, "stride": 5, "bgv_plaintext_modulus": digitsT,
	})
}

type coefficientPrecisionReceipt struct {
	Schema    string `json:"schema"`
	ModelHash string `json:"model_sha256"`
	Degree    int    `json:"ring_degree"`
	Stride    int    `json:"class_stride"`
	BGV       struct {
		T       uint64  `json:"plaintext_modulus"`
		Q       uint64  `json:"selected_q"`
		Bound   uint64  `json:"strict_q_lower_bound"`
		Centers []int64 `json:"centers"`
	}
	CKKS struct {
		Q             []uint64 `json:"q"`
		Bound         big.Int  `json:"strict_q_lower_bound"`
		InputLogScale int      `json:"selected_input_log2_scale"`
	}
	Witness struct {
		Input      int    `json:"fixture_index"`
		Class      int    `json:"target_class"`
		NoiseBits  string `json:"positive_coefficient_mask_little_endian_hex"`
		Q          uint64 `json:"named_q"`
		Scale      uint64 `json:"named_profile_scale"`
		Phase      int64  `json:"named_profile_phase_before_centering"`
		ErrorNum   uint64 `json:"named_profile_absolute_error_numerator"`
		ErrorDenom uint64 `json:"named_profile_absolute_error_denominator"`
	} `json:"ckks_one_limb_witness"`
}

func loadCoefficientPrecision(t *testing.T) (original, joint centeredDigitsFixture, cert coefficientPrecisionReceipt, hash [32]byte) {
	t.Helper()
	var modulus uint64
	original, joint, modulus = loadJointDigits(t)
	_, model := loadCenteredDigits(t)
	data, err := os.ReadFile("../../benchmarks/batch-044-uniform-coefficient-precision.json")
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, json.Unmarshal(data, &cert))
	if cert.Schema != "mollu/batch-044-coefficient-precision/v1" || cert.ModelHash != fmt.Sprintf("%x", model) ||
		cert.Degree != 4096 || cert.Stride != 5 || cert.BGV.T != modulus || !slices.Equal(cert.BGV.Centers, joint.Midpoint) {
		t.Fatal("coefficient precision receipt does not describe this model and geometry")
	}
	bgv := coefficientDigitsBase(t, 12, 59)
	control, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 12, LogQ: []int{34, 34}, LogDefaultScale: 20})
	checkSignedCKKSError(t, err)
	if bgv.Q()[0] != cert.BGV.Q || cert.BGV.Q <= cert.BGV.Bound || !slices.Equal(control.Q(), cert.CKKS.Q) ||
		control.RingQ().ModulusAtLevel[control.MaxLevel()].Cmp(&cert.CKKS.Bound) <= 0 ||
		coefficientDigitsLogScale(control, original) != cert.CKKS.InputLogScale {
		t.Fatal("the realized BGV and CKKS shapes do not match the checked strict bounds")
	}
	return original, joint, cert, sha256.Sum256(data)
}

func coefficientDigitsPrescribedPhase(t *testing.T, a *coefficientDigitsArm, f centeredDigitsCase, noise []int64) *rlwe.Ciphertext {
	t.Helper()
	pt, err := a.encode(coefficientDigitsInput(f.Pixels, a.params.N(), a.stride), a.logScale)
	checkSignedCKKSError(t, err)
	input := rlwe.NewCiphertext(a.params, 1, pt.Level())
	input.MetaData = pt.MetaData.CopyNew()
	perturb := a.ringQ.NewPoly()
	checkSignedCKKSError(t, coefficientDigitsEmbed(a.ringQ, noise, perturb))
	a.ringQ.NTT(perturb, perturb)
	a.ringQ.Add(pt.Value, perturb, input.Value[0])
	// The second polynomial is zero, so this fixture isolates the
	// prescribed phase without claiming a random encryption event.
	return input
}

func TestBatch044CoefficientPrecisionWitness(t *testing.T) {
	original, joint, cert, hash := loadCoefficientPrecision(t)
	caseIndex, target := cert.Witness.Input, cert.Witness.Class
	if caseIndex != 0 || target != 0 || cert.Witness.ErrorDenom == 0 {
		t.Fatal("unexpected worst-case witness coordinates")
	}
	bits, err := hex.DecodeString(cert.Witness.NoiseBits)
	checkSignedCKKSError(t, err)
	if len(bits)*8 != cert.Degree {
		t.Fatal("wrong error vector length")
	}
	noise := make([]int64, cert.Degree)
	for i := range noise {
		noise[i] = -19 + 38*int64((bits[i/8]>>uint(i%8))&1)
	}
	oneLimb := coefficientDigitsBase(t, 12, 60)
	narrow := newCoefficientDigitsArm(t, oneLimb, original, "ckks", cert.Stride)
	if narrow.params.Q()[0] != cert.Witness.Q || uint64(1)<<narrow.logScale != cert.Witness.Scale {
		t.Fatal("the realized one-limb control does not describe the witness")
	}
	input := coefficientDigitsPrescribedPhase(t, narrow, original.Cases[caseIndex], noise)
	outputs := narrow.evaluate(input)
	narrow.checkStock(t, input, outputs)
	pt := narrow.decryptor.DecryptNew(outputs[0])
	if coefficient := coefficientDigitsDecodeResidue(narrow.ringQ, pt.Value)[target]; coefficient != cert.Witness.Phase {
		t.Fatalf("one-limb CKKS phase=%d instead of %d", coefficient, cert.Witness.Phase)
	}
	decoded, err := narrow.decode(pt, cert.Stride)
	checkSignedCKKSError(t, err)
	gap := math.Abs(decoded[target] + float64(original.Midpoint[target]-original.Cases[caseIndex].Scores[target]))
	if !(gap > 0.25 && math.Abs(gap-float64(cert.Witness.ErrorNum)/float64(cert.Witness.ErrorDenom)) < 1e-10) {
		t.Fatalf("unexpected one-limb CKKS witness residual %.12g", gap)
	}
	ckksBase, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 12, Q: cert.CKKS.Q, LogDefaultScale: 20})
	checkSignedCKKSError(t, err)
	wide := newCoefficientDigitsArm(t, ckksBase, original, "ckks", cert.Stride)
	wideInput := coefficientDigitsPrescribedPhase(t, wide, original.Cases[caseIndex], noise)
	wideError := coefficientDigitsDecodedError(t, wide, wideInput, original, original.Cases[caseIndex].Scores)
	if wideError > 0.25 {
		t.Fatalf("two-limb control misses the constructed witness: %.12g", wideError)
	}
	base := coefficientDigitsBase(t, 12, 59)
	exact := newCoefficientDigitsLift(t, base, joint, "bgv", cert.Stride, cert.BGV.T, true)
	exactInput := coefficientDigitsPrescribedPhase(t, exact, joint.Cases[caseIndex], noise)
	exact.checkStock(t, exactInput, exact.evaluate(exactInput))
	if residual := coefficientDigitsDecodedError(t, exact, exactInput, joint, joint.Cases[caseIndex].Scores); residual != 0 {
		t.Fatalf("exact centered mode fails after the same constructed noise vector: %.12g", residual)
	}
	t.Logf("precision receipt=%x one-limb-CKKS error=%.12g two-limb-CKKS max=%.12g centered-BGV exact", hash, gap, wideError)
	for _, item := range []struct {
		arm     *coefficientDigitsArm
		phase   *rlwe.Ciphertext
		fixture centeredDigitsFixture
		want    float64
	}{{narrow, input, original, gap}, {wide, wideInput, original, wideError}, {exact, exactInput, joint, 0}} {
		stock := coefficientDigitsDecodedError(t, item.arm, item.phase, item.fixture, item.fixture.Cases[caseIndex].Scores)
		if stock+1e-10 < item.want {
			t.Fatal("selected witness residual cannot exceed its group's maximum")
		}
		coefficientDigitsUseSelectedDecoder(t, item.arm)
		narrowed := coefficientDigitsDecodedError(t, item.arm, item.phase, item.fixture, item.fixture.Cases[caseIndex].Scores)
		if !(math.Abs(stock-narrowed) <= 1e-10) {
			t.Fatalf("stock and selected residue disagree on a crafted witness: %g vs %g", stock, narrowed)
		}
	}
}

func coefficientDigitsUseSelectedDecoder(t *testing.T, a *coefficientDigitsArm) {
	t.Helper()
	r := a.ringQ
	if a.stockDecode != nil || (a.name == "bgv" && r.Level() != 0) {
		t.Fatal("selected decoder requires one installation and one limb for BGV")
	}
	a.stockDecode = a.decode
	scratch := r.NewPoly()
	modulus := r.ModulusAtLevel[r.Level()]
	half := new(big.Int).Rsh(modulus, 1)
	basis := make([]big.Int, len(r.SubRings))
	for i, subring := range r.SubRings {
		prime := new(big.Int).SetUint64(subring.Modulus)
		basis[i].Quo(modulus, prime)
		inverse := new(big.Int).ModInverse(&basis[i], prime)
		if inverse == nil {
			t.Fatal("noninvertible CRT basis")
		}
		basis[i].Mul(&basis[i], inverse)
	}
	a.decode = func(pt *rlwe.Plaintext, count int) ([]float64, error) {
		if pt.Level() != r.Level() || !pt.IsNTT || pt.IsBatched || pt.IsMontgomery || count < 1 || count > r.N() {
			return nil, fmt.Errorf("selected decoder received incompatible plaintext metadata")
		}
		r.INTT(pt.Value, scratch)
		values := make([]float64, count)
		scale := pt.Scale.Float64()
		if !(scale > 0) || math.IsInf(scale, 0) {
			return nil, fmt.Errorf("invalid output scale %g", scale)
		}
		if r.Level() == 0 {
			q := r.SubRings[0]
			for i, residue := range scratch.Coeffs[0][:count] {
				if a.name == "bgv" {
					residue = ring.BRed(residue, a.plaintextModulus, q.Modulus, q.BRedConstant)
				}
				word := int64(residue)
				if residue > q.Modulus/2 {
					word -= int64(q.Modulus)
				}
				if a.name == "bgv" {
					if scale != 1 {
						return nil, fmt.Errorf("selected BGV decoder requires unit plaintext scale")
					}
					modT := int64(a.plaintextModulus)
					word %= modT
					if word < -modT/2 {
						word += modT
					} else if word > modT/2 {
						word -= modT
					}
				}
				values[i] = float64(word) / scale
			}
			return values, nil
		}
		var word, term big.Int
		for i := range values {
			word.SetInt64(0)
			for limb := range basis {
				term.SetUint64(scratch.Coeffs[limb][i])
				word.Add(&word, term.Mul(&term, &basis[limb]))
			}
			word.Mod(&word, modulus)
			if word.Cmp(half) > 0 {
				word.Sub(&word, modulus)
			}
			value, _ := word.Float64()
			values[i] = value / scale
		}
		return values, nil
	}
}

func TestBatch044UniformCoefficientTiming(t *testing.T) {
	path := os.Getenv("MOLLU_COEFFICIENT_044_TIMING")
	if path == "" {
		t.Skip("set MOLLU_COEFFICIENT_044_TIMING to an unused JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("timing requires GOMAXPROCS=1")
	}
	original, joint, cert, certHash := loadCoefficientPrecision(t)
	bgvBase := coefficientDigitsBase(t, 12, 59)
	ckksBase, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 12, Q: cert.CKKS.Q, LogDefaultScale: 20})
	checkSignedCKKSError(t, err)
	decoder := os.Getenv("MOLLU_COEFFICIENT_044_DECODER")
	policy := "uniform_bounded_fresh_error"
	switch decoder {
	case "", "stock":
		decoder = "stock"
	case "selected":
	case "sampled-56":
		decoder, policy = "selected", "sampled_q56"
		bgvBase = coefficientDigitsBase(t, 12, 56)
		ckksBase = bgvBase
	default:
		t.Fatalf("unsupported coefficient decoder comparison %q", decoder)
	}
	var blocks []map[string]any
	started := time.Now()
	gate := true
	for block := range 4 {
		order := [2]string{"bgv", "ckks"}
		if block == 1 || block == 2 {
			order = [2]string{"ckks", "bgv"}
		}
		for _, name := range order {
			start := time.Now()
			useJoint := name == "bgv" && policy == "uniform_bounded_fresh_error"
			basis, params, modulus := original, ckksBase, uint64(0)
			if name == "bgv" {
				params, modulus = bgvBase, digitsT
				if useJoint {
					basis, modulus = joint, cert.BGV.T
				}
			}
			arm := newCoefficientDigitsLift(t, params, basis, name, cert.Stride, modulus, name == "bgv")
			if decoder == "selected" {
				coefficientDigitsUseSelectedDecoder(t, arm)
			}
			prepare := time.Since(start).Nanoseconds()
			warm := arm.sampleRelease(t, basis, basis.ExtremalCases[block], original.ExtremalCases[block].Scores, useJoint, true)
			gate = gate && warm.AllScoresMatch
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := coefficientDigitsProcessNS(t)
			samples := make([]coefficientDigitsSample, 0, 8)
			for q := 24; q < len(basis.Cases); q++ {
				sample := arm.sampleRelease(t, basis, basis.Cases[q], original.Cases[q].Scores, useJoint, false)
				gate = gate && sample.AllScoresMatch
				samples = append(samples, sample)
			}
			cpu = coefficientDigitsProcessNS(t) - cpu
			runtime.ReadMemStats(&after)
			blocks = append(blocks, map[string]any{
				"scheme": name, "key_block": block, "q": arm.params.Q(), "p": arm.params.P(),
				"plaintext_modulus": modulus,
				"input_log2_scale":  arm.logScale, "model_uses_score_sum": useJoint, "samples": samples, "warmup": warm,
				"setup_ns": prepare, "allocated_bytes_sample_loop": after.TotalAlloc - before.TotalAlloc,
				"sample_loop_gc": after.NumGC - before.NumGC, "sample_loop_process_cpu_ns": cpu,
			})
		}
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-044-uniform-coefficient-timing/v1", "blocks": blocks, "accuracy_gate": gate,
		"model_sha256": cert.ModelHash, "precision_receipt_sha256": fmt.Sprintf("%x", certHash),
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
		"degree": cert.Degree, "class_stride": cert.Stride, "precision_policy": policy, "decoder": decoder,
		"input_distribution": bgvBase.Xs(), "fresh_error_distribution": bgvBase.Xe(),
		"evaluation_key_bytes": 0, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"),
		"scope_complete_phase":              "coefficient layout through decoded restored scores; excludes setup, accuracy gate, and serialization",
		"scope_online":                      "common factored NTT evaluation with allocated degree-two outputs",
		"scope_process_cpu_and_allocations": "whole sample loop, including gates and untimed serialization",
		"started_at":                        started.UTC(), "finished_at": time.Now().UTC(), "timing_eligibility": "diagnostic, no host reservation",
	})
	if !gate {
		t.Fatal("the uniform comparison missed an output gate; disqualify timing ranking")
	}
}
