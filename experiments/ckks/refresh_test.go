package refresh

import (
	"fmt"
	"math"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const tolerance = 1e-5

func must[T any](tb testing.TB, value T, err error) T {
	tb.Helper()
	if err != nil {
		tb.Fatal(err)
	}
	return value
}

func (t *trial) input(tb testing.TB, profile int) (*rlwe.Ciphertext, []complex128) {
	tb.Helper()
	x := make([]complex128, t.residual.MaxSlots())
	for i := range x {
		switch profile {
		case 0:
			x[i] = complex(float64((3*i)%17-8)/16, float64((7*i)%19-9)/16)
		case 1:
			x[i] = complex(math.Pow(-1, float64(i))*0.95, math.Pow(-1, float64(i/2))*0.95)
		case 2:
			x[i] = complex(float64(i%5-2)*1e-8, float64(i%3-1)*1e-8)
		case 3:
			if i == 5 {
				x[i] = 0.6 - 0.5i
			}
		}
	}
	pt := ckks.NewPlaintext(t.residual, 0)
	if err := ckks.NewEncoder(t.residual).Encode(x, pt); err != nil {
		tb.Fatal(err)
	}
	ct := ckks.NewCiphertext(t.residual, 1, 0)
	if err := rlwe.NewEncryptor(t.residual, t.sk).Encrypt(pt, ct); err != nil {
		tb.Fatal(err)
	}
	return ct, clearApply(t.clearApp, x)
}

func (t *trial) check(tb testing.TB, result *rlwe.Ciphertext, want []complex128, level int) float64 {
	tb.Helper()
	wantScale := t.residual.DefaultScale().Float64()
	if result.Level() != level || result.Degree() != 1 || result.LogSlots() != t.residual.LogMaxSlots() ||
		!(math.Abs(result.Scale.Float64()/wantScale-1) <= 1e-8) {
		tb.Fatalf("result metadata: level=%d degree=%d logSlots=%d scale=%.12g", result.Level(),
			result.Degree(), result.LogSlots(), result.Scale.Float64())
	}
	got := make([]complex128, len(want))
	pt := rlwe.NewDecryptor(t.residual, t.sk).DecryptNew(result)
	if err := ckks.NewEncoder(t.residual).Decode(pt, got); err != nil {
		tb.Fatal(err)
	}
	error := maxError(got, want)
	if !(error <= tolerance) {
		tb.Fatalf("maximum absolute slot error: %.8g > %.8g", error, tolerance)
	}
	return error
}

type staticCounts struct {
	rotations   int
	masks       int
	maskBytes   int
	galoisKeys  int
	galoisBytes int
}

func (t *trial) costs(fused bool) staticCounts {
	// Charge a comparable suffix and include the prefix in the needed-key union.
	matrices := t.stock.S2CDFTMatrix.Matrices
	if fused {
		matrices = t.fused.S2CDFTMatrix.Matrices
	}
	stages := []lintrans.LinearTransformation{lintrans.LinearTransformation(matrices[len(matrices)-1])}
	if !fused {
		stages = append(stages, t.app)
	}
	stats := staticCounts{}
	for _, stage := range stages {
		stats.masks += len(stage.Vec)
		stats.rotations += rotations(stage)
		for _, poly := range stage.Vec {
			stats.maskBytes += 8 * t.params.N() * (poly.Q.Level() + poly.P.Level() + 2)
		}
	}
	needed := map[uint64]bool{t.params.GaloisElementForComplexConjugation(): true}
	for _, matrix := range slices.Concat(t.stock.C2SDFTMatrix.Matrices, matrices) {
		galoisSet(t.params, lintrans.LinearTransformation(matrix), needed)
	}
	if !fused {
		galoisSet(t.params, t.app, needed)
	}
	for id := range needed {
		stats.galoisBytes += t.keys.GaloisKeys[id].BinarySize()
	}
	stats.galoisKeys = len(needed)
	return stats
}

func TestTransformRefresh(t *testing.T) {
	for _, aligned := range []bool{true, false} {
		t.Run(fmt.Sprintf("aligned=%t", aligned), func(t *testing.T) {
			tr, err := newTrial(aligned)
			bench := must(t, tr, err)
			t.Logf("N=%d Q=%v P=%v bootstrapDepth=%d", bench.params.N(), bench.params.Q(),
				bench.params.P(), bench.stock.Depth())
			base, fused := bench.costs(false), bench.costs(true)
			t.Logf("separate=%+v fused=%+v allocated_eval_key_B=%d", base, fused, bench.keys.BinarySize())
			if aligned {
				if !(fused.rotations < base.rotations && fused.masks == 8 && base.masks == 10) {
					t.Fatalf("aligned costs: separate=%+v fused=%+v", base, fused)
				}
			} else if !(fused.rotations > base.rotations && fused.masks == 128 && base.masks == 24) {
				t.Fatalf("expanded costs: separate=%+v fused=%+v", base, fused)
			}
			var worstFull, worstTail [2]float64
			var worstRetained float64
			for profile := range 4 {
				input, want := bench.input(t, profile)
				re, im, err := bench.prefix(input)
				if err != nil {
					t.Fatal(err)
				}
				for i, fused := range []bool{false, true} {
					full, err := bench.run(input, fused, true)
					worstFull[i] = max(worstFull[i], bench.check(t, must(t, full, err), want, 2))
					tail, err := bench.tail(re, im, fused)
					worstTail[i] = max(worstTail[i], bench.check(t, must(t, tail, err), want, 2))
				}
				kept, err := bench.run(input, true, false)
				worstRetained = max(worstRetained, bench.check(t, must(t, kept, err), want, 3))
			}
			t.Logf("worst_slot_errors separate/fused full=%v tail=%v fused_retained=%g",
				worstFull, worstTail, worstRetained)
		})
	}
}

func BenchmarkTransformRefresh(b *testing.B) {
	for _, shape := range []struct {
		name    string
		aligned bool
	}{{"aligned", true}, {"expanding", false}} {
		b.Run(shape.name, func(b *testing.B) {
			tr, err := newTrial(shape.aligned)
			bench := must(b, tr, err)
			input, want := bench.input(b, 0)
			re, im, err := bench.prefix(input)
			if err != nil {
				b.Fatal(err)
			}
			for _, scope := range []string{"full", "tail"} {
				for _, fused := range []bool{false, true} {
					label := "separate"
					if fused {
						label = "fused"
					}
					b.Run(scope+"/"+label, func(b *testing.B) {
						evaluate := func() (*rlwe.Ciphertext, error) { return bench.run(input, fused, true) }
						if scope == "tail" {
							evaluate = func() (*rlwe.Ciphertext, error) { return bench.tail(re, im, fused) }
						}
						out, err := evaluate()
						slotError := bench.check(b, must(b, out, err), want, 2)
						stats := bench.costs(fused)
						b.ReportAllocs()
						for b.Loop() {
							if _, err := evaluate(); err != nil {
								b.Fatal(err)
							}
						}
						b.ReportMetric(float64(stats.rotations), "suffix_rotations/op")
						b.ReportMetric(float64(stats.masks), "suffix_masks/op")
						b.ReportMetric(float64(stats.maskBytes), "suffix_mask_coeff_B")
						b.ReportMetric(float64(stats.galoisKeys), "required_galois_keys")
						b.ReportMetric(float64(stats.galoisBytes), "required_galois_B")
						b.ReportMetric(float64(bench.keys.BinarySize()), "allocated_eval_key_B")
						b.ReportMetric(slotError*1e9, "max_slot_error_x1e9")
					})
				}
			}
		})
	}
}
