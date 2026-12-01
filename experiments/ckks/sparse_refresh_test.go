package refresh

import (
	"fmt"
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

func (f *sparseRefresh) checkSparse(t testing.TB, out *rlwe.Ciphertext, want []complex128, level int) float64 {
	t.Helper()
	wantScale := f.residual.DefaultScale().Float64()
	if out.Degree() != 1 || out.LogSlots() != sparseLogSlots || out.Level() != level ||
		!(math.Abs(out.Scale.Float64()/wantScale-1) <= 1e-8) {
		t.Fatalf("sparse output metadata: degree=%d logSlots=%d level=%d (want %d) scale=%g",
			out.Degree(), out.LogSlots(), out.Level(), level, out.Scale.Float64())
	}
	got, err := f.decode(out, sparseLogSlots, out.Scale)
	return maxError(must(t, got, err), want)
}

func TestSparseRefreshLayouts(t *testing.T) {
	f, err := newSparseRefresh(9, []int{56, 56})
	f = must(t, f, err)
	shapes := []sparseShape{f.shape(true), f.shape(false)}
	if err := f.extendKeys(shapes); err != nil {
		t.Fatal(err)
	}
	x := sparseInput(0)
	in, err := f.input(x)
	in = must(t, in, err)
	y, err := f.prefix(in)
	y = must(t, y, err)
	for mi, mode := range f.modes {
		z, err := f.reduce(y, mode)
		z = must(t, z, err)
		if mi == 0 {
			stock, err := f.stock.SlotsToCoeffs(z, nil)
			stock = must(t, stock, err)
			widened, err := f.decode(stock, sparseLogSlots+1, stock.Scale)
			widened = must(t, widened, err)
			if a := maxError(widened[:sparseSlots], widened[sparseSlots:]); !(a < 2e-4) {
				t.Fatalf("native sparse layout is not periodic: %g", a)
			}
		}
		for _, shape := range shapes {
			for _, cuts := range []int{allCuts, 3, 1, 0} {
				name := fmt.Sprintf("%s/%s/%03b", shape.name, mode.Name, cuts)
				t.Run(name, func(t *testing.T) {
					p, err := f.prepare(f.cut(shape, cuts), mode)
					p = must(t, p, err)
					out, err := f.tail(z, p, false)
					maxErr := f.checkSparse(t, must(t, out, err), clearApply(shape.app, x), p.cost.RetainedLevel)
					t.Logf("rotations=%d masks=%d error=%.9g", p.cost.Rotations, p.cost.Masks, maxErr)
					if cuts == 3 {
						base := f.finishCosts(f.cut(shape, allCuts), mode)
						if (shape.name == "aligned" && (p.cost.Rotations >= base.Rotations || p.cost.Masks >= base.Masks)) ||
							(shape.name == "expanding" && (p.cost.Rotations <= base.Rotations || p.cost.Masks <= base.Masks)) {
							t.Fatalf("representative support tradeoff: separate=%+v partial=%+v", base, p.cost)
						}
					}
					if mi == 0 && !(maxErr < 2e-4) {
						t.Fatalf("reference mode error %g exceeds 2e-4", maxErr)
					}
				})
			}
		}
	}
}
