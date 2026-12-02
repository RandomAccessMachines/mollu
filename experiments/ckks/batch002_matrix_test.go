package refresh

import (
	"math"
	"math/bits"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	matrixWidth    = 8
	matrixCapacity = 8
	matrixActive   = 6
	matrixQueries  = 4
)

type matrixProfile struct {
	name        string
	queries     int
	queryStride int
}

var matrixProfiles = []matrixProfile{
	{"prefill_q4", 4, 4},
	{"decode_q1", 1, 1},
	{"decode_q1_retained_layout", 1, 4},
}

func (p matrixProfile) slots() int {
	return matrixWidth * p.queryStride * matrixCapacity
}

func (p matrixProfile) index(feature, query, position int) int {
	return (feature*p.queryStride+query)*matrixCapacity + position
}

type matrixBank = [matrixCapacity][matrixWidth]float64

type matrixFixture struct {
	queries [matrixQueries][matrixWidth]float64
	keys    matrixBank
	values  matrixBank
}

func newMatrixFixture() matrixFixture {
	var f matrixFixture
	for r := range f.queries {
		for k := range f.queries[r] {
			f.queries[r][k] = float64((5*r+3*k+r*k)%19-9) / 16
		}
	}
	for j := range f.keys {
		for k := range f.keys[j] {
			f.keys[j][k] = float64((7*j+2*k+j*k)%17-8) / 16
			f.values[j][k] = float64((3*j+5*k+j*k)%23-11) / 16
		}
	}
	return f
}

type matrixCache struct {
	keys   *rlwe.Ciphertext
	values *rlwe.Ciphertext
}

type matrixAttentionTrial struct {
	profile           matrixProfile
	params            ckks.Parameters
	eval              *ckks.Evaluator
	enc               *ckks.Encoder
	decryptor         *rlwe.Decryptor
	query             *rlwe.Ciphertext
	cache             matrixCache
	positionedAppends [matrixCapacity - matrixActive]matrixCache
	unpositioned      [matrixCapacity - matrixActive]matrixCache
	outputMask        *rlwe.Plaintext
	keyLevels         map[int]int
	keyBytes          int
}

func (p matrixProfile) packBank(bank matrixBank, active int) []float64 {
	slots := make([]float64, p.slots())
	for feature := range matrixWidth {
		for query := range p.queryStride {
			for pos := range active {
				slots[p.index(feature, query, pos)] = bank[pos][feature]
			}
		}
	}
	return slots
}

func (p matrixProfile) packRow(row [matrixWidth]float64, position int) []float64 {
	slots := make([]float64, p.slots())
	for feature := range matrixWidth {
		for query := range p.queryStride {
			slots[p.index(feature, query, position)] = row[feature]
		}
	}
	return slots
}

func newMatrixAttentionTrial(tb testing.TB, profile matrixProfile, fixture matrixFixture) *matrixAttentionTrial {
	tb.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: []int{45, 38, 38, 38}, LogP: []int{50}, LogDefaultScale: 38,
	})
	p := must(tb, params, err)
	maxLevel := p.MaxLevel()
	levels := make(map[int]int)
	for i := 1; i < matrixWidth; i <<= 1 {
		levels[i*profile.queryStride*matrixCapacity] = maxLevel - 1
	}
	for i := 1; i < matrixCapacity; i <<= 1 {
		levels[i] = maxLevel - 2
	}
	for pos := matrixActive; pos < matrixCapacity; pos++ {
		levels[-pos] = maxLevel
	}
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	keys := make([]*rlwe.GaloisKey, 0, len(levels))
	for shift, level := range levels {
		keys = append(keys, gen.GenGaloisKeyNew(p.GaloisElement(shift), sk, rlwe.EvaluationKeyParameters{LevelQ: &level}))
	}
	keySet := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), keys...)
	encoder := ckks.NewEncoder(p)
	encryptor := rlwe.NewEncryptor(p, sk)
	encode := func(values []float64, level int, scale rlwe.Scale) *rlwe.Plaintext {
		tb.Helper()
		pt := ckks.NewPlaintext(p, level)
		pt.LogDimensions = ring.Dimensions{Cols: bits.TrailingZeros(uint(profile.slots()))}
		pt.Scale = scale
		if err := encoder.Encode(values, pt); err != nil {
			tb.Fatal(err)
		}
		return pt
	}
	seal := func(values []float64) *rlwe.Ciphertext {
		tb.Helper()
		ct, err := encryptor.EncryptNew(encode(values, maxLevel, p.DefaultScale()))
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
	trial := &matrixAttentionTrial{
		profile: profile, params: p, eval: ckks.NewEvaluator(p, keySet), enc: encoder,
		decryptor: rlwe.NewDecryptor(p, sk), query: seal(packedQ),
		cache: matrixCache{
			seal(profile.packBank(fixture.keys, matrixActive)),
			seal(profile.packBank(fixture.values, matrixActive)),
		},
		outputMask: encode(mask, maxLevel-2, rlwe.NewScale(p.Q()[maxLevel-2])),
		keyLevels:  levels, keyBytes: keySet.BinarySize(),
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

func (tr *matrixAttentionTrial) append(cache matrixCache, delta matrixCache, shift int) (matrixCache, error) {
	if shift != 0 {
		keys, err := tr.eval.RotateNew(delta.keys, shift)
		if err != nil {
			return matrixCache{}, err
		}
		values, err := tr.eval.RotateNew(delta.values, shift)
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

func (tr *matrixAttentionTrial) multiply(a, b *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	out, err := tr.eval.MulRelinNew(a, b)
	if err != nil {
		return nil, err
	}
	return out, tr.eval.Rescale(out, out)
}

func (tr *matrixAttentionTrial) evaluate(cache matrixCache) (score, value *rlwe.Ciphertext, err error) {
	score, value, err = tr.evaluateBeforeMaskRescale(cache)
	if err != nil {
		return nil, nil, err
	}
	return score, value, tr.eval.Rescale(value, value)
}

func (tr *matrixAttentionTrial) evaluateBeforeMaskRescale(cache matrixCache) (score, value *rlwe.Ciphertext, err error) {
	score, err = tr.multiply(tr.query, cache.keys)
	if err != nil {
		return nil, nil, err
	}
	// The reduction spans the whole cyclic feature axis, so every plane gets each score.
	if err = tr.eval.InnerSum(score, tr.profile.queryStride*matrixCapacity, matrixWidth, score); err != nil {
		return nil, nil, err
	}
	value, err = tr.multiply(score, cache.values)
	if err != nil {
		return nil, nil, err
	}
	// The token reduction is valid at position zero of each query and feature block.
	if err = tr.eval.InnerSum(value, 1, matrixCapacity, value); err != nil {
		return nil, nil, err
	}
	if err = tr.eval.Mul(value, tr.outputMask, value); err != nil {
		return nil, nil, err
	}
	return score, value, nil
}

func (p matrixProfile) clear(f matrixFixture, active int) ([]float64, []float64) {
	scores, values := make([]float64, p.slots()), make([]float64, p.slots())
	for row := range p.queries {
		for pos := range active {
			var score float64
			for k := range matrixWidth {
				score += f.queries[row][k] * f.keys[pos][k]
			}
			for feature := range matrixWidth {
				scores[p.index(feature, row, pos)] = score
				values[p.index(feature, row, 0)] += score * f.values[pos][feature]
			}
		}
	}
	return scores, values
}

func (tr *matrixAttentionTrial) check(tb testing.TB, ct *rlwe.Ciphertext, want []float64, level int) float64 {
	return tr.checkAtScale(tb, ct, want, level, tr.params.DefaultScale())
}

func (tr *matrixAttentionTrial) checkAtScale(tb testing.TB, ct *rlwe.Ciphertext, want []float64, level int, scale rlwe.Scale) float64 {
	tb.Helper()
	scaleRatio := ct.Scale.Float64() / scale.Float64()
	if ct.Level() != level || ct.Degree() != 1 || ct.Slots() != len(want) || !(math.Abs(scaleRatio-1) <= 1e-4) {
		tb.Fatalf("matrix output metadata: level=%d degree=%d slots=%d scale_ratio=%.12f", ct.Level(), ct.Degree(), ct.Slots(), scaleRatio)
	}
	got := make([]complex128, len(want))
	if err := tr.enc.Decode(tr.decryptor.DecryptNew(ct), got); err != nil {
		tb.Fatal(err)
	}
	var worst float64
	for i, expected := range want {
		delta := got[i] - complex(expected, 0)
		worst = max(worst, math.Hypot(real(delta), imag(delta)))
	}
	if !(worst <= 1e-5) {
		tb.Fatalf("matrix maximum slot error %.8g exceeds 1e-5", worst)
	}
	return worst
}

func TestBatch002MatrixAttention(t *testing.T) {
	fixture := newMatrixFixture()
	for _, profile := range matrixProfiles {
		t.Run(profile.name, func(t *testing.T) {
			trial := newMatrixAttentionTrial(t, profile, fixture)
			positioned, shifted := trial.cache, trial.cache
			for active := matrixActive; active <= matrixCapacity; active++ {
				if active > matrixActive {
					pos := active - 1
					next, err := trial.append(positioned, trial.positionedAppends[pos-matrixActive], 0)
					positioned = must(t, next, err)
					next, err = trial.append(shifted, trial.unpositioned[pos-matrixActive], -pos)
					shifted = must(t, next, err)
				}
				wantScore, wantValue := profile.clear(fixture, active)
				var worst [4]float64
				for i, bank := range []matrixCache{positioned, shifted} {
					score, value, err := trial.evaluate(bank)
					if err != nil {
						t.Fatal(err)
					}
					worst[i*2] = trial.check(t, score, wantScore, 2)
					worst[i*2+1] = trial.check(t, value, wantValue, 0)
					trial.check(t, bank.keys, profile.packBank(fixture.keys, active), 3)
					trial.check(t, bank.values, profile.packBank(fixture.values, active), 3)
				}
				t.Logf("active_rows=%d max_slot_errors(score,value) aligned=(%.8g,%.8g) shifted=(%.8g,%.8g)",
					active, worst[0], worst[1], worst[2], worst[3])
			}
			trial.check(t, trial.cache.keys, profile.packBank(fixture.keys, matrixActive), 3)
			trial.check(t, trial.cache.values, profile.packBank(fixture.values, matrixActive), 3)
			t.Logf("N=%d Q=%v P=%v slots=%d key_caps=%v key_bytes=%d cache_coeff_bytes=%d", trial.params.N(),
				trial.params.Q(), trial.params.P(), profile.slots(), trial.keyLevels, trial.keyBytes,
				2*2*trial.params.N()*(trial.params.MaxLevel()+1)*8)
		})
	}
}

func BenchmarkBatch002MatrixAttention(b *testing.B) {
	fixture := newMatrixFixture()
	for _, profile := range matrixProfiles {
		b.Run(profile.name, func(b *testing.B) {
			trial := newMatrixAttentionTrial(b, profile, fixture)
			next, err := trial.append(trial.cache, trial.positionedAppends[0], 0)
			updated := must(b, next, err)
			for _, variant := range []string{"contractions_and_output_mask", "positioned_append", "shifted_append", "shifted_append_and_contractions"} {
				b.Run(variant, func(b *testing.B) {
					b.ReportAllocs()
					for b.Loop() {
						var err error
						switch variant {
						case "contractions_and_output_mask":
							_, _, err = trial.evaluate(updated)
						case "positioned_append":
							_, err = trial.append(trial.cache, trial.positionedAppends[0], 0)
						case "shifted_append":
							_, err = trial.append(trial.cache, trial.unpositioned[0], -matrixActive)
						case "shifted_append_and_contractions":
							var cache matrixCache
							cache, err = trial.append(trial.cache, trial.unpositioned[0], -matrixActive)
							if err == nil {
								_, _, err = trial.evaluate(cache)
							}
						}
						if err != nil {
							b.Fatal(err)
						}
					}
				})
			}
		})
	}
}
