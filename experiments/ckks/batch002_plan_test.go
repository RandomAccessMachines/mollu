package refresh

import (
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const plannerTolerance = 1e-7

type plannerVariant struct {
	name  string
	kind  string
	pairs [][]plannerPair
}

type plannerCase struct {
	name     string
	logSlots int
	support  [][]int
	variants []plannerVariant
}

func plannerFixtures() []plannerCase {
	shared := []plannerPair{{0, 0, 0}, {1, 0, 1}, {2, 1, 1}}
	secondFast := []plannerPair{{0, 0, 0}, {2, 2, 0}}
	secondSmall := []plannerPair{{0, 0, 0}, {2, 1, 1}}
	nativeBSGS := plannerVariant{name: "native_bsgs", kind: "native_bsgs"}
	nativeDirect := plannerVariant{name: "native_direct", kind: "native_direct"}
	composite := plannerVariant{name: "composite_key_1", kind: "composite"}
	return []plannerCase{
		{"zero_active_8", 3, [][]int{{0, 1, 2}}, []plannerVariant{
			nativeBSGS, nativeDirect,
			{name: "supplied", kind: "arbitrary", pairs: [][]plannerPair{{{0, 1, 7}, {1, 1, 0}, {2, 1, 1}}}},
			{name: "one_key", kind: "arbitrary", pairs: [][]plannerPair{shared}},
			composite,
		}},
		{"zero_free_16", 4, [][]int{{5, 6, 9, 10}}, []plannerVariant{
			nativeBSGS, nativeDirect,
			{name: "rebased", kind: "arbitrary", pairs: [][]plannerPair{{{5, 0, 5}, {6, 1, 5}, {9, 0, 9}, {10, 1, 9}}}},
		}},
		{"two_levels_8", 3, [][]int{{0, 1, 2}, {0, 2}}, []plannerVariant{
			nativeBSGS, nativeDirect,
			{name: "three_switches", kind: "arbitrary", pairs: [][]plannerPair{shared, secondFast}},
			{name: "one_key", kind: "arbitrary", pairs: [][]plannerPair{shared, secondSmall}},
			composite,
		}},
	}
}

type plannerCPUTrial struct {
	params       ckks.Parameters
	sk           *rlwe.SecretKey
	logSlots     int
	d            []diagonals
	bankBytes    int
	priceByLevel []int
	variants     [][]plannerLayer
}

func makePlannerTrial(tb testing.TB, fixture plannerCase) plannerCPUTrial {
	tb.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 11, LogDefaultScale: 39,
		LogQ: []int{52, 39, 39, 39},
		LogP: []int{52, 52},
	})
	if err != nil {
		tb.Fatal(err)
	}
	slots := 1 << fixture.logSlots
	keygen := rlwe.NewKeyGenerator(params)
	sk := keygen.GenSecretKeyNew()
	rotKeys := make([]*rlwe.GaloisKey, slots-1)
	for k := 1; k < slots; k++ {
		rotKeys[k-1] = keygen.GenGaloisKeyNew(params.GaloisElement(k), sk)
	}
	keys := rlwe.NewMemEvaluationKeySet(nil, rotKeys...)
	eval := ckks.NewEvaluator(params, keys)
	d := make([]diagonals, len(fixture.support))
	for i, support := range fixture.support {
		d[i] = projection(slots, support, params.EncodingPrecision())
	}
	prices := make([]int, params.MaxLevel()+1)
	for level := range prices {
		template := rlwe.NewGaloisKey(params, rlwe.EvaluationKeyParameters{LevelQ: &level})
		prices[level] = template.BinarySize()
		if level > 0 && prices[level] < prices[level-1] {
			tb.Fatal("nonmonotone key sizes at matched profile")
		}
	}
	tr := plannerCPUTrial{
		params: params, sk: sk, logSlots: fixture.logSlots, d: d,
		bankBytes: keys.BinarySize(), priceByLevel: prices,
	}
	for _, variant := range fixture.variants {
		tr.variants = append(tr.variants, tr.prepare(tb, eval, variant))
	}
	return tr
}

func (tr plannerCPUTrial) prepare(tb testing.TB, eval *ckks.Evaluator, variant plannerVariant) []plannerLayer {
	tb.Helper()
	layers := make([]plannerLayer, 0, len(tr.d))
	for i, mask := range tr.d {
		level := tr.params.MaxLevel() - i
		var layer plannerLayer
		var err error
		switch variant.kind {
		case "native_bsgs", "native_direct":
			layer, err = prepareNativeLayer(tr.params, eval, mask, level, tr.logSlots, variant.kind == "native_direct")
		case "arbitrary":
			layer, err = prepareArbitraryLayer(tr.params, eval, mask, variant.pairs[i], level, tr.logSlots)
		case "composite":
			layer, err = prepareCompositeLayer(tr.params, eval, mask, level, tr.logSlots)
		default:
			tb.Fatalf("unknown planner variant %q", variant.kind)
		}
		layers = append(layers, must(tb, layer, err))
	}
	return layers
}

func (tr plannerCPUTrial) input(tb testing.TB, shape int) (*rlwe.Ciphertext, []complex128) {
	tb.Helper()
	values := make([]complex128, 1<<tr.logSlots)
	for i := range values {
		switch shape {
		case 0:
			values[i] = complex(float64((2*i)%7-3)/4, float64((5*i)%11-5)/8)
		case 1:
			values[i] = complex(math.Pow(-1, float64(i)), math.Pow(-1, float64(i/2)))
		case 2:
			values[i] = complex(float64((3*i)%5-2)*1e-8, float64((2*i)%3-1)*1e-8)
		case 3:
			if i == (1<<tr.logSlots)-1 {
				values[i] = .5 - .75i
			}
		}
	}
	p := ckks.NewPlaintext(tr.params, tr.params.MaxLevel())
	p.LogDimensions = ring.Dimensions{Cols: tr.logSlots}
	if err := ckks.NewEncoder(tr.params).Encode(values, p); err != nil {
		tb.Fatal(err)
	}
	ciphertext, err := rlwe.NewEncryptor(tr.params, tr.sk).EncryptNew(p)
	want := values
	for _, diagonal := range tr.d {
		want = clearApply(diagonal, want)
	}
	return must(tb, ciphertext, err), want
}

func runPlanner(layers []plannerLayer, ciphertext *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	for _, layer := range layers {
		output, err := layer.run(ciphertext)
		if err != nil {
			return nil, err
		}
		ciphertext = output
	}
	return ciphertext, nil
}

func (tr plannerCPUTrial) check(tb testing.TB, ct *rlwe.Ciphertext, want []complex128) float64 {
	tb.Helper()
	expectedLevel := tr.params.MaxLevel() - len(tr.d)
	if ct.Level() != expectedLevel || ct.Degree() != 1 || ct.LogSlots() != tr.logSlots ||
		!(math.Abs(ct.Scale.Float64()/tr.params.DefaultScale().Float64()-1) <= 1e-10) {
		tb.Fatalf("wrong ciphertext metadata (level=%d degree=%d log slots=%d scale=%.12g)",
			ct.Level(), ct.Degree(), ct.LogSlots(), ct.Scale.Float64())
	}
	got := make([]complex128, len(want))
	pt := rlwe.NewDecryptor(tr.params, tr.sk).DecryptNew(ct)
	if err := ckks.NewEncoder(tr.params).Decode(pt, got); err != nil {
		tb.Fatal(err)
	}
	slotError := maxError(got, want)
	if !(slotError <= plannerTolerance) {
		tb.Fatalf("max complex slot error %g exceeds %g", slotError, plannerTolerance)
	}
	return slotError
}

func (tr plannerCPUTrial) costs(layers []plannerLayer) (counts plannerWork, maxLevel map[int]int, keyBytes int) {
	maxLevel = map[int]int{}
	for _, layer := range layers {
		counts.rotations += layer.work.rotations
		counts.decompositions += layer.work.decompositions
		counts.modDownPolys += layer.work.modDownPolys
		counts.masks += layer.work.masks
		for _, key := range layer.keys {
			maxLevel[key] = max(maxLevel[key], layer.level)
		}
	}
	for _, level := range maxLevel {
		keyBytes += tr.priceByLevel[level]
	}
	return
}

func TestBatch002Planner(t *testing.T) {
	for _, fixture := range plannerFixtures() {
		t.Run(fixture.name, func(t *testing.T) {
			tr := makePlannerTrial(t, fixture)
			t.Logf("N=%d Q=%v P=%v input_level=%d output_level=%d scale=%g full_key_bank_B=%d by_level_galois_B=%v",
				tr.params.N(), tr.params.Q(), tr.params.P(), tr.params.MaxLevel(),
				tr.params.MaxLevel()-len(tr.d), tr.params.DefaultScale().Float64(), tr.bankBytes, tr.priceByLevel)
			errors := make([]float64, len(tr.variants))
			for profile := range 4 {
				ct, want := tr.input(t, profile)
				for i, layers := range tr.variants {
					got, err := runPlanner(layers, ct)
					errors[i] = max(errors[i], tr.check(t, must(t, got, err), want))
				}
			}
			ct, want := tr.input(t, 0)
			keygen := rlwe.NewKeyGenerator(tr.params)
			for i, layers := range tr.variants {
				counts, keys, keyBytes := tr.costs(layers)
				// Independently provision precisely the reported level demands.
				minimalGalois := make([]*rlwe.GaloisKey, 0, len(keys))
				for offset, level := range keys {
					gk := keygen.GenGaloisKeyNew(tr.params.GaloisElement(offset), tr.sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
					if gk.BinarySize() != tr.priceByLevel[level] {
						t.Fatal("key template size differs from actual key")
					}
					minimalGalois = append(minimalGalois, gk)
				}
				bank := rlwe.NewMemEvaluationKeySet(nil, minimalGalois...)
				prepared := tr.prepare(t, ckks.NewEvaluator(tr.params, bank), fixture.variants[i])
				output, err := runPlanner(prepared, ct)
				slimError := tr.check(t, must(t, output, err), want)
				t.Logf("variant=%s rotations=%d decompositions=%d mod_down_polys=%d masks=%d key_demands=%v key_bytes=%d minimal_bank_bytes=%d worst_error=%.10g minimal_bank_error=%.10g",
					fixture.variants[i].name, counts.rotations, counts.decompositions, counts.modDownPolys,
					counts.masks, keys, keyBytes, bank.BinarySize(), errors[i], slimError)
			}
		})
	}
}

func BenchmarkBatch002Planner(b *testing.B) {
	for _, fixture := range plannerFixtures() {
		b.Run(fixture.name, func(b *testing.B) {
			tr := makePlannerTrial(b, fixture)
			ct, want := tr.input(b, 0)
			for i, layers := range tr.variants {
				b.Run(fixture.variants[i].name, func(b *testing.B) {
					got, err := runPlanner(layers, ct)
					slotError := tr.check(b, must(b, got, err), want)
					counts, keys, keyBytes := tr.costs(layers)
					b.ReportAllocs()
					for b.Loop() {
						if _, err := runPlanner(layers, ct); err != nil {
							b.Fatal(err)
						}
					}
					b.ReportMetric(float64(counts.rotations), "rotations/op")
					b.ReportMetric(float64(counts.decompositions), "decomps/op")
					b.ReportMetric(float64(counts.modDownPolys), "moddown_polys/op")
					b.ReportMetric(float64(counts.masks), "masks/op")
					b.ReportMetric(float64(len(keys)), "key_offsets")
					b.ReportMetric(float64(keyBytes), "modeled_key_B")
					b.ReportMetric(float64(tr.bankBytes), "allocated_key_bank_B")
					b.ReportMetric(slotError*1e9, "max_error_x1e9")
				})
			}
		})
	}
}
