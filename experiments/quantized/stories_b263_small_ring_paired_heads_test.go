package quantized

import (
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

const b263Slots = 2048

type b263Profile struct {
	Name  string   `json:"name"`
	P     []uint64 `json:"p"`
	Radix int      `json:"digit_bits"`
}

var b263Profiles = []b263Profile{
	{"no_p_radix16", []uint64{}, 16},
	{"small_p_radix28", []uint64{65537}, 28},
	{"small_p_singleton", []uint64{274860982273}, 0},
}

func b263Poly(t *testing.T, p ckks.Parameters, poly ring.Poly, moduli []uint64) (word, tight int) {
	t.Helper()
	for i, limb := range poly.Coeffs {
		q := moduli[i]
		if len(limb) != p.N() {
			t.Fatal("B263 coefficient array has the wrong ring degree")
		}
		for _, coefficient := range limb {
			if coefficient >= q {
				t.Fatal("B263 wire contains a noncanonical residue")
			}
		}
		word += 8 * len(limb)
		tight += len(limb) * bits.Len64(q-1) / 8
	}
	return
}

func b263Metadata(t *testing.T, p ckks.Parameters, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) b254Meta {
	t.Helper()
	if ct.Degree() != 1 || ct.Level() != level || ct.N() != p.N() || ct.Slots() != p.MaxSlots() ||
		ct.LogDimensions != p.LogMaxDimensions() || !ct.Scale.Equal(scale) || ct.Scale.Mod != nil ||
		!ct.IsBatched || !ct.IsNTT || ct.IsMontgomery {
		t.Fatalf("B263 unexpected ciphertext metadata at level %d and scale %g", level, scale.Float64())
	}
	return b254Meta{p.N(), ct.Slots(), ct.Level(), ct.Degree(), ct.LogDimensions.Rows, ct.LogDimensions.Cols,
		ct.Scale.Value.Text('x', -1), ct.IsBatched, ct.IsNTT, ct.IsMontgomery}
}

func b263Transfer(t *testing.T, p ckks.Parameters, name string, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) (
	*rlwe.Ciphertext, b249Wire) {
	t.Helper()
	b263Metadata(t, p, ct, level, scale)
	var word, tight int
	for _, poly := range ct.Value {
		w, z := b263Poly(t, p, poly, p.Q())
		word, tight = word+w, tight+z
	}
	loaded := new(rlwe.Ciphertext)
	wire := b249WireFrame(t, name, ct, loaded, word, tight)
	b263Metadata(t, p, loaded, level, scale)
	return loaded, wire
}

func b263KeyFrame(t *testing.T, p ckks.Parameters, profile b263Profile, name string, g uint64, level, uses int,
	src, dst b249IO, a, b *rlwe.EvaluationKey) b249Key {
	t.Helper()
	pLevel := len(profile.P) - 1
	if !a.IsCompressed() || a.Seed == nil || a.LevelQ() != level || a.LevelP() != pLevel ||
		a.BaseTwoDecomposition != profile.Radix || len(a.Value) != level+1 {
		t.Fatal("B263 evaluation key changed its requested shape")
	}
	var word, tight, rows int
	for i, digits := range a.Value {
		want := 1
		if profile.Radix > 0 {
			want = (bits.Len64(p.Q()[i]-1) + profile.Radix - 1) / profile.Radix
		}
		if len(digits) != want {
			t.Fatalf("B263 RNS group %d has %d radix rows, want %d", i, len(digits), want)
		}
		for _, digit := range digits {
			if len(digit) != 1 || digit[0].LevelQ() != level || digit[0].LevelP() != pLevel {
				t.Fatal("B263 sealed digit must contain one body at the requested cap")
			}
			qw, qt := b263Poly(t, p, digit[0].Q, p.Q())
			pw, pt := b263Poly(t, p, digit[0].P, p.P())
			word, tight, rows = word+qw+pw, tight+qt+pt, rows+1
		}
	}
	wire := b249WireFrame(t, name, src, dst, word, tight)
	checkSignedCKKSError(t, b.Expand(p, nil))
	b.Seed = nil
	var expanded int
	for _, digits := range b.Value {
		for _, digit := range digits {
			if len(digit) != 2 {
				t.Fatal("B263 expanded row must provide body and mask")
			}
			for _, poly := range digit {
				if poly.LevelQ() != level || poly.LevelP() != pLevel {
					t.Fatal("B263 expanded row cap changed")
				}
				qw, _ := b263Poly(t, p, poly.Q, p.Q())
				pw, _ := b263Poly(t, p, poly.P, p.P())
				expanded += qw + pw
			}
		}
	}
	if b.IsCompressed() || expanded != 2*word {
		t.Fatal("B263 expanded storage differs from the digit count")
	}
	return b249Key{wire, g, level, pLevel, rows, uses, dst.BinarySize(), expanded}
}

func b263Issue(t *testing.T, p ckks.Parameters, profile b263Profile, keygen *rlwe.KeyGenerator, sk *rlwe.SecretKey) (
	*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	pLevel := len(profile.P) - 1
	params := func(level int) rlwe.EvaluationKeyParameters {
		return rlwe.EvaluationKeyParameters{LevelQ: &level, LevelP: &pLevel, BaseTwoDecomposition: &profile.Radix, Compressed: true}
	}
	r, rLoaded := keygen.GenRelinearizationKeyNew(sk, params(1)), new(rlwe.RelinearizationKey)
	wires := []b249Key{b263KeyFrame(t, p, profile, "relinearize", 0, 1, 2, r, rLoaded, &r.EvaluationKey, &rLoaded.EvaluationKey)}
	var rotations []*rlwe.GaloisKey
	issue := func(name string, level, uses int, g uint64) {
		k, loaded := keygen.GenGaloisKeyNew(g, sk, params(level)), new(rlwe.GaloisKey)
		wires = append(wires, b263KeyFrame(t, p, profile, name, g, level, uses, k, loaded, &k.EvaluationKey, &loaded.EvaluationKey))
		if loaded.GaloisElement != g {
			t.Fatal("B263 evaluation key changed its automorphism")
		}
		rotations = append(rotations, loaded)
	}
	issue("conjugate", 1, 1, p.GaloisElementForComplexConjugation())
	for _, shift := range []int{32, 64, 128, 512} {
		uses := 1
		if shift >= 128 {
			uses = 3
		}
		issue(fmt.Sprintf("rotate_%d", shift), 0, uses, p.GaloisElement(shift))
	}
	return rlwe.NewMemEvaluationKeySet(rLoaded, rotations...), wires
}

func b263Evaluate(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, inputs []*rlwe.Ciphertext) (res, energy *rlwe.Ciphertext) {
	t.Helper()
	x, err := ev.MulNew(inputs[0], inputs[1])
	checkSignedCKKSError(t, err)
	for i := 2; i < 8; i += 2 {
		term, err := ev.MulNew(inputs[i], inputs[i+1])
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Add(x, term, x))
	}
	if x.Degree() != 2 || x.Level() != 1 || !x.Scale.Equal(p.NewScale(1<<50)) {
		t.Fatal("B263 sharded sum must enter relinearization once at full level and product scale")
	}
	x, err = ev.RelinearizeNew(x)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(x, inputs[8], x))
	c, err := ev.ConjugateNew(x)
	checkSignedCKKSError(t, err)
	res, err = ev.AddNew(x, c)
	checkSignedCKKSError(t, err)
	res.Scale = res.Scale.Mul(p.NewScale(2))
	b263Metadata(t, p, res, 1, p.NewScale(1<<51))
	energy, err = ev.MulRelinNew(res, res)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(energy, energy))
	for _, composition := range b254Composed {
		b254Step(t, ev, energy, composition)
	}
	energy.Scale = energy.Scale.Mul(p.NewScale(64 * successorRadius))
	checkSignedCKKSError(t, ev.Add(energy, (successorEpsilon-successorCenter)/successorRadius, energy))
	return
}

func b263Read(t *testing.T, encoder *ckks.Encoder, dec *rlwe.Decryptor, ct *rlwe.Ciphertext,
	prepared, model []float64, energy bool) (out b249Stage) {
	t.Helper()
	values := make([]complex128, ct.Slots())
	checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(ct), values))
	out.Level, out.LogScale, out.Slots = ct.Level(), ct.Scale.Log2(), len(values)
	out.Words = make([]byte, 0, 16*len(values))
	out.MinReal, out.MaxReal = math.MaxFloat64, -math.MaxFloat64
	for i, z := range values {
		out.Words = binary.LittleEndian.AppendUint64(out.Words, math.Float64bits(real(z)))
		out.Words = binary.LittleEndian.AppendUint64(out.Words, math.Float64bits(imag(z)))
		a, b := cmplx.Abs(z-complex(prepared[i], 0)), cmplx.Abs(z-complex(model[i], 0))
		if math.IsNaN(a) || math.IsInf(a, 0) || math.IsNaN(b) || math.IsInf(b, 0) {
			if out.Failure == "" {
				out.Failure = fmt.Sprintf("nonfinite output at slot %d", i)
			}
			continue
		}
		out.MinReal, out.MaxReal = min(out.MinReal, real(z)), max(out.MaxReal, real(z))
		out.MaxImag = max(out.MaxImag, math.Abs(imag(z)))
		out.WorstPrepared, out.WorstModel = max(out.WorstPrepared, a), max(out.WorstModel, b)
		if (max(a, b) > b247Gate || (energy && !(real(z) > -1 && real(z) < 1))) && out.Failure == "" {
			out.Failure = fmt.Sprintf("complex accuracy or real energy chart at slot %d", i)
		}
	}
	return
}

type b263Draw struct {
	Index      int        `json:"draw"`
	Checkpoint string     `json:"last_checkpoint"`
	Inputs     []b249Wire `json:"request"`
	Keys       []b249Key  `json:"evaluation_keys"`
	Access     *b254Trace `json:"key_access"`
	Residual   b254State  `json:"residual"`
	Energy     b254State  `json:"energy"`
	Passed     bool       `json:"passed"`
}

func b263Run(t *testing.T, p ckks.Parameters, profile b263Profile, plan b247Packing,
	resRef, energyRef [2][]float64, d *b263Draw) {
	t.Helper()
	d.Checkpoint = "issuance"
	keygen := rlwe.NewKeyGenerator(p)
	sk := keygen.GenSecretKeyNew()
	bank, keys := b263Issue(t, p, profile, keygen, sk)
	d.Keys = keys
	codec, enc, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	var inputs []*rlwe.Ciphertext
	for j := range 9 {
		panel, column, name := j/2, j%2, fmt.Sprintf("head_pair_%d_operand_%d", j/2, j%2)
		pt := ckks.NewPlaintext(p, 1)
		if j == 8 {
			panel, column, name = 0, 2, "merged_mean_skip"
			pt.Scale = p.NewScale(1 << 50)
		}
		packed := make([]complex128, b263Slots)
		for i := range packed {
			q, feature := i%32, i/32
			packed[i] = plan.columns[column][panel+4*(feature+64*q)]
		}
		checkSignedCKKSError(t, codec.Encode(packed, pt))
		ct, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		loaded, frame := b263Transfer(t, p, name, ct, 1, pt.Scale)
		inputs, d.Inputs = append(inputs, loaded), append(d.Inputs, frame)
	}
	d.Checkpoint = "server"
	d.Access = b254NewTrace(bank)
	res, energy := b263Evaluate(t, p, ckks.NewEvaluator(p, d.Access), inputs)
	for i, ct := range inputs {
		after := terminalAttentionWireRecord(t, d.Inputs[i].Name, ct)
		if after.SHA != d.Inputs[i].SHA256 || after.Bytes != int64(d.Inputs[i].Bytes) {
			t.Fatal("B263 evaluator mutated an encrypted input")
		}
	}
	wanted := []uint64{p.GaloisElementForComplexConjugation()}
	for _, step := range b254Composed {
		for _, shift := range step {
			wanted = append(wanted, p.GaloisElement(shift))
		}
	}
	if d.Access.Relin != 2 || !slices.Equal(d.Access.Galois, wanted) {
		t.Fatal("B263 native key access differs from the declared schedule")
	}
	d.Checkpoint = "replies"
	rScale := p.NewScale(1 << 51)
	eScale := rScale.Mul(rScale).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
	d.Residual.Meta = b263Metadata(t, p, res, 1, rScale)
	d.Energy.Meta = b263Metadata(t, p, energy, 0, eScale)
	res, d.Residual.Frame = b263Transfer(t, p, "real_residual", res, 1, rScale)
	energy, d.Energy.Frame = b263Transfer(t, p, "rms_energy_coordinate", energy, 0, eScale)
	d.Residual.Read = b263Read(t, codec, dec, res, resRef[0], resRef[1], false)
	d.Energy.Read = b263Read(t, codec, dec, energy, energyRef[0], energyRef[1], true)
	if d.Residual.Read.Failure != "" || d.Energy.Read.Failure != "" {
		t.Fatalf("B263 residual gate %q, energy gate %q", d.Residual.Read.Failure, d.Energy.Read.Failure)
	}
	d.Checkpoint, d.Passed = "complete", true
}

func TestBatch263SmallRingPairedHeads(t *testing.T) {
	path := os.Getenv("MOLLU_B263_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B263 accuracy receipt")
	}
	source := os.Getenv("MOLLU_B263_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B263 requires a pinned source and the one-CPU correctness policy")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	q := []uint64{b249Q0, b249Q1}
	draws := make(map[string][]*b263Draw)
	report := map[string]any{"schema": "mollu/batch-263/paired-head-rms/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": source, "binary_sha256": complexPanelFileHash(t, executable), "draws": draws, "passed_all_profiles": false,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"driver_sha256": complexPanelFileHash(t, "stories_b263_small_ring_paired_heads_test.go"),
		"q":             q, "profiles": b263Profiles, "ring_degree": 4096, "slots": b263Slots, "public_key_bytes": 0}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B263_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, os.Getenv("MOLLU_B263_B170"), &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B263 prepared and original model fixture binding changed")
	}
	plan := b247Pack(t, f.Rows)
	res, energy := b254References(t, plan, f, norm)
	report["fixture_sha256"], report["b170_sha256"], report["clear_f46_sha256"] = b219FixtureSHA, successorSHA, b219Words(plan.words)
	for _, profile := range b263Profiles {
		t.Run(profile.Name, func(t *testing.T) {
			p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 12, Q: q, P: profile.P, LogDefaultScale: 25})
			checkSignedCKKSError(t, err)
			if p.N() != 4096 || p.MaxSlots() != b263Slots || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs ||
				p.Xe() != rlwe.DefaultXe || !slices.Equal(p.Q(), q) || !slices.Equal(p.P(), profile.P) {
				t.Fatal("B263 realized parameter binding changed")
			}
			for j := range 2 {
				d := &b263Draw{Index: j}
				draws[profile.Name] = append(draws[profile.Name], d)
				b263Run(t, p, profile, plan, res, energy, d)
				t.Logf("B263 model residual %.8g and energy %.8g", d.Residual.Read.WorstModel, d.Energy.Read.WorstModel)
			}
		})
	}
	report["status"], report["passed_all_profiles"] = "complete", !t.Failed()
}
