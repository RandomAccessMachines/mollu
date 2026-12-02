//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"io"
	"math"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

// Store each contribution at any lane in its destination feature's residue
// class. The rotation and lane identify the source even across the wrap.
func storiesQuotientDiagonals(t *testing.T, rows [][]float64, stride, slots int) lintrans.Diagonals[complex128] {
	t.Helper()
	features := len(rows)
	if features < 2 || bits.OnesCount(uint(features)) != 1 || bits.OnesCount(uint(slots)) != 1 ||
		slots%features != 0 || stride < 1 || len(rows[0]) == 0 || len(rows[0])-1 > (slots-1)/stride {
		t.Fatal("quotient source layout does not fit a divisible orbit")
	}
	ds := lintrans.Diagonals[complex128]{}
	for feature, weights := range rows {
		if len(weights) != len(rows[0]) {
			t.Fatal("inconsistent quotient feature widths")
		}
		for j, weight := range weights {
			if weight == 0 {
				continue
			}
			source := j * stride
			shift := (source - feature) & (features - 1)
			dest := (source - shift) & (slots - 1)
			if ds[shift] == nil {
				ds[shift] = make([]complex128, slots)
			}
			if ds[shift][dest] != 0 {
				t.Fatal("two down-map edges alias one quotient lane")
			}
			ds[shift][dest] = complex(weight, 0)
		}
	}
	return ds
}

func TestBatch079QuotientIndexing(t *testing.T) {
	const slots, period = 16, 4
	weights := [][]float64{{2, 3, 5}, {7, 11, 13}, {17, 19, 23}, {29, 31, 37}}
	input := []float64{-2, 3, 11}
	for _, stride := range []int{1, 2, 3, 5} {
		words := make([]complex128, slots)
		for i := range words {
			words[i] = complex(float64(321-i), 0)
		}
		for i, x := range input {
			words[i*stride] = complex(x, 0)
		}
		var got [period]complex128
		for shift, mask := range storiesQuotientDiagonals(t, weights, stride, slots) {
			for dest, w := range mask {
				got[dest%period] += w * words[(dest+shift)%slots]
			}
		}
		for i, want := range storiesMatVec(weights, input) {
			if got[i] != complex(want, 0) {
				t.Fatalf("stride %d residue %d gives %v, want %v", stride, i, got[i], want)
			}
		}
	}
}

type storiesQuotientArm struct {
	Name        string         `json:"name"`
	Stride      int            `json:"stride"`
	Diagonals   int            `json:"diagonals"`
	Caps        map[uint64]int `json:"galois_caps"`
	KeyBytes    int64          `json:"evaluation_key_bytes"`
	Prepared    uint64         `json:"prepared_coefficient_bytes"`
	OutputSlots int            `json:"output_slots"`
	plan        *storiesFFNPlan
}

type storiesQuotientSample struct {
	Block int     `json:"block"`
	Row   int     `json:"row"`
	Arm   string  `json:"arm"`
	Error float64 `json:"max_complex_error"`
}

func TestBatch079QuotientDown(t *testing.T) {
	input, result := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_STORIES_QUOTIENT_DOWN_RECEIPT")
	if input == "" || result == "" {
		t.Skip("requires a fixed pretrained fixture and receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("use one Go worker for the target-ring qualification")
	}
	f, sha := storiesReadFixture(t, input)
	if sha != storiesCIFixture {
		t.Fatal("wrong pretrained fixture")
	}
	params := storiesCIParameters(t, 15, ring.Standard)
	enc := ckks.NewEncoder(params)
	shape := newStoriesShape(t, &f, 1, params)
	defaultScale := params.DefaultScale()
	coefficients := storiesBlockedEightPower(t, f.Chebyshev).antiderivativeOddFactor()
	hiddenScale := storiesBlockedEightGeometry(params, 5, defaultScale, coefficients)
	plainScale := defaultScale.Mul(rlwe.NewScale(params.Q()[1])).Div(hiddenScale)
	arms := []storiesQuotientArm{{Name: "ordinary_stock", Stride: 1}, {Name: "ordinary_quotient", Stride: 1},
		{Name: "stride32_quotient", Stride: 32}, {Name: "stride33_quotient", Stride: 33}}
	for i := range arms {
		a := &arms[i]
		s := shape
		if a.Stride != 1 {
			s.slots, s.dim = params.MaxSlots(), params.LogMaxDimensions()
		}
		plan := &storiesFFNPlan{arm: storiesStepRealBlockedEight, params: params, shape: s, keyLevels: map[uint64]int{}}
		var masks lintrans.Diagonals[complex128]
		if i == 0 {
			masks = s.down(&f, 1)
		} else {
			masks = storiesQuotientDiagonals(t, f.W2, a.Stride, s.slots)
			if len(masks) != s.model {
				t.Fatal("checkpoint quotient no longer uses the expected feature-class support")
			}
		}
		plan.down = plan.prepare(t, enc, masks, 1, plainScale)
		plan.requireKey(params.GaloisElementForComplexConjugation(), 1)
		for shift := s.model; shift < s.slots; shift *= 2 {
			plan.collapse = append(plan.collapse, shift)
			plan.requireKey(params.GaloisElementForRotation(shift), 0)
		}
		delete(plan.keyLevels, 1)
		a.Diagonals, a.OutputSlots, a.Prepared, a.Caps, a.plan = len(masks), s.slots, plan.preparedCoeffBytes, plan.keyLevels, plan
	}
	var samples []storiesQuotientSample
	for block := 0; block < 2; block++ {
		kgen := rlwe.NewKeyGenerator(params)
		sk := kgen.GenSecretKeyNew()
		encryptor, decryptor := rlwe.NewEncryptor(params, sk), rlwe.NewDecryptor(params, sk)
		for i := range arms {
			a := &arms[i]
			elements := make([]uint64, 0, len(a.Caps))
			for el := range a.Caps {
				elements = append(elements, el)
			}
			slices.Sort(elements)
			keys := make([]*rlwe.GaloisKey, 0, len(elements))
			for _, el := range elements {
				level := a.Caps[el]
				keys = append(keys, kgen.GenGaloisKeyNew(el, sk, rlwe.EvaluationKeyParameters{LevelQ: &level}))
			}
			bank := rlwe.NewMemEvaluationKeySet(nil, keys...)
			bytes, err := bank.WriteTo(io.Discard)
			checkSignedCKKSError(t, err)
			if a.KeyBytes != 0 && a.KeyBytes != bytes || bytes != int64(bank.BinarySize()) {
				t.Fatal("inconsistent evaluation-key serialization")
			}
			a.KeyBytes = bytes
			eval := ckks.NewEvaluator(params, bank)
			e := &storiesFFNEvaluator{plan: a.plan, eval: eval, linear: lintrans.NewEvaluator(eval), enc: enc, decryptor: decryptor}
			for _, row := range []int{0, 256, 340, 511} {
				values := make([]complex128, a.OutputSlots)
				for j := range values {
					values[j] = complex(float64((j*7)%17-8)/16, float64((j*11)%19-9)/16)
				}
				gate, up := storiesMatVec(f.W1, f.Inputs[row]), storiesMatVec(f.W3, f.Inputs[row])
				for j := range gate {
					values[j*a.Stride] = storiesChebyshev(f.Antiderivative, complex(gate[j]/f.GateScale, f.ComplexStep*up[j]))
				}
				pt := ckks.NewPlaintext(params, 1)
				pt.LogDimensions = a.plan.shape.dim
				pt.Scale = hiddenScale
				checkSignedCKKSError(t, enc.Encode(values, pt))
				ct, err := encryptor.EncryptNew(pt)
				checkSignedCKKSError(t, err)
				out, _ := e.finish(t, ct, f.ComplexStep)
				if out.Level() != 0 || out.Degree() != 1 || !out.IsNTT || !out.IsBatched || out.IsMontgomery ||
					math.Abs(math.Log2(out.Scale.Float64())-34) > 1e-6 {
					t.Fatal("projection output representation changed")
				}
				polynomial := f.plain(row, true)
				want := make([]float64, len(polynomial))
				for j, z := range polynomial {
					want[j] = imag(z) / f.ComplexStep
				}
				maxErr := storiesLayerMismatch(inheritedDecode(t, e, out, true), want)
				samples = append(samples, storiesQuotientSample{Block: block, Row: row, Arm: a.Name, Error: maxErr})
				if !storiesFinite(maxErr) || maxErr > 5e-4 {
					t.Errorf("%s row %d deviation %.9g", a.Name, row, maxErr)
				}
			}
		}
	}
	data := map[string]any{"schema": "mollu/batch-079/output-residue-quotient/v1", "fixture_sha256": sha, "ring_degree": params.N(),
		"q": params.Q(), "p": params.P(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "go_version": runtime.Version(),
		"arms": arms, "samples": samples, "completed": !t.Failed()}
	raw, err := json.MarshalIndent(data, "", "  ")
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, os.WriteFile(result, append(raw, '\n'), 0600))
}
