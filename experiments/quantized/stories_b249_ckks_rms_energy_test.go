package quantized

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b249Q0 = b247Q
	b249Q1 = 9007199253921793
	b249P  = 9007199252840449
)

var b249Heads = []int{2048, 4096}
var b249Features = []int{32, 64, 128, 256, 512, 1024}

type b249IO interface {
	MarshalBinary() ([]byte, error)
	UnmarshalBinary([]byte) error
	BinarySize() int
}

type b249Wire struct {
	Name            string `json:"name"`
	Bytes           int    `json:"native_bytes"`
	Tight           int    `json:"tight_with_native_headers_bytes"`
	CoeffBytes      int    `json:"native_coefficient_bytes"`
	TightCoeffBytes int    `json:"tight_coefficient_bytes"`
	SHA256          string `json:"sha256"`
}

func b249TightPoly(t *testing.T, limbs [][]uint64, moduli []uint64) (word, tight int) {
	t.Helper()
	for i, limb := range limbs {
		q := moduli[i]
		width := uint(bits.Len64(q - 1))
		packed := make([]byte, len(limb)*int(width)/8)
		opened := make([]uint64, len(limb))
		if len(limb) != 16384 || !tightColumnPack(packed, limb, q, width) || !tightColumnOpen(opened, packed, q, width) ||
			!slices.Equal(opened, limb) {
			t.Fatalf("B249 tight coefficient round-trip failed for prime %d", q)
		}
		word += len(limb) * 8
		tight += len(packed)
	}
	return
}

func b249WireFrame(t *testing.T, name string, a, b b249IO, word, tight int) b249Wire {
	t.Helper()
	frame, err := a.MarshalBinary()
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, b.UnmarshalBinary(frame))
	code, err := b.MarshalBinary()
	checkSignedCKKSError(t, err)
	if len(frame) != a.BinarySize() || !bytes.Equal(frame, code) || len(frame) <= word || word < tight {
		t.Fatalf("B249 %s wire or native overhead mismatch", name)
	}
	return b249Wire{name, len(frame), len(frame) - word + tight, word, tight, fmt.Sprintf("%x", sha256.Sum256(frame))}
}

func b249Metadata(t *testing.T, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) {
	t.Helper()
	if ct.Degree() != 1 || ct.Level() != level || ct.Slots() != b247Slots || !ct.Scale.Equal(scale) ||
		!ct.IsBatched || !ct.IsNTT || ct.IsMontgomery {
		t.Fatalf("B249 expected degree one, level %d, scale %g and %d slots, got %d/%d/%g/%d", level,
			scale.Float64(), b247Slots, ct.Degree(), ct.Level(), ct.Scale.Float64(), ct.Slots())
	}
}

func b249TransferCipher(t *testing.T, name string, p ckks.Parameters, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) (*rlwe.Ciphertext, b249Wire) {
	t.Helper()
	b249Metadata(t, ct, level, scale)
	var word, tight int
	for _, poly := range ct.Value {
		w, z := b249TightPoly(t, poly.Coeffs, p.Q())
		word, tight = word+w, tight+z
	}
	out := new(rlwe.Ciphertext)
	wire := b249WireFrame(t, name, ct, out, word, tight)
	b249Metadata(t, out, level, scale)
	return out, wire
}

type b249Key struct {
	Wire         b249Wire `json:"seeded_wire"`
	Galois       uint64   `json:"galois_element"`
	Level        int      `json:"q_level"`
	PLevel       int      `json:"p_level"`
	Rows         int      `json:"rows"`
	Uses         int      `json:"uses"`
	Expanded     int      `json:"expanded_native_bytes"`
	ExpandedPoly int      `json:"expanded_coefficient_bytes"`
}

func b249KeyFrame(t *testing.T, p ckks.Parameters, name string, g uint64, level, uses int, src, dst b249IO,
	a, b *rlwe.EvaluationKey) b249Key {
	t.Helper()
	if !a.IsCompressed() || a.Seed == nil || a.LevelQ() != level || a.LevelP() != 0 || a.BaseTwoDecomposition != 0 ||
		a.BaseRNSDecompositionVectorSize() != level+1 {
		t.Fatal("B249 key differs from the declared seeded, capped singleton shape")
	}
	var word, tight int
	for _, row := range a.Value {
		if len(row) != 1 || len(row[0]) != 1 {
			t.Fatal("B249 key requires exactly one seeded body per row")
		}
		qw, qt := b249TightPoly(t, row[0][0].Q.Coeffs, p.Q())
		pw, pt := b249TightPoly(t, row[0][0].P.Coeffs, p.P())
		word, tight = word+qw+pw, tight+qt+pt
	}
	wire := b249WireFrame(t, name, src, dst, word, tight)
	checkSignedCKKSError(t, b.Expand(p, nil))
	b.Seed = nil
	var expanded int
	for _, row := range b.Value {
		if len(row) != 1 || len(row[0]) != 2 {
			t.Fatal("B249 expanded key must contain both components")
		}
		for _, qp := range row[0] {
			if qp.LevelQ() != level || qp.LevelP() != 0 {
				t.Fatal("B249 expansion changed a key cap")
			}
			for _, poly := range []ring.Poly{qp.Q, qp.P} {
				for _, limb := range poly.Coeffs {
					expanded += 8 * len(limb)
				}
			}
		}
	}
	if expanded != 2*word {
		t.Fatal("B249 expanded key has inconsistent actual storage")
	}
	return b249Key{wire, g, level, 0, level + 1, uses, dst.BinarySize(), expanded}
}

func b249Issue(t *testing.T, p ckks.Parameters, kgen *rlwe.KeyGenerator, sk *rlwe.SecretKey) (*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	one, zero := 1, 0
	upper := rlwe.EvaluationKeyParameters{LevelQ: &one, LevelP: &zero, Compressed: true}
	lower := rlwe.EvaluationKeyParameters{LevelQ: &zero, LevelP: &zero, Compressed: true}
	relin := new(rlwe.RelinearizationKey)
	r := kgen.GenRelinearizationKeyNew(sk, upper)
	keys := []b249Key{b249KeyFrame(t, p, "shared_relinearization", 0, 1, 2, r, relin, &r.EvaluationKey, &relin.EvaluationKey)}
	var gks []*rlwe.GaloisKey
	issue := func(name string, g uint64, level int, config rlwe.EvaluationKeyParameters) {
		src, out := kgen.GenGaloisKeyNew(g, sk, config), new(rlwe.GaloisKey)
		keys = append(keys, b249KeyFrame(t, p, name, g, level, 1, src, out, &src.EvaluationKey, &out.EvaluationKey))
		if out.GaloisElement != g {
			t.Fatal("B249 actual Galois key identity changed")
		}
		gks = append(gks, out)
	}
	for _, k := range b249Heads {
		issue(fmt.Sprintf("rotate_%d", k), p.GaloisElement(k), 1, upper)
	}
	issue("conjugate", p.GaloisElementForComplexConjugation(), 1, upper)
	for _, k := range b249Features {
		issue(fmt.Sprintf("rotate_%d", k), p.GaloisElement(k), 0, lower)
	}
	return rlwe.NewMemEvaluationKeySet(relin, gks...), keys
}

func b249Fold(t *testing.T, evaluate *ckks.Evaluator, x *rlwe.Ciphertext, shifts []int) {
	t.Helper()
	for _, shift := range shifts {
		r, err := evaluate.RotateNew(x, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, evaluate.Add(x, r, x))
	}
}

func b249Evaluate(t *testing.T, p ckks.Parameters, bank *rlwe.MemEvaluationKeySet, in [3]*rlwe.Ciphertext) (res, energy *rlwe.Ciphertext) {
	t.Helper()
	eval := ckks.NewEvaluator(p, bank)
	x, err := eval.MulRelinNew(in[0], in[1])
	checkSignedCKKSError(t, err)
	b249Metadata(t, x, 1, in[2].Scale)
	checkSignedCKKSError(t, eval.Add(x, in[2], x))
	b249Fold(t, eval, x, b249Heads)
	c, err := eval.ConjugateNew(x)
	checkSignedCKKSError(t, err)
	res, err = eval.AddNew(x, c)
	checkSignedCKKSError(t, err)
	res.Scale = res.Scale.Mul(p.NewScale(2))
	b249Metadata(t, res, 1, p.NewScale(1<<51))
	energy, err = eval.MulRelinNew(res, res)
	checkSignedCKKSError(t, err)
	b249Metadata(t, energy, 1, res.Scale.Mul(res.Scale))
	checkSignedCKKSError(t, eval.Rescale(energy, energy))
	b249Fold(t, eval, energy, b249Features)
	energy.Scale = energy.Scale.Mul(p.NewScale(64 * successorRadius))
	checkSignedCKKSError(t, eval.Add(energy, (successorEpsilon-successorCenter)/successorRadius, energy))
	return
}

type b249Stage struct {
	WorstPrepared float64 `json:"max_complex_exact_prepared_error"`
	WorstModel    float64 `json:"max_complex_model_error"`
	MinReal       float64 `json:"minimum_real"`
	MaxReal       float64 `json:"maximum_real"`
	MaxImag       float64 `json:"maximum_abs_imag"`
	Level         int     `json:"level"`
	LogScale      float64 `json:"log2_scale"`
	Slots         int     `json:"slots"`
	Failure       string  `json:"failure,omitempty"`
	Words         []byte  `json:"slot_components_le"`
}

func b249Read(t *testing.T, codec *ckks.Encoder, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, prepared, model []float64, chart bool) (out b249Stage) {
	t.Helper()
	values := make([]complex128, b247Slots)
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(ct), values))
	out.Level, out.LogScale, out.Slots = ct.Level(), ct.Scale.Log2(), len(values)
	out.Words = make([]byte, 0, 16*len(values))
	out.MinReal, out.MaxReal = math.MaxFloat64, -math.MaxFloat64
	for i, x := range values {
		out.Words = binary.LittleEndian.AppendUint64(out.Words, math.Float64bits(real(x)))
		out.Words = binary.LittleEndian.AppendUint64(out.Words, math.Float64bits(imag(x)))
		p, m := cmplx.Abs(x-complex(prepared[i], 0)), cmplx.Abs(x-complex(model[i], 0))
		if math.IsNaN(p) || math.IsNaN(m) || math.IsInf(p, 0) || math.IsInf(m, 0) {
			if out.Failure == "" {
				out.Failure = fmt.Sprintf("nonfinite slot %d", i)
			}
			continue
		}
		out.MinReal, out.MaxReal = min(out.MinReal, real(x)), max(out.MaxReal, real(x))
		out.MaxImag = max(out.MaxImag, math.Abs(imag(x)))
		out.WorstPrepared, out.WorstModel = max(out.WorstPrepared, p), max(out.WorstModel, m)
		if (max(p, m) > b247Gate || (chart && !(real(x) > -1 && real(x) < 1))) && out.Failure == "" {
			out.Failure = fmt.Sprintf("numerical gate failed in slot %d", i)
		}
	}
	return
}

type b249Draw struct {
	Index      int         `json:"draw"`
	Inputs     [3]b249Wire `json:"request"`
	Keys       []b249Key   `json:"evaluation_keys"`
	Residual   b249Wire    `json:"residual_frame"`
	Energy     b249Wire    `json:"energy_frame"`
	ReadRes    b249Stage   `json:"residual"`
	ReadEnergy b249Stage   `json:"energy"`
	Pass       bool        `json:"passed"`
}

type b249ModelReferences struct {
	Pairs []struct {
		Tokens [2]int      `json:"tokens"`
		Skip   [64]float64 `json:"skip"`
		Energy float64     `json:"model_energy"`
	} `json:"pairs"`
}

func b249Run(t *testing.T, p ckks.Parameters, draw int, plan b247Packing, fixture b219Fixture, norms b249ModelReferences) (out b249Draw) {
	t.Helper()
	out.Index = draw
	kgen := rlwe.NewKeyGenerator(p)
	sk := kgen.GenSecretKeyNew()
	bank, wires := b249Issue(t, p, kgen, sk)
	out.Keys = wires
	enc, codec := rlwe.NewEncryptor(p, sk), ckks.NewEncoder(p)
	var in [3]*rlwe.Ciphertext
	for j, name := range [3]string{"gain", "difference", "merged_mean_skip"} {
		pt := ckks.NewPlaintext(p, 1)
		if j == 2 {
			pt.Scale = p.NewScale(1 << 50)
		}
		packed := make([]complex128, b247Slots)
		for i := range packed {
			q, f, h := i%32, i/32%64, i/2048
			packed[i] = plan.columns[j][h+4*(f+64*q)]
		}
		checkSignedCKKSError(t, codec.Encode(packed, pt))
		x, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		in[j], out.Inputs[j] = b249TransferCipher(t, name, p, x, 1, pt.Scale)
	}
	res, energy := b249Evaluate(t, p, bank, in)
	for i, x := range in {
		if terminalAttentionWireRecord(t, out.Inputs[i].Name, x).SHA != out.Inputs[i].SHA256 {
			t.Fatal("B249 evaluator mutated a request frame")
		}
	}
	res, out.Residual = b249TransferCipher(t, "real_residual", p, res, 1, p.NewScale(1<<51))
	square := p.NewScale(1 << 51)
	energyScale := square.Mul(square).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
	energy, out.Energy = b249TransferCipher(t, "rms_energy_coordinate", p, energy, 0, energyScale)
	// This diagnostic is downstream of the complete native evaluator path.
	dec := rlwe.NewDecryptor(p, sk)
	preparedRes, modelRes, preparedEnergy, modelEnergy := make([]float64, b247Slots), make([]float64, b247Slots),
		make([]float64, b247Slots), make([]float64, b247Slots)
	for q, row := range fixture.Rows {
		norm := norms.Pairs[q]
		if row.Tokens != norm.Tokens || row.SkipTarget != norm.Skip {
			t.Fatal("B249 B170 and B219 model rosters differ")
		}
		var ss, ms float64
		for f := range 64 {
			a := math.Ldexp(float64(plan.words[64*q+f]), -46)
			b := row.Projection[f] + row.SkipTarget[f]
			ss, ms = ss+a*a, ms+b*b
			for h := range 4 {
				i := q + 32*(f+64*h)
				preparedRes[i], modelRes[i] = a, b
			}
		}
		// A positive, 64-term square sum has two rounded operations per term.
		// Allow a 256-epsilon relative envelope for recomputation and the archived model.
		model := ms/64 + successorEpsilon
		if !(math.Abs(model-norm.Energy) <= math.Ldexp(256*model, -52)) {
			t.Fatal("B249 reconstructed variance disagrees with the pinned B170 model reference")
		}
		for i := q; i < b247Slots; i += 32 {
			preparedEnergy[i] = (ss/64 + successorEpsilon - successorCenter) / successorRadius
			modelEnergy[i] = (norm.Energy - successorCenter) / successorRadius
		}
	}
	out.ReadRes = b249Read(t, codec, dec, res, preparedRes, modelRes, false)
	out.ReadEnergy = b249Read(t, codec, dec, energy, preparedEnergy, modelEnergy, true)
	out.Pass = out.ReadRes.Failure == "" && out.ReadEnergy.Failure == ""
	return
}

func TestBatch249CKKSRMSEnergy(t *testing.T) {
	path := os.Getenv("MOLLU_B249_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B249 accuracy receipt")
	}
	source := os.Getenv("MOLLU_B249_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B249 requires the frozen one-CPU run policy and source revision")
	}
	var fixture b219Fixture
	var norms b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B249_FIXTURE"), &fixture) != b219FixtureSHA || len(fixture.Rows) != 32 ||
		oddGapLoad(t, os.Getenv("MOLLU_B249_B170"), &norms) != successorSHA || len(norms.Pairs) != 32 {
		t.Fatal("B249 prepared or B170 input binding changed")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: []uint64{b249Q0, b249Q1}, P: []uint64{b249P}, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.MaxSlots() != b247Slots || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe ||
		!slices.Equal(p.Q(), []uint64{b249Q0, b249Q1}) || !slices.Equal(p.P(), []uint64{b249P}) {
		t.Fatal("B249 parameter binding changed")
	}
	plan := b247Pack(t, fixture.Rows)
	var draws []b249Draw
	for j := range 2 {
		d := b249Run(t, p, j, plan, fixture, norms)
		draws = append(draws, d)
		t.Logf("B249 draw %d residual %.8g, energy %.8g, pass %t", j, d.ReadRes.WorstModel, d.ReadEnergy.WorstModel, d.Pass)
		if !d.Pass {
			break
		}
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	passed := len(draws) == 2 && draws[1].Pass
	data, err := json.MarshalIndent(map[string]any{
		"schema": "mollu/batch-249/ckks-rms-energy/v1", "status": "complete", "timing_class": "accuracy_only",
		"source_revision": source, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "fixture_sha256": b219FixtureSHA,
		"b170_sha256": successorSHA, "clear_f46_sha256": b219Words(plan.words), "draws": draws, "passed": passed,
		"q": p.Q(), "p": p.P(), "ring_degree": p.N(), "slots": p.MaxSlots(), "public_key_bytes": 0,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
	}, "", "  ")
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, os.WriteFile(path, append(data, '\n'), 0o644))
	if !passed {
		t.Fatal("B249 frozen gate failed; see the retained accuracy receipt")
	}
}
