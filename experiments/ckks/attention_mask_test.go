package refresh

import (
	"math"
	"testing"
)

func TestBatch025CKKSMaskControl(t *testing.T) {
	for _, profile := range matrixProfiles {
		for _, input := range []struct {
			name    string
			fixture matrixFixture
		}{
			{"dyadic", newMatrixFixture()},
			{"boundary", boundaryBGVMatrixFixture()},
		} {
			t.Run(profile.name+"/"+input.name, func(t *testing.T) {
				tr := newMatrixAttentionTrial(t, profile, input.fixture)
				positioned, shifted := tr.cache, tr.cache
				var worstScore, worstRescaled, worstLazy float64
				for active := matrixActive; active <= matrixCapacity; active++ {
					if active > matrixActive {
						index := active - 1 - matrixActive
						next, err := tr.append(positioned, tr.positionedAppends[index], 0)
						positioned = must(t, next, err)
						next, err = tr.append(shifted, tr.unpositioned[index], -(active - 1))
						shifted = must(t, next, err)
					}
					wantScore, wantValue := profile.clear(input.fixture, active)
					for _, bank := range []matrixCache{positioned, shifted} {
						score, value, err := tr.evaluateBeforeMaskRescale(bank)
						if err != nil {
							t.Fatal(err)
						}
						worstScore = max(worstScore, tr.check(t, score, wantScore, 2))
						worstLazy = max(worstLazy, tr.checkAtScale(t, value, wantValue, 1,
							tr.params.DefaultScale().Mul(tr.outputMask.Scale)))
						if err = tr.eval.Rescale(value, value); err != nil {
							t.Fatal(err)
						}
						worstRescaled = max(worstRescaled, tr.check(t, value, wantValue, 0))
					}
				}
				t.Logf("N=%d Q=%v P=%v Xs=%v Xe=%v key_caps=%v key_bytes=%d",
					tr.params.N(), tr.params.Q(), tr.params.P(), tr.params.Xs(), tr.params.Xe(), tr.keyLevels, tr.keyBytes)
				t.Logf("logical_slots=%d score_error=%.12g final_rescaled_error=%.12g final_lazy_error=%.12g final_lazy_log2_scale=%.12g",
					profile.slots(), worstScore, worstRescaled, worstLazy,
					math.Log2(tr.params.DefaultScale().Mul(tr.outputMask.Scale).Float64()))
			})
		}
	}
}
