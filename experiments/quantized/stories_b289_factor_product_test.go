package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	commonpoly "github.com/tuneinsight/lattigo/v6/circuits/common/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	b289SpecSHA      = "9737fe894bac8b1f6713543ce917df362366d7b36abc3fff303a19c64b605a12"
	b289CandidateSHA = "b23bd0cd7d20cc3b9a6822dfaed97df6c0c9d4b1dc42aa907e3c0ec081392a62"
)

func b289Poly(t *testing.T) [2]bignum.Polynomial {
	t.Helper()
	var candidate struct {
		ScoutSHA   string     `json:"b284_sha256"`
		Bits       uint       `json:"denominator_bits"`
		LeftScale  int        `json:"left_log_scale"`
		Numerators [2][]int64 `json:"factor_chebyshev_numerators_on_T2"`
	}
	b277Read(t, "../../benchmarks/batch-289-factor-candidate.json", b289CandidateSHA, &candidate)
	if candidate.Bits != 60 || candidate.LeftScale != 19 || candidate.ScoutSHA != b285ScoutSHA {
		t.Fatal("B289 frozen factor parameters changed")
	}
	var factors [2]bignum.Polynomial
	for i, row := range candidate.Numerators {
		if len(row) != 8 {
			t.Fatal("each B289 row must have degree seven in T2")
		}
		coeff := make([]string, 15)
		for j := range coeff {
			coeff[j] = "0"
		}
		for j, n := range row {
			// T_j(T_2(x)) = T_{2j}(x).
			coeff[2*j] = big.NewRat(n, 1<<candidate.Bits).RatString()
		}
		factors[i] = b277Polynomial(t, coeff, true)
	}
	return factors
}

func b289Factored(t *testing.T, p ckks.Parameters, eval *ckks.Evaluator, poly *polynomial.Evaluator,
	factors [2]bignum.Polynomial) b285CosineEval {
	t.Helper()
	return func(powers commonpoly.PowerBasis, target rlwe.Scale, x, nominal []complex128,
		stage b285StageRead) (*rlwe.Ciphertext, []complex128) {
		leftScale := p.NewScale(1 << 19)
		rightScale := target.Mul(p.NewScale(p.Q()[9])).Div(leftScale)
		left, err := poly.EvaluateFromPowerBasis(powers, factors[0], leftScale)
		checkSignedCKKSError(t, err)
		right, err := poly.EvaluateFromPowerBasis(powers, factors[1], rightScale)
		checkSignedCKKSError(t, err)
		if !left.Scale.InDelta(leftScale, 100) || !right.Scale.InDelta(rightScale, 100) {
			t.Fatal("B289 factor output scale does not match the frozen target")
		}
		sample := func(name string, v *rlwe.Ciphertext, factor bignum.Polynomial) []complex128 {
			clear := func(z complex128) complex128 { return b285Cosine(factor, z) }
			return stage(name, v, 9, b285Map(x, clear), b285Map(nominal, clear))
		}
		l := sample("factor_left", left, factors[0])
		r := sample("factor_right", right, factors[1])
		local := make([]complex128, len(l))
		for i := range local {
			local[i] = l[i] * r[i]
		}
		result, err := eval.MulRelinNew(left, right)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Rescale(result, result))
		if !result.Scale.InDelta(target, 100) {
			t.Fatal("B289 combined cosine scale changed")
		}
		return result, local
	}
}

func TestBatch289FactorProduct(t *testing.T) {
	path := os.Getenv("MOLLU_B289_RECEIPT")
	if path == "" {
		t.Skip("requires the B289 factor comparison receipt path")
	}
	rev := os.Getenv("MOLLU_B289_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/289-factor-product-spec.md") != b289SpecSHA {
		t.Fatal("B289 frozen source or process configuration changed")
	}

	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b289-factor-product/v1", "source_revision": rev, "spec_sha256": b289SpecSHA,
		"candidate_sha256": b289CandidateSHA, "b284_sha256": b285ScoutSHA, "b282_cases_sha256": b285CasesSHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "binary_sha256": complexPanelFileHash(t, binary),
		"gate": b282Gate, "status": "incomplete"}
	t.Cleanup(func() {
		writer := json.NewEncoder(file)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})

	_, _, cosine, inverse, sqrt := b282Scaffold(t)
	factors := b289Poly(t)
	var scout struct {
		Q      []uint64 `json:"selected_q"`
		P      []uint64 `json:"p"`
		F      uint64   `json:"f"`
		Output uint64   `json:"output"`
	}
	var archived struct {
		Points []b282FixturePoint `json:"points"`
	}
	b277Read(t, "../../benchmarks/batch-284-prime-scout.json", b285ScoutSHA, &scout)
	b277Read(t, "../../benchmarks/batch-282-fresh-scalar-raw.json", b285CasesSHA, &archived)
	if len(archived.Points) != 20 || scout.F != 1<<24 || scout.Output != 1<<33 || sqrt != 1 {
		t.Fatal("B289 immutable input contract changed")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: scout.Q, P: scout.P, LogDefaultScale: 24})
	checkSignedCKKSError(t, err)
	report["q"], report["p"], report["input_scale"], report["output_scale"] = p.Q(), p.P(), scout.F, scout.Output
	report["points"] = archived.Points
	enc := ckks.NewEncoder(p)
	inputs, targets := make([]complex128, 32), make([]complex128, len(archived.Points))
	for i, point := range archived.Points {
		inputs[i], targets[i] = complex(point.Input, 0), complex(point.Target, 0)
	}
	pt := ckks.NewPlaintext(p, 13)
	pt.LogDimensions.Cols = 5
	checkSignedCKKSError(t, enc.Encode(inputs, pt))
	transparent := ckks.NewCiphertext(p, 1, pt.Level())
	*transparent.MetaData = *pt.MetaData
	transparent.Value[0].Copy(pt.Value)

	generator := rlwe.NewKeyGenerator(p)
	sk := generator.GenSecretKeyNew()
	cap, pLevel := pt.Level(), 0
	key := generator.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &cap, LevelP: &pLevel, Compressed: true})
	loaded := new(rlwe.RelinearizationKey)
	profile := b263Profile{Name: "b289_scalar", P: p.P()}
	report["rlk"] = b263KeyFrame(t, p, profile, "relinearize_q13", 0, cap, 0, key, loaded, &key.EvaluationKey, &loaded.EvaluationKey)
	dec := rlwe.NewDecryptor(p, sk)
	eval := ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(loaded))
	poly := polynomial.NewEvaluator(p, eval)
	stock := mod1.NewEvaluator(eval, poly, mod1.Parameters{
		LevelQ: cap, LogDefaultScale: 24, K: 18, LogMessageRatio: 3, DoubleAngle: 3,
		QDiff: float64(p.Q()[0]) / (1 << 34), Sqrt2Pi: 1, Mod1Type: mod1.CosDiscrete, Mod1Poly: cosine,
	})
	factored := b289Factored(t, p, eval, poly, factors)
	run := func(ct *rlwe.Ciphertext, noMask bool) map[string]any {
		wire, err := ct.MarshalBinary()
		checkSignedCKKSError(t, err)
		base := b285Trace(t, p, enc, dec, stock, ct, inverse, scout.Output, inputs[:len(targets)], targets, noMask)
		product := b285TraceCosine(t, p, enc, dec, stock, ct, inverse, scout.Output, inputs[:len(targets)], targets, noMask, 8, factored)
		after, err := ct.MarshalBinary()
		checkSignedCKKSError(t, err)
		if sha256.Sum256(wire) != sha256.Sum256(after) {
			t.Fatal("B289 paired execution changed the input ciphertext")
		}
		t.Logf("B289 transparent %t stock gate %v, factors gate %v, cosine discrepancy %v",
			noMask, base["max_error_to_inverse_rms"], product["max_error_to_inverse_rms"], product["cosine_error_against_stock_clear"])
		return map[string]any{"input_sha256": fmt.Sprintf("%x", sha256.Sum256(wire)), "stock": base, "factored": product}
	}
	control := run(transparent, true)
	report["transparent"] = control
	// Both arms receive the same fresh encryption only after the candidate qualifies.
	if control["factored"].(map[string]any)["status"] == "passes_sampled_gate" {
		ct, err := rlwe.NewEncryptor(p, sk).EncryptNew(pt)
		checkSignedCKKSError(t, err)
		report["fresh"] = run(ct, false)
	}
	report["status"] = "complete"
}
