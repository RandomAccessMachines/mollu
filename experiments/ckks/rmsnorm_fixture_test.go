package refresh

import (
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const rmsSlots = 8

type rmsWork struct {
	CiphertextMul int `json:"ciphertext_multiply_and_relinearize"`
	ScalarMul     int `json:"scalar_multiply"`
	Add           int `json:"add"`
	Rotate        int `json:"rotate"`
	Rescale       int `json:"rescale"`
}

type rmsFixture struct {
	t         testing.TB
	params    ckks.Parameters
	eval      *ckks.Evaluator
	enc       *ckks.Encoder
	encryptor *rlwe.Encryptor
	decryptor *rlwe.Decryptor
	work      rmsWork
}

func newRMSFixture(t testing.TB, qCount int) *rmsFixture {
	t.Helper()
	logQ := make([]int, qCount)
	logQ[0] = 55
	for i := 1; i < qCount; i++ {
		logQ[i] = 40
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 11, LogQ: logQ, LogP: []int{61, 61},
		LogDefaultScale: 40, RingType: ring.Standard, Xs: ring.Ternary{H: 64},
	})
	params = must(t, params, err)
	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	gals := []uint64{params.GaloisElement(1), params.GaloisElement(2), params.GaloisElement(4)}
	keys := rlwe.NewMemEvaluationKeySet(kgen.GenRelinearizationKeyNew(sk), kgen.GenGaloisKeysNew(gals, sk)...)
	return &rmsFixture{
		t: t, params: params, eval: ckks.NewEvaluator(params, keys), enc: ckks.NewEncoder(params),
		encryptor: rlwe.NewEncryptor(params, sk), decryptor: rlwe.NewDecryptor(params, sk),
	}
}

func (f *rmsFixture) check(err error) {
	f.t.Helper()
	if err != nil {
		f.t.Fatal(err)
	}
}

func (f *rmsFixture) encryptVec(vals []float64) *rlwe.Ciphertext {
	f.t.Helper()
	if len(vals) != rmsSlots {
		f.t.Fatal("invalid RMSNorm vector size")
	}
	buf := make([]float64, f.params.MaxSlots())
	for i := range buf {
		buf[i] = vals[i%rmsSlots]
	}
	pt := ckks.NewPlaintext(f.params, f.params.MaxLevel())
	f.check(f.enc.Encode(buf, pt))
	out, err := f.encryptor.EncryptNew(pt)
	return must(f.t, out, err)
}

func (f *rmsFixture) encryptScalar(v float64) *rlwe.Ciphertext {
	s := make([]float64, rmsSlots)
	for i := range s {
		s[i] = v
	}
	return f.encryptVec(s)
}

func (f *rmsFixture) decodeHead(ct *rlwe.Ciphertext) []float64 {
	out := make([]float64, f.params.MaxSlots())
	f.check(f.enc.Decode(f.decryptor.DecryptNew(ct), out))
	return out[:rmsSlots]
}

func (f *rmsFixture) decodeComplex(ct *rlwe.Ciphertext) []complex128 {
	out := make([]complex128, f.params.MaxSlots())
	f.check(f.enc.Decode(f.decryptor.DecryptNew(ct), out))
	return out
}

func (f *rmsFixture) mul(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
	ct, err := f.eval.MulRelinNew(a, b)
	ct = must(f.t, ct, err)
	f.work.CiphertextMul++
	f.check(f.eval.Rescale(ct, ct))
	f.work.Rescale++
	return ct
}

func (f *rmsFixture) scalar(a *rlwe.Ciphertext, c float64) *rlwe.Ciphertext {
	ct, err := f.eval.MulNew(a, c)
	f.work.ScalarMul++
	return must(f.t, ct, err)
}

func (f *rmsFixture) scalarRescale(a *rlwe.Ciphertext, c float64) *rlwe.Ciphertext {
	ct := f.scalar(a, c)
	f.check(f.eval.Rescale(ct, ct))
	f.work.Rescale++
	return ct
}

func (f *rmsFixture) add(a *rlwe.Ciphertext, b rlwe.Operand) *rlwe.Ciphertext {
	ct, err := f.eval.AddNew(a, b)
	f.work.Add++
	return must(f.t, ct, err)
}

func (f *rmsFixture) meanSquare(v *rlwe.Ciphertext) *rlwe.Ciphertext {
	acc := f.mul(v, v)
	for _, rotation := range []int{1, 2, 4} {
		ct, err := f.eval.RotateNew(acc, rotation)
		f.check(f.eval.Add(acc, must(f.t, ct, err), acc))
		f.work.Rotate++
		f.work.Add++
	}
	return f.scalarRescale(acc, 1.0/rmsSlots)
}

func (f *rmsFixture) rootSteps(s, y *rlwe.Ciphertext, iters int) *rlwe.Ciphertext {
	for range iters {
		y2 := f.mul(y, y)
		t := f.add(f.scalar(f.mul(s, y2), -1), 3.0)
		y = f.mul(f.scalarRescale(y, 0.5), t)
	}
	return y
}

func (f *rmsFixture) invRoot(s *rlwe.Ciphertext, y0 float64, iters int) *rlwe.Ciphertext {
	return f.rootSteps(s, f.encryptScalar(y0), iters)
}

func (f *rmsFixture) inv(s *rlwe.Ciphertext, y0 float64, iters int) *rlwe.Ciphertext {
	y := f.encryptScalar(y0)
	for range iters {
		y = f.mul(y, f.add(f.scalar(f.mul(s, y), -1), 2.0))
	}
	return y
}
