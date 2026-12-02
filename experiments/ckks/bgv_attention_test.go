package refresh

import (
	"fmt"
	"io"
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	bgvAttentionModulus          = 114689
	bgvAttentionInputDenominator = 16
	bgvAttentionScoreDenominator = 256
	bgvAttentionValueDenominator = 4096
)

type bgvMatrixAttentionTrial struct {
	profile           matrixProfile
	params            bgv.Parameters
	eval              *bgv.Evaluator
	enc               *bgv.Encoder
	decryptor         *rlwe.Decryptor
	query             *rlwe.Ciphertext
	cache             matrixCache
	positionedAppends [matrixCapacity - matrixActive]matrixCache
	unpositioned      [matrixCapacity - matrixActive]matrixCache
	outputMask        *rlwe.Plaintext
	scoreLevel        int
	valueLevel        int
	scoreScale        rlwe.Scale
	valueScale        rlwe.Scale
	keyLevels         map[int]int
	keyBytes          int
}

func packBGVMatrixRow(tb testing.TB, logical []float64, denominator, slots int) []int64 {
	tb.Helper()
	rowSlots := slots / 2
	if len(logical) == 0 || rowSlots%len(logical) != 0 {
		tb.Fatalf("BGV row of %d slots cannot repeat the %d logical slots", rowSlots, len(logical))
	}
	packed := make([]int64, slots)
	for i, value := range logical {
		word := value * float64(denominator)
		if math.Trunc(word) != word || math.Abs(word) > bgvAttentionModulus/2 {
			tb.Fatalf("BGV logical slot %d has out-of-range or nonintegral numerator %.17g", i, word)
		}
		packed[i] = int64(word)
	}
	// Column rotations act independently on the two rows. Repetition gives
	// the first row the CKKS fixture's logical period. Keep the second row zero.
	for i := len(logical); i < rowSlots; i += len(logical) {
		copy(packed[i:], packed[:len(logical)])
	}
	return packed
}

func newBGVMatrixAttentionTrial(tb testing.TB, profile matrixProfile, fixture matrixFixture, matched ckks.Parameters,
	scaleInvariant bool) *bgvMatrixAttentionTrial {
	tb.Helper()
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: matched.LogN(), LogNthRoot: matched.LogNthRoot(), Q: matched.Q(), P: matched.P(),
		Xs: matched.Xs(), Xe: matched.Xe(), PlaintextModulus: bgvAttentionModulus,
	})
	p := must(tb, params, err)
	if p.MaxSlots() != p.N() {
		tb.Fatal("BGV profile does not give two full CRT batching rows")
	}
	maxLevel := p.MaxLevel()
	scoreLevel, valueLevel := maxLevel, maxLevel
	inputScale := p.DefaultScale()
	var scoreScale, valueScale rlwe.Scale
	if scaleInvariant {
		scoreScale = bgv.MulScaleInvariant(p, inputScale, inputScale, scoreLevel)
		valueScale = bgv.MulScaleInvariant(p, scoreScale, inputScale, valueLevel)
	} else {
		scoreLevel, valueLevel = maxLevel-1, maxLevel-2
		scoreScale = inputScale.Mul(inputScale).Div(p.NewScale(p.Q()[maxLevel]))
		valueScale = scoreScale.Mul(inputScale).Div(p.NewScale(p.Q()[scoreLevel]))
	}
	levels := make(map[int]int)
	for step := 1; step < matrixWidth; step <<= 1 {
		levels[step*profile.queryStride*matrixCapacity] = scoreLevel
	}
	for step := 1; step < matrixCapacity; step <<= 1 {
		levels[step] = valueLevel
	}
	for pos := matrixActive; pos < matrixCapacity; pos++ {
		levels[-pos] = maxLevel
	}
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	keys := make([]*rlwe.GaloisKey, 0, len(levels))
	for shift, level := range levels {
		gk := gen.GenGaloisKeyNew(p.GaloisElement(shift), sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
		if gk.LevelQ() != level || gk.LevelP() != p.MaxLevelP() {
			tb.Fatalf("BGV Galois key for shift %d has levels (%d,%d)", shift, gk.LevelQ(), gk.LevelP())
		}
		keys = append(keys, gk)
	}
	keySet := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), keys...)
	written, err := keySet.WriteTo(io.Discard)
	keyBytes := keySet.BinarySize()
	if must(tb, written, err) != int64(keyBytes) {
		tb.Fatal("BGV serialized key length disagrees with key-set size")
	}

	enc := bgv.NewEncoder(p)
	encryptor := rlwe.NewEncryptor(p, sk)
	encode := func(values []float64, denominator, level int) *rlwe.Plaintext {
		tb.Helper()
		pt := bgv.NewPlaintext(p, level)
		if err := enc.Encode(packBGVMatrixRow(tb, values, denominator, p.MaxSlots()), pt); err != nil {
			tb.Fatal(err)
		}
		return pt
	}
	seal := func(values []float64) *rlwe.Ciphertext {
		tb.Helper()
		ct, err := encryptor.EncryptNew(encode(values, bgvAttentionInputDenominator, maxLevel))
		return must(tb, ct, err)
	}

	packedQ := make([]float64, profile.slots())
	mask := make([]float64, profile.slots())
	for feature := range matrixWidth {
		for row := range profile.queries {
			mask[profile.index(feature, row, 0)] = 1
			for pos := range matrixCapacity {
				packedQ[profile.index(feature, row, pos)] = fixture.queries[row][feature]
			}
		}
	}
	trial := &bgvMatrixAttentionTrial{
		profile: profile, params: p, eval: bgv.NewEvaluator(p, keySet, scaleInvariant), enc: enc,
		decryptor: rlwe.NewDecryptor(p, sk), query: seal(packedQ),
		cache: matrixCache{
			seal(profile.packBank(fixture.keys, matrixActive)),
			seal(profile.packBank(fixture.values, matrixActive)),
		},
		outputMask: encode(mask, 1, valueLevel),
		scoreLevel: scoreLevel, valueLevel: valueLevel, scoreScale: scoreScale, valueScale: valueScale,
		keyLevels: levels, keyBytes: keyBytes,
	}
	for pos := matrixActive; pos < matrixCapacity; pos++ {
		trial.positionedAppends[pos-matrixActive] = matrixCache{
			seal(profile.packRow(fixture.keys[pos], pos)),
			seal(profile.packRow(fixture.values[pos], pos)),
		}
		trial.unpositioned[pos-matrixActive] = matrixCache{
			seal(profile.packRow(fixture.keys[pos], 0)),
			seal(profile.packRow(fixture.values[pos], 0)),
		}
	}
	return trial
}

func (tr *bgvMatrixAttentionTrial) append(cache matrixCache, delta matrixCache, shift int) (matrixCache, error) {
	if shift != 0 {
		keys, err := tr.eval.RotateColumnsNew(delta.keys, shift)
		if err != nil {
			return matrixCache{}, err
		}
		values, err := tr.eval.RotateColumnsNew(delta.values, shift)
		if err != nil {
			return matrixCache{}, err
		}
		delta = matrixCache{keys, values}
	}
	keys, err := tr.eval.AddNew(cache.keys, delta.keys)
	if err != nil {
		return matrixCache{}, err
	}
	values, err := tr.eval.AddNew(cache.values, delta.values)
	return matrixCache{keys, values}, err
}

func (tr *bgvMatrixAttentionTrial) multiply(a, b *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	out, err := tr.eval.MulRelinNew(a, b)
	if err != nil || tr.eval.ScaleInvariant {
		return out, err
	}
	return out, tr.eval.Rescale(out, out)
}

func (tr *bgvMatrixAttentionTrial) evaluate(cache matrixCache) (score, value *rlwe.Ciphertext, err error) {
	score, err = tr.multiply(tr.query, cache.keys)
	if err != nil {
		return nil, nil, fmt.Errorf("BGV score product: %w", err)
	}
	if err = tr.eval.InnerSum(score, tr.profile.queryStride*matrixCapacity, matrixWidth, score); err != nil {
		return nil, nil, fmt.Errorf("BGV score reduction: %w", err)
	}
	value, err = tr.multiply(score, cache.values)
	if err != nil {
		return nil, nil, fmt.Errorf("BGV value product: %w", err)
	}
	if err = tr.eval.InnerSum(value, 1, matrixCapacity, value); err != nil {
		return nil, nil, fmt.Errorf("BGV value reduction: %w", err)
	}
	// The exact mask is encoded at modular scale one and preserves the level.
	return score, value, tr.eval.Mul(value, tr.outputMask, value)
}

func (tr *bgvMatrixAttentionTrial) check(tb testing.TB, ct *rlwe.Ciphertext, want []float64, denominator, level int) {
	tb.Helper()
	if ct.Level() != level || ct.Degree() != 1 || !ct.IsBatched || !ct.IsNTT ||
		ct.LogDimensions != tr.params.LogMaxDimensions() ||
		ct.Scale.Mod == nil || ct.Scale.Mod.Uint64() != bgvAttentionModulus || ct.Scale.Uint64() == 0 {
		tb.Fatalf("BGV metadata mismatch level=%d degree=%d slots=%d scale=%d", ct.Level(), ct.Degree(), ct.Slots(), ct.Scale.Uint64())
	}
	got := make([]int64, tr.params.MaxSlots())
	if err := tr.enc.Decode(tr.decryptor.DecryptNew(ct), got); err != nil {
		tb.Fatal(err)
	}
	packed := packBGVMatrixRow(tb, want, denominator, tr.params.MaxSlots())
	for i, expected := range packed {
		if got[i] != expected {
			tb.Fatalf("BGV decoded numerator mismatch at slot %d on 1/%d grid: got %d want %d",
				i, denominator, got[i], expected)
		}
	}
}

func boundaryBGVMatrixFixture() matrixFixture {
	var f matrixFixture
	for row := range f.queries {
		for feature := range matrixWidth {
			f.queries[row][feature] = 9.0 / bgvAttentionInputDenominator
		}
	}
	for pos := range matrixCapacity {
		for feature := range matrixWidth {
			f.keys[pos][feature] = 8.0 / bgvAttentionInputDenominator
			f.values[pos][feature] = 11.0 / bgvAttentionInputDenominator
			if feature%2 != 0 {
				f.values[pos][feature] = -f.values[pos][feature]
			}
		}
	}
	return f
}

func TestBatch025BGVAttention(t *testing.T) {
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: []int{45, 38, 38, 38}, LogP: []int{50}, LogDefaultScale: 38,
	})
	matched := must(t, params, err)
	for _, mode := range []struct {
		name           string
		scaleInvariant bool
	}{{"stock_bgv", false}, {"bfv_tensoring", true}} {
		for _, profile := range matrixProfiles {
			for _, input := range []struct {
				name    string
				fixture matrixFixture
			}{{"dyadic", newMatrixFixture()}, {"boundary", boundaryBGVMatrixFixture()}} {
				t.Run(mode.name+"/"+profile.name+"/"+input.name, func(t *testing.T) {
					tr := newBGVMatrixAttentionTrial(t, profile, input.fixture, matched, mode.scaleInvariant)
					positioned, shifted := tr.cache, tr.cache
					for active := matrixActive; active <= matrixCapacity; active++ {
						if active > matrixActive {
							pos := active - 1
							next, err := tr.append(positioned, tr.positionedAppends[pos-matrixActive], 0)
							positioned = must(t, next, err)
							next, err = tr.append(shifted, tr.unpositioned[pos-matrixActive], -pos)
							shifted = must(t, next, err)
						}
						wantScore, wantValue := profile.clear(input.fixture, active)
						for _, bank := range []matrixCache{positioned, shifted} {
							score, value, err := tr.evaluate(bank)
							if err != nil {
								t.Fatal(err)
							}
							tr.check(t, score, wantScore, bgvAttentionScoreDenominator, tr.scoreLevel)
							tr.check(t, value, wantValue, bgvAttentionValueDenominator, tr.valueLevel)
							if !score.Scale.Equal(tr.scoreScale) || !value.Scale.Equal(tr.valueScale) {
								t.Fatalf("BGV score/value scales (%d,%d), want (%d,%d)",
									score.Scale.Uint64(), value.Scale.Uint64(), tr.scoreScale.Uint64(), tr.valueScale.Uint64())
							}
							tr.check(t, bank.keys, profile.packBank(input.fixture.keys, active),
								bgvAttentionInputDenominator, tr.params.MaxLevel())
							tr.check(t, bank.values, profile.packBank(input.fixture.values, active),
								bgvAttentionInputDenominator, tr.params.MaxLevel())
						}
					}
					tr.check(t, tr.cache.keys, profile.packBank(input.fixture.keys, matrixActive),
						bgvAttentionInputDenominator, tr.params.MaxLevel())
					tr.check(t, tr.cache.values, profile.packBank(input.fixture.values, matrixActive),
						bgvAttentionInputDenominator, tr.params.MaxLevel())
					t.Logf("N=%d Q=%v P=%v T=%d logical_slots=%d physical_slots=%d score_level=%d value_level=%d score_scale=%d value_scale=%d key_caps=%v key_bytes=%d",
						tr.params.N(), tr.params.Q(), tr.params.P(), tr.params.PlaintextModulus(),
						profile.slots(), tr.params.MaxSlots(), tr.scoreLevel, tr.valueLevel,
						tr.scoreScale.Uint64(), tr.valueScale.Uint64(), tr.keyLevels, tr.keyBytes)
				})
			}
		}
	}
}
