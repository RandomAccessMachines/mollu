package quantized

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b264Slots = 4096

var b264FeatureUnits = [][]int{{1}, {2}, {4}, {4, 4}, {16}, {16, 16}}

func b264Issue(t *testing.T, p ckks.Parameters, kgen *rlwe.KeyGenerator, sk *rlwe.SecretKey) (*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	profile := b263Profile{Name: "matched_one_p", P: []uint64{b249P}}
	zero, one := 0, 1
	params := func(level int) rlwe.EvaluationKeyParameters {
		return rlwe.EvaluationKeyParameters{LevelQ: &level, LevelP: &zero, Compressed: true}
	}
	r, rLoaded := kgen.GenRelinearizationKeyNew(sk, params(one)), new(rlwe.RelinearizationKey)
	wires := []b249Key{b263KeyFrame(t, p, profile, "relinearize", 0, 1, 0, r, rLoaded, &r.EvaluationKey, &rLoaded.EvaluationKey)}
	var rotations []*rlwe.GaloisKey
	issue := func(name string, level int, g uint64) {
		k, loaded := kgen.GenGaloisKeyNew(g, sk, params(level)), new(rlwe.GaloisKey)
		wires = append(wires, b263KeyFrame(t, p, profile, name, g, level, 0, k, loaded, &k.EvaluationKey, &loaded.EvaluationKey))
		if loaded.GaloisElement != g {
			t.Fatal("B264 union key has the wrong automorphism")
		}
		rotations = append(rotations, loaded)
	}
	issue("conjugate", one, p.GaloisElementForComplexConjugation())
	for _, shift := range []int{1024, 2048} {
		issue(fmt.Sprintf("rotate_%d", shift), one, p.GaloisElement(shift))
	}
	for _, shift := range []int{16, 32, 64, 128, 256, 512} {
		issue(fmt.Sprintf("rotate_%d", shift), zero, p.GaloisElement(shift))
	}
	return rlwe.NewMemEvaluationKeySet(rLoaded, rotations...), wires
}

type b264Arm struct {
	Request   []b249Wire  `json:"request"`
	Access    *b254Trace  `json:"key_access"`
	Residual  b254State   `json:"residual"`
	Energy    b254State   `json:"energy"`
	ReadyReal []b254State `json:"separate_ready_real_diagnostic,omitempty"`
	Pass      bool        `json:"passed"`
}

type b264Draw struct {
	Index           int               `json:"draw"`
	Phase           string            `json:"last_checkpoint"`
	Order           [2]string         `json:"order"`
	Keys            []b249Key         `json:"shared_union_keys"`
	Expanded        map[string]string `json:"expanded_bank_sha256"`
	MonomialSquared float64           `json:"monomial_square_max_minus_i_error"`
	CoeffMatch      bool              `json:"monomial_coefficient_oracle_match"`
	Cuts            b264Arm           `json:"two_cut_duet_control"`
	Shards          b264Arm           `json:"paired_shards"`
}

func b264PrepareMonomial(p ckks.Parameters) ring.Poly {
	rq := p.RingQ()
	mono := rq.NewMonomialXi(3 * p.N() / 4)
	rq.NTT(mono, mono)
	rq.MForm(mono, mono)
	return mono
}

func b264CheckMonomialSign(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, mono ring.Poly) float64 {
	t.Helper()
	rq := p.RingQ()
	square := ckks.NewPlaintext(p, 1)
	square.Scale = p.NewScale(1)
	rq.MulCoeffsMontgomery(mono, mono, square.Value)
	rq.IMForm(square.Value, square.Value)
	values := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, codec.Decode(square, values))
	var worst float64
	for _, z := range values {
		e := cmplx.Abs(z + 1i)
		if math.IsNaN(e) || math.IsInf(e, 0) || e > 1e-13 {
			t.Fatal("B264 native signed monomial square does not decode to -i")
		}
		worst = max(worst, e)
	}
	return worst
}

func b264MulMonomial(p ckks.Parameters, mono ring.Poly, ct *rlwe.Ciphertext) *rlwe.Ciphertext {
	rq := p.RingQ().AtLevel(ct.Level())
	product := ckks.NewCiphertext(p, 1, ct.Level())
	*product.MetaData = *ct.MetaData
	for j := range ct.Value {
		rq.MulCoeffsMontgomery(mono, ct.Value[j], product.Value[j])
	}
	return product
}

func b264CheckMonomialCoefficients(t *testing.T, p ckks.Parameters, mono ring.Poly, ct *rlwe.Ciphertext) {
	t.Helper()
	rq := p.RingQ().AtLevel(ct.Level())
	ntt := b264MulMonomial(p, mono, ct)
	coeff, shifted := rq.NewPoly(), rq.NewPoly()
	for j := range ct.Value {
		rq.INTT(ct.Value[j], coeff)
		rq.MultByMonomial(coeff, 3*p.N()/4, shifted)
		rq.NTT(shifted, shifted)
		for limb := range shifted.Coeffs {
			if !slices.Equal(ntt.Value[j].Coeffs[limb], shifted.Coeffs[limb]) {
				t.Fatalf("B264 NTT monomial disagrees with exact coefficient shift at %d/%d", j, limb)
			}
		}
	}
}

func b264Layout(plan b247Packing, shards bool) (prepared [5][]complex128) {
	for j := range prepared {
		prepared[j] = make([]complex128, b264Slots)
		for i := range prepared[j] {
			if shards {
				q, f, h := i%32, i/32%64, i/2048
				if j == 4 {
					prepared[j][i] = plan.columns[2][h+4*(f+64*q)]
				} else {
					prepared[j][i] = plan.columns[j%2][(h+2*(j/2))+4*(f+64*q)]
				}
			} else {
				q, f, h := i%16, i/16%64, i/1024
				if j == 4 {
					a, b := plan.columns[2][h+4*(f+64*q)], plan.columns[2][h+4*(f+64*(q+16))]
					prepared[j][i] = complex(real(a), real(b))
				} else {
					prepared[j][i] = plan.columns[j%2][h+4*(f+64*(q+16*(j/2)))]
				}
			}
		}
	}
	return
}

func b264Encode(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, prepared [5][]complex128) (inputs [5]*rlwe.Plaintext) {
	t.Helper()
	for j, values := range prepared {
		pt := ckks.NewPlaintext(p, 1)
		if j == 4 {
			pt.Scale = p.NewScale(1 << 50)
		}
		checkSignedCKKSError(t, codec.Encode(values, pt))
		inputs[j] = pt
	}
	return
}

func b264Encrypt(t *testing.T, enc *rlwe.Encryptor, inputs [5]*rlwe.Plaintext) (encrypted [5]*rlwe.Ciphertext) {
	t.Helper()
	for j, pt := range inputs {
		ct, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		encrypted[j] = ct
	}
	return
}

func b264Inputs(t *testing.T, p ckks.Parameters, encrypted [5]*rlwe.Ciphertext) (inputs [5]*rlwe.Ciphertext, frames []b249Wire) {
	t.Helper()
	for j, ct := range encrypted {
		loaded, frame := b263Transfer(t, p, fmt.Sprintf("request_%d", j), ct, 1, ct.Scale)
		inputs[j], frames = loaded, append(frames, frame)
	}
	return
}

func b264Real(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	conj, err := ev.ConjugateNew(in)
	checkSignedCKKSError(t, err)
	res, err := ev.AddNew(in, conj)
	checkSignedCKKSError(t, err)
	res.Scale = res.Scale.Mul(p.NewScale(2))
	return res
}

func b264Energy(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, a, b *rlwe.Ciphertext, stride int, paired bool) *rlwe.Ciphertext {
	t.Helper()
	energy, err := ev.MulRelinNew(a, b)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(energy, energy))
	for _, composition := range b264FeatureUnits {
		rotated := energy
		for _, s := range composition {
			rotated, err = ev.RotateNew(rotated, s*stride)
			checkSignedCKKSError(t, err)
		}
		checkSignedCKKSError(t, ev.Add(energy, rotated, energy))
	}
	energy.Scale = energy.Scale.Mul(p.NewScale(64 * successorRadius))
	c := (successorEpsilon - successorCenter) / successorRadius
	if paired {
		checkSignedCKKSError(t, ev.Add(energy, complex(c, c), energy))
	} else {
		checkSignedCKKSError(t, ev.Add(energy, c, energy))
	}
	return energy
}

func b264Shards(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, in [5]*rlwe.Ciphertext) (res, energy *rlwe.Ciphertext) {
	t.Helper()
	a, err := ev.MulNew(in[0], in[1])
	checkSignedCKKSError(t, err)
	b, err := ev.MulNew(in[2], in[3])
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(a, b, a))
	x, err := ev.RelinearizeNew(a)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(x, in[4], x))
	b249Fold(t, ev, x, []int{2048})
	res = b264Real(t, p, ev, x)
	return res, b264Energy(t, p, ev, res, res, 32, false)
}

func b264CutResiduals(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, in [5]*rlwe.Ciphertext) (realCuts [2]*rlwe.Ciphertext) {
	t.Helper()
	otherOffset, err := ev.MulNew(in[4], -1i)
	checkSignedCKKSError(t, err)
	for j, offset := range [2]*rlwe.Ciphertext{in[4], otherOffset} {
		x, err := ev.MulRelinNew(in[2*j], in[2*j+1])
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Add(x, offset, x))
		b249Fold(t, ev, x, []int{1024, 2048})
		realCuts[j] = b264Real(t, p, ev, x)
	}
	return
}

func b264CompactCuts(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, mono ring.Poly,
	realCuts [2]*rlwe.Ciphertext) (res, energy *rlwe.Ciphertext) {
	t.Helper()
	iB, err := ev.MulNew(realCuts[1], 1i)
	checkSignedCKKSError(t, err)
	res, err = ev.AddNew(realCuts[0], iB)
	checkSignedCKKSError(t, err)
	mB := b264MulMonomial(p, mono, realCuts[1])
	plus, err := ev.AddNew(realCuts[0], mB)
	checkSignedCKKSError(t, err)
	minus, err := ev.SubNew(realCuts[0], mB)
	checkSignedCKKSError(t, err)
	return res, b264Energy(t, p, ev, plus, minus, 16, true)
}

func b264Read(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, name string,
	refs [2][]float64, stride, start, level int, paired bool) (out b254State) {
	t.Helper()
	scale := p.NewScale(1 << 51)
	if level == 0 {
		scale = scale.Mul(scale).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
	}
	out.Meta = b263Metadata(t, p, ct, level, scale)
	loaded, frame := b263Transfer(t, p, name, ct, level, scale)
	out.Frame = frame
	values := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(loaded), values))
	s := &out.Read
	s.Level, s.LogScale, s.Slots = level, loaded.Scale.Log2(), len(values)
	s.MinReal, s.MaxReal = math.MaxFloat64, -math.MaxFloat64
	for i, z := range values {
		s.Words = binary.LittleEndian.AppendUint64(s.Words, math.Float64bits(real(z)))
		s.Words = binary.LittleEndian.AppendUint64(s.Words, math.Float64bits(imag(z)))
		q, f := start+i%stride, i/stride%64
		j := q + 32*f
		want := func(ref []float64) complex128 {
			if paired {
				return complex(ref[j], ref[j+16])
			}
			return complex(ref[j], 0)
		}
		a, b := cmplx.Abs(z-want(refs[0])), cmplx.Abs(z-want(refs[1]))
		if math.IsNaN(a) || math.IsInf(a, 0) || math.IsNaN(b) || math.IsInf(b, 0) {
			if s.Failure == "" {
				s.Failure = fmt.Sprintf("nonfinite output at slot %d", i)
			}
			continue
		}
		s.MinReal, s.MaxReal = min(s.MinReal, real(z)), max(s.MaxReal, real(z))
		s.MaxImag = max(s.MaxImag, math.Abs(imag(z)))
		s.WorstPrepared, s.WorstModel = max(s.WorstPrepared, a), max(s.WorstModel, b)
		if (max(a, b) > b247Gate || (level == 0 && (!(real(z) > -1 && real(z) < 1) || (paired && !(imag(z) > -1 && imag(z) < 1))))) && s.Failure == "" {
			s.Failure = fmt.Sprintf("complex accuracy or energy channel at slot %d", i)
		}
	}
	return
}

func b264Access(t *testing.T, p ckks.Parameters, shots *b254Trace, shards bool) {
	t.Helper()
	stride, relin := 16, 3
	conj := p.GaloisElementForComplexConjugation()
	low, high := p.GaloisElement(1024), p.GaloisElement(2048)
	want := []uint64{low, high, conj, low, high, conj}
	if shards {
		stride, relin, want = 32, 2, []uint64{high, conj}
	}
	for _, step := range b264FeatureUnits {
		for _, unit := range step {
			want = append(want, p.GaloisElement(unit*stride))
		}
	}
	if !slices.Equal(shots.Galois, want) || shots.Relin != relin {
		t.Fatalf("B264 unexpected actual key access %v / %d", shots.Galois, shots.Relin)
	}
}

func b264Run(t *testing.T, p ckks.Parameters, plan b247Packing, residual, energies [2][]float64, draw *b264Draw) {
	t.Helper()
	draw.Phase = "shared_union_issuance"
	kgen := rlwe.NewKeyGenerator(p)
	sk := kgen.GenSecretKeyNew()
	bank, keys := b264Issue(t, p, kgen, sk)
	draw.Keys = keys
	draw.Expanded = b254KeyFingerprints(t, bank, keys)
	codec, enc, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	mono := b264PrepareMonomial(p)
	draw.MonomialSquared = b264CheckMonomialSign(t, p, codec, mono)
	draw.Order = [2]string{"two_cut_duet_control", "paired_shards"}
	if draw.Index == 1 {
		draw.Order[0], draw.Order[1] = draw.Order[1], draw.Order[0]
	}
	for _, arm := range draw.Order {
		draw.Phase = arm
		shards := arm == "paired_shards"
		out := &draw.Cuts
		if shards {
			out = &draw.Shards
		}
		prepared := b264Layout(plan, shards)
		inputs, request := b264Inputs(t, p, b264Encrypt(t, enc, b264Encode(t, p, codec, prepared)))
		out.Request, out.Access = request, b254NewTrace(bank)
		ev := ckks.NewEvaluator(p, out.Access)
		var res, energy *rlwe.Ciphertext
		stride := 32
		if shards {
			res, energy = b264Shards(t, p, ev, inputs)
		} else {
			stride = 16
			cutRes := b264CutResiduals(t, p, ev, inputs)
			res, energy = b264CompactCuts(t, p, ev, mono, cutRes)
			b264CheckMonomialCoefficients(t, p, mono, cutRes[1])
			draw.CoeffMatch = true
			diagnostic := ckks.NewEvaluator(p, bank)
			for i, x := range cutRes {
				e := b264Energy(t, p, diagnostic, x, x, 16, false)
				out.ReadyReal = append(out.ReadyReal,
					b264Read(t, p, codec, dec, x, fmt.Sprintf("ready_residual_%d", i), residual, 16, i*16, 1, false),
					b264Read(t, p, codec, dec, e, fmt.Sprintf("ready_energy_%d", i), energies, 16, i*16, 0, false))
			}
		}
		b264Access(t, p, out.Access, shards)
		for i, ct := range inputs {
			if terminalAttentionWireRecord(t, request[i].Name, ct).SHA != request[i].SHA256 {
				t.Fatal("B264 changed a serialized request")
			}
		}
		out.Residual = b264Read(t, p, codec, dec, res, "residual", residual, stride, 0, 1, !shards)
		out.Energy = b264Read(t, p, codec, dec, energy, "energy", energies, stride, 0, 0, !shards)
		for _, state := range append([]b254State{out.Residual, out.Energy}, out.ReadyReal...) {
			if state.Read.Failure != "" {
				t.Fatal(state.Frame.Name, state.Read.Failure)
			}
		}
		out.Pass = true
	}
	for k, digest := range b254KeyFingerprints(t, bank, keys) {
		if digest != draw.Expanded[k] {
			t.Fatal("B264 shared union bank was mutated")
		}
	}
	draw.Phase = "complete"
}

func TestBatch264PairedChunkControl(t *testing.T) {
	path := os.Getenv("MOLLU_B264_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B264 matched correctness receipt")
	}
	source := os.Getenv("MOLLU_B264_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B264 requires pinned source and one-CPU correctness policy")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{b249Q0, b249Q1}, []uint64{b249P}
	var draws []*b264Draw
	report := map[string]any{"schema": "mollu/batch-264/matched-paired-chunks/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": source, "binary_sha256": complexPanelFileHash(t, executable), "draws": &draws, "passed": false,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"driver_sha256": complexPanelFileHash(t, "stories_b264_paired_chunk_test.go"),
		"q":             q, "p": basis, "ring_degree": 8192, "slots": b264Slots, "public_key_bytes": 0}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B264_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, os.Getenv("MOLLU_B264_B170"), &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B264 incorrect public fixture")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.MaxSlots() != b264Slots || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs ||
		p.Xe() != rlwe.DefaultXe || !slices.Equal(p.Q(), q) || !slices.Equal(p.P(), basis) {
		t.Fatal("B264 realized parameters changed")
	}
	plan := b247Pack(t, f.Rows)
	residual, energy := b254References(t, plan, f, norm)
	report["fixture_sha256"], report["b170_sha256"], report["clear_f46_sha256"] = b219FixtureSHA, successorSHA, b219Words(plan.words)
	for j := range 2 {
		draw := &b264Draw{Index: j}
		draws = append(draws, draw)
		b264Run(t, p, plan, residual, energy, draw)
		t.Logf("B264 draw %d shards residual/energy %g/%g, control residual/energy %g/%g", j,
			draw.Shards.Residual.Read.WorstModel, draw.Shards.Energy.Read.WorstModel,
			draw.Cuts.Residual.Read.WorstModel, draw.Cuts.Energy.Read.WorstModel)
	}
	report["status"], report["passed"] = "complete", true
}
