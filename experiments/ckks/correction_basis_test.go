package refresh

import (
	"math/cmplx"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type correctionFixture struct {
	params   ckks.Parameters
	encoder  *ckks.Encoder
	dec      *rlwe.Decryptor
	eval     *ckks.Evaluator
	key      *rlwe.RelinearizationKey
	products []*rlwe.Ciphertext
	a, b, w  [][]int
	expected [][]complex128
}

func newCorrectionFixture(tb testing.TB) *correctionFixture {
	tb.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: []int{45, 35, 35}, LogP: []int{46}, LogDefaultScale: 35,
		Xs: ring.Ternary{P: 2.0 / 3.0},
	})
	if err != nil {
		tb.Fatal(err)
	}
	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	key := kgen.GenRelinearizationKeyNew(sk)
	encoder := ckks.NewEncoder(params)
	encryptor := rlwe.NewEncryptor(params, sk)
	eval := ckks.NewEvaluator(params, rlwe.NewMemEvaluationKeySet(key))
	encrypt := func(v []complex128) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(params, params.MaxLevel())
		pt.LogDimensions.Cols = 3
		if err := encoder.Encode(v, pt); err != nil {
			tb.Fatal(err)
		}
		ct, err := encryptor.EncryptNew(pt)
		if err != nil {
			tb.Fatal(err)
		}
		return ct
	}
	const count, slots = 12, 8
	products := make([]*rlwe.Ciphertext, count)
	plain := make([][]complex128, count)
	for i := range products {
		x, y := make([]complex128, slots), make([]complex128, slots)
		plain[i] = make([]complex128, slots)
		for j := range x {
			x[j] = complex(float64((i+3*j)%9-4), float64((3*i+j)%7-3)) / 16
			y[j] = complex(float64((5*i+j)%11-5), float64((i+2*j)%7-3)) / 16
			plain[i][j] = x[j] * y[j]
		}
		products[i], err = eval.MulNew(encrypt(x), encrypt(y))
		if err != nil {
			tb.Fatal(err)
		}
	}
	a := [][]int{{1, 0}, {0, 1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}, {-1, 0}, {0, -1}}
	b := [][]int{{1, 0, -1, 0, 1, 0, -1, 0, 1, 0, -1, 0}, {0, 1, 0, 1, 0, -1, 0, -1, 0, 1, 0, 1}}
	w, expected := make([][]int, len(a)), make([][]complex128, len(a))
	for i := range w {
		w[i], expected[i] = make([]int, count), make([]complex128, slots)
		for j := range w[i] {
			w[i][j] = a[i][0]*b[0][j] + a[i][1]*b[1][j]
			for k, z := range plain[j] {
				expected[i][k] += complex(float64(w[i][j]), 0) * z
			}
		}
	}
	return &correctionFixture{params, encoder, rlwe.NewDecryptor(params, sk), eval, key, products, a, b, w, expected}
}

func (f *correctionFixture) combine(inputs []*rlwe.Ciphertext, weights []int, degree int) *rlwe.Ciphertext {
	level := inputs[0].Level()
	r := f.params.RingQ().AtLevel(level)
	out := ckks.NewCiphertext(f.params, degree, level)
	*out.MetaData = *inputs[0].MetaData
	for i, weight := range weights {
		for j := 0; j <= degree; j++ {
			switch weight {
			case 1:
				r.Add(out.Value[j], inputs[i].Value[j], out.Value[j])
			case -1:
				r.Sub(out.Value[j], inputs[i].Value[j], out.Value[j])
			}
		}
	}
	return out
}

func (f *correctionFixture) correctSquare(inputs []*rlwe.Ciphertext, weights []int) *rlwe.Ciphertext {
	level := inputs[0].Level()
	r := f.params.RingQ().AtLevel(level)
	square := r.NewPoly()
	for i, weight := range weights {
		switch weight {
		case 1:
			r.Add(square, inputs[i].Value[2], square)
		case -1:
			r.Sub(square, inputs[i].Value[2], square)
		}
	}
	out := ckks.NewCiphertext(f.params, 1, level)
	*out.MetaData = *inputs[0].MetaData
	f.eval.GadgetProduct(level, square, &f.key.GadgetCiphertext, out)
	return out
}

func (f *correctionFixture) evaluate(style string) ([]*rlwe.Ciphertext, error) {
	out := make([]*rlwe.Ciphertext, len(f.a))
	if style == "per-output" {
		for i, row := range f.w {
			ct, err := f.eval.RelinearizeNew(f.combine(f.products, row, 2))
			if err != nil {
				return nil, err
			}
			out[i] = ct
		}
	} else {
		basis := make([]*rlwe.Ciphertext, len(f.b))
		for i, row := range f.b {
			if style == "correct-only" {
				head := f.combine(f.products, row, 1)
				if err := f.eval.Add(head, f.correctSquare(f.products, row), head); err != nil {
					return nil, err
				}
				basis[i] = head
			} else {
				ct, err := f.eval.RelinearizeNew(f.combine(f.products, row, 2))
				if err != nil {
					return nil, err
				}
				basis[i] = ct
			}
		}
		for i, row := range f.a {
			out[i] = f.combine(basis, row, 1)
		}
	}
	for _, ct := range out {
		if err := f.eval.Rescale(ct, ct); err != nil {
			return nil, err
		}
	}
	return out, nil
}

func (f *correctionFixture) check(tb testing.TB, xs []*rlwe.Ciphertext) {
	tb.Helper()
	var worst float64
	level := f.params.MaxLevel()
	scale := f.products[0].Scale.Div(rlwe.NewScale(f.params.Q()[level]))
	for j, out := range xs {
		if out.Level() != level-1 || out.Degree() != 1 || out.LogSlots() != 3 || !out.Scale.Equal(scale) {
			tb.Fatalf("bad output contract: level %d degree %d slots %d scale %v", out.Level(), out.Degree(), out.LogSlots(), out.Scale.Float64())
		}
		got := make([]complex128, 8)
		if err := f.encoder.Decode(f.dec.DecryptNew(out), got); err != nil {
			tb.Fatal(err)
		}
		for i, value := range got {
			worst = max(worst, cmplx.Abs(value-f.expected[j][i]))
		}
	}
	if !(worst < 1e-7) {
		tb.Fatalf("worst slot error %g", worst)
	}
	tb.Logf("worst slot error %.3g", worst)
}

func TestCorrectionBasis(t *testing.T) {
	for range 4 {
		f := newCorrectionFixture(t)
		var reference []*rlwe.Ciphertext
		for _, style := range []string{"per-output", "factored-lazy", "correct-only"} {
			out, err := f.evaluate(style)
			if err != nil {
				t.Fatal(err)
			}
			f.check(t, out)
			if style == "factored-lazy" {
				reference = out
			} else if style == "correct-only" {
				for i, ct := range out {
					if !ct.Equal(reference[i]) {
						t.Fatalf("correction-only output %d differs from factored lazy", i)
					}
				}
			}
		}
	}
}

func BenchmarkCorrectionBasis(b *testing.B) {
	f := newCorrectionFixture(b)
	for _, style := range []string{"per-output", "factored-lazy", "correct-only"} {
		b.Run(style, func(b *testing.B) {
			checks := len(f.b)
			if style == "per-output" {
				checks = len(f.w)
			}
			b.ReportAllocs()
			for b.Loop() {
				if _, err := f.evaluate(style); err != nil {
					b.Fatal(err)
				}
			}
			b.ReportMetric(float64(checks), "switches/op")
			b.ReportMetric(float64(f.key.BinarySize()), "key_B")
		})
	}
}
