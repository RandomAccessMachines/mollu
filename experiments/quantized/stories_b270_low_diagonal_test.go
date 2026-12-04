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

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b270SpecSHA = "403fea6605190f5c1d979a100aabeaaeca6fe859f3b979456e439389ae62f112"

type b270Chart struct {
	Frame          b249Wire `json:"frame"`
	Metadata       b254Meta `json:"metadata"`
	Phase          []byte   `json:"centered_coefficients_le"`
	PreparedError  float64  `json:"maximum_prepared_error"`
	ModelError     float64  `json:"maximum_model_error"`
	OffSupportMax  float64  `json:"maximum_off_support_error"`
	OffSupportL1   float64  `json:"off_support_l1"`
	MinimumChart   float64  `json:"minimum_chart"`
	MaximumChart   float64  `json:"maximum_chart"`
	StrictTag      string   `json:"strict_tag_input_scale_hex,omitempty"`
	StrictScale    string   `json:"strict_tag_output_scale_hex,omitempty"`
	StrictWords    int      `json:"strict_tag_verified_ntt_words,omitempty"`
	StrictPhaseMax uint64   `json:"strict_tag_centered_phase_peak,omitempty"`
	StrictError    string   `json:"strict_tag_failure,omitempty"`
}

type b270Arm struct {
	Arm            string     `json:"arm"`
	Request        []b249Wire `json:"request"`
	InputScales    []string   `json:"input_scale_hex"`
	Residual       b254State  `json:"residual"`
	SampledKeys    []b249Key  `json:"new_keys"`
	NeededElements []uint64   `json:"new_required_galois_elements"`
	MatrixBytes    int        `json:"matrix_coefficient_bytes"`
	Chart          *b270Chart `json:"chart,omitempty"`
	FirstFailure   string     `json:"first_failure,omitempty"`
	Qualified      bool       `json:"qualified"`
}

func b270Input(t *testing.T, p ckks.Parameters, enc *rlwe.Encryptor, codec *ckks.Encoder,
	prepared [5][]complex128, level int, logScales [5]int, arm *b270Arm) (inputs [5]*rlwe.Ciphertext) {
	t.Helper()
	for i, vector := range prepared {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = p.NewScale(uint64(1) << logScales[i])
		checkSignedCKKSError(t, codec.Encode(vector, pt))
		ct, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		loaded, frame := b263Transfer(t, p, fmt.Sprintf("request_%d", i), ct, level, pt.Scale)
		inputs[i] = loaded
		arm.Request = append(arm.Request, frame)
		arm.InputScales = append(arm.InputScales, loaded.Scale.Value.Text('x', -1))
	}
	return
}

func b270Residual(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, in [5]*rlwe.Ciphertext, paired bool) *rlwe.Ciphertext {
	t.Helper()
	if !paired {
		a, err := ev.MulNew(in[0], in[1])
		checkSignedCKKSError(t, err)
		b, err := ev.MulNew(in[2], in[3])
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Add(a, b, a))
		x, err := ev.RelinearizeNew(a)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Add(x, in[4], x))
		b249Fold(t, ev, x, []int{2048})
		return b264Real(t, p, ev, x)
	}
	u, err := ev.MulRelinNew(in[0], in[1])
	checkSignedCKKSError(t, err)
	v, err := ev.MulRelinNew(in[2], in[3])
	checkSignedCKKSError(t, err)
	iv, err := ev.MulNew(v, 1i)
	checkSignedCKKSError(t, err)
	z, err := ev.AddNew(u, iv)
	checkSignedCKKSError(t, err)
	neg, err := ev.SubNew(u, iv)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Conjugate(neg, neg))
	checkSignedCKKSError(t, ev.Add(z, neg, z))
	checkSignedCKKSError(t, ev.Add(z, in[4], z))
	checkSignedCKKSError(t, ev.Add(z, in[4], z))
	b249Fold(t, ev, z, []int{1024, 2048})
	z.Scale = z.Scale.Mul(p.NewScale(2))
	return z
}

func b270Square(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, res *rlwe.Ciphertext, scale rlwe.Scale, paired bool) *rlwe.Ciphertext {
	t.Helper()
	a, b := res, res
	constant := complex(successorEpsilon-successorCenter, 0)
	if paired {
		conj, err := ev.ConjugateNew(res)
		checkSignedCKKSError(t, err)
		plus, err := ev.AddNew(res, conj)
		checkSignedCKKSError(t, err)
		minus, err := ev.SubNew(res, conj)
		checkSignedCKKSError(t, err)
		rq := p.RingQ()
		monomial := rq.NewMonomialXi(p.N() / 4)
		rq.NTT(monomial, monomial)
		rq.MForm(monomial, monomial)
		shifted := b264MulMonomial(p, monomial, minus)
		a, err = ev.AddNew(plus, shifted)
		checkSignedCKKSError(t, err)
		b, err = ev.SubNew(plus, shifted)
		checkSignedCKKSError(t, err)
		a.Scale = a.Scale.Mul(p.NewScale(2))
		b.Scale = b.Scale.Mul(p.NewScale(2))
		constant = complex(real(constant), real(constant))
	}
	energy, err := ev.MulRelinNew(a, b)
	checkSignedCKKSError(t, err)
	b263Metadata(t, p, energy, 1, scale.Mul(scale))
	checkSignedCKKSError(t, ev.Add(energy, constant, energy))
	return energy
}

func b270Matrix(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, stride int) (matrix lintrans.LinearTransformation, nbytes int) {
	t.Helper()
	const slots = 4096
	rows := [16]int{1}
	for k := 1; k < len(rows); k++ {
		rows[k] = (rows[k-1] * 5) % 64
	}
	diags := lintrans.Diagonals[complex128]{}
	for off := 0; off < stride; off++ {
		values := make([]complex128, slots)
		for j := range values {
			exponent := (rows[j%16] * ((j + off) % stride)) % 64
			values[j] = cmplx.Rect(1, math.Pi*float64(exponent)/32)
		}
		diags[off] = values
	}
	matrix = lintrans.NewTransformation(p, lintrans.Parameters{
		DiagonalsIndexList: diags.DiagonalsIndexList(), LevelQ: 1, LevelP: 0, Scale: p.NewScale(1 << 19),
		LogDimensions: p.LogMaxDimensions(), LogBabyStepGiantStepRatio: 0,
	})
	checkSignedCKKSError(t, lintrans.Encode(codec, diags, matrix))
	if matrix.N1 != 4 || len(matrix.Vec) != stride {
		t.Fatal("B270 native diagonal factorization changed")
	}
	for _, polynomial := range matrix.Vec {
		qw, _ := b263Poly(t, p, polynomial.Q, p.Q())
		pw, _ := b263Poly(t, p, polynomial.P, p.P())
		nbytes += qw + pw
	}
	return
}

func b270MatrixBank(t *testing.T, p ckks.Parameters, bank *rlwe.MemEvaluationKeySet, kgen *rlwe.KeyGenerator,
	sk *rlwe.SecretKey, matrix lintrans.LinearTransformation, arm *b270Arm) *rlwe.MemEvaluationKeySet {
	t.Helper()
	compatible := rlwe.NewMemEvaluationKeySet(bank.RelinearizationKey)
	for g, k := range bank.GaloisKeys {
		compatible.GaloisKeys[g] = k
	}
	levelQ, levelP := 1, 0
	kp := rlwe.EvaluationKeyParameters{LevelQ: &levelQ, LevelP: &levelP, Compressed: true}
	profile := b263Profile{Name: "b270_native_one_p", P: p.P()}
	needed := matrix.GaloisElements(p)
	slices.Sort(needed)
	for _, g := range needed {
		if g == 1 {
			continue
		}
		arm.NeededElements = append(arm.NeededElements, g)
		if reused := bank.GaloisKeys[g]; reused != nil && reused.LevelQ() >= levelQ {
			continue
		}
		key, loaded := kgen.GenGaloisKeyNew(g, sk, kp), new(rlwe.GaloisKey)
		wire := b263KeyFrame(t, p, profile, fmt.Sprintf("diagonal_q1_%d", g), g, levelQ, 0, key, loaded,
			&key.EvaluationKey, &loaded.EvaluationKey)
		arm.SampledKeys = append(arm.SampledKeys, wire)
		compatible.GaloisKeys[g] = loaded
	}
	return compatible
}

func b270Phase(t *testing.T, p ckks.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []uint64 {
	t.Helper()
	pt := dec.DecryptNew(ct)
	if !pt.IsNTT || pt.IsMontgomery || pt.Level() != 0 {
		t.Fatal("B270 phase representation changed")
	}
	rq := p.RingQ().AtLevel(0)
	coeff := rq.NewPoly()
	rq.INTT(pt.Value, coeff)
	return coeff.Coeffs[0]
}

func b270Centered(value, q uint64) int64 {
	if value > q/2 {
		return int64(value) - int64(q)
	}
	return int64(value)
}

func b270Analyze(t *testing.T, p ckks.Parameters, dec *rlwe.Decryptor, ev *ckks.Evaluator, energy *rlwe.Ciphertext,
	want rlwe.Scale, ref [2][]float64, paired bool, arm *b270Arm) {
	t.Helper()
	chart := &b270Chart{MinimumChart: math.MaxFloat64, MaximumChart: -math.MaxFloat64}
	arm.Chart = chart
	chart.Metadata = b263Metadata(t, p, energy, 0, want)
	energy, chart.Frame = b263Transfer(t, p, "coefficient_energy", energy, 0, want)
	q := p.Q()[0]
	phase := b270Phase(t, p, dec, energy)
	values := make([]float64, 32)
	for i, word := range phase {
		centered := b270Centered(word, q)
		chart.Phase = binary.LittleEndian.AppendUint64(chart.Phase, uint64(centered))
		x := float64(centered) / want.Float64()
		if i%256 != 0 {
			chart.OffSupportMax = max(chart.OffSupportMax, math.Abs(x))
			chart.OffSupportL1 += math.Abs(x)
			continue
		}
		j := i / 256
		values[j] = x
		chart.MinimumChart = min(chart.MinimumChart, x)
		chart.MaximumChart = max(chart.MaximumChart, x)
	}
	stride := 32
	if paired {
		stride = 16
	}
	for j := 0; j < stride; j++ {
		for k, target := range ref {
			error := math.Abs(values[j] - target[j])
			if paired {
				error = math.Hypot(error, values[j+16]-target[j+16])
			}
			if k == 0 {
				chart.PreparedError = max(chart.PreparedError, error)
			} else {
				chart.ModelError = max(chart.ModelError, error)
			}
		}
	}
	if !(chart.PreparedError <= b247Gate && chart.ModelError <= b247Gate && chart.OffSupportMax <= b247Gate &&
		chart.MinimumChart > -1 && chart.MaximumChart < 1) {
		arm.FirstFailure = "coefficient_chart"
		return
	}
	clone := energy.CopyNew()
	clone.Scale = p.NewScale(uint64(1) << 51)
	clone.LogDimensions = ring.Dimensions{Cols: 4}
	chart.StrictTag = clone.Scale.Value.Text('x', -1)
	boot := bootstrapping.Evaluator{
		Parameters:     bootstrapping.Parameters{ResidualParameters: p, BootstrappingParameters: p},
		Evaluator:      ev,
		Mod1Parameters: mod1.Parameters{LogMessageRatio: 3},
	}
	out, scaleError, err := boot.ScaleDown(clone)
	if err != nil {
		chart.StrictError = err.Error()
		arm.FirstFailure = "strict_scale_down"
		return
	}
	scale := p.NewScale(uint64(1) << 52)
	if out.Level() != 0 || out.Degree() != 1 || out.N() != p.N() || out.LogDimensions != (ring.Dimensions{Cols: 4}) ||
		!out.IsBatched || !out.IsNTT || out.IsMontgomery || !out.Scale.Equal(scale) ||
		scaleError == nil || !scaleError.Equal(scale.Div(p.NewScale(q).Div(p.NewScale(8)))) {
		t.Fatal("B270 strict ScaleDown metadata changed")
	}
	chart.StrictScale = out.Scale.Value.Text('x', -1)
	for j, poly := range out.Value {
		for i, word := range poly.Coeffs[0] {
			if word != (2*energy.Value[j].Coeffs[0][i])%q {
				t.Fatal("B270 strict ScaleDown coefficient multiplier changed")
			}
			chart.StrictWords++
		}
	}
	for i, word := range b270Phase(t, p, dec, out) {
		if word != (2*phase[i])%q {
			t.Fatal("B270 strict ScaleDown phase differs from centered model")
		}
		centered := b270Centered(word, q)
		chart.StrictPhaseMax = max(chart.StrictPhaseMax, uint64(max(centered, -centered)))
	}
	if 8*chart.StrictPhaseMax >= q {
		arm.FirstFailure = "strict_principal_phase"
		return
	}
	arm.Qualified = true
}

func b270MapFold(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, energy *rlwe.Ciphertext,
	matrix lintrans.LinearTransformation, stride int) *rlwe.Ciphertext {
	t.Helper()
	energy, err := lintrans.NewEvaluator(ev).EvaluateNew(energy, matrix)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(energy, energy))
	for _, composition := range b264FeatureUnits {
		rotated := energy
		for _, shift := range composition {
			rotated, err = ev.RotateNew(rotated, shift*stride)
			checkSignedCKKSError(t, err)
		}
		checkSignedCKKSError(t, ev.Add(energy, rotated, energy))
	}
	energy.Scale = energy.Scale.Mul(p.NewScale(7))
	return energy
}

func b270Run(t *testing.T, p ckks.Parameters, bank *rlwe.MemEvaluationKeySet, kgen *rlwe.KeyGenerator, sk *rlwe.SecretKey,
	plan b247Packing, resRef, energyRef [2][]float64, label string, arm *b270Arm) {
	t.Helper()
	paired := label == "C"
	arm.Arm = label
	stride, gain := 32, uint64(1)<<10
	scales := [5]int{20, 20, 20, 20, 40}
	if paired {
		stride, gain = 16, uint64(1)<<11
		scales = [5]int{19, 20, 19, 20, 39}
	}
	codec, enc, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	ev := ckks.NewEvaluator(p, bank)
	in := b270Input(t, p, enc, codec, b264Layout(plan, !paired), 1, scales, arm)
	internal := b270Residual(t, p, ev, in, paired)
	b263Metadata(t, p, internal, 1, p.NewScale((uint64(1)<<51)/gain))
	reply, err := ev.ScaleUpNew(internal, p.NewScale(gain))
	checkSignedCKKSError(t, err)
	arm.Residual = b264Read(t, p, codec, dec, reply, "restored_residual", resRef, stride, 0, 1, paired)
	if arm.Residual.Read.Failure != "" {
		arm.FirstFailure = "residual"
		return
	}
	scale := p.NewScale(uint64(1) << 41)
	energy := b270Square(t, p, ev, internal, scale, paired)
	matrix, matrixBytes := b270Matrix(t, p, codec, stride)
	arm.MatrixBytes = matrixBytes
	ev = ckks.NewEvaluator(p, b270MatrixBank(t, p, bank, kgen, sk, matrix, arm))
	energy = b270MapFold(t, p, ev, energy, matrix, stride)
	want := scale.Mul(scale).Mul(p.NewScale(1 << 19)).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
	b270Analyze(t, p, dec, ev, energy, want, energyRef, paired, arm)
}

func TestBatch270LowDiagonalRMS(t *testing.T) {
	path := os.Getenv("MOLLU_B270_RECEIPT")
	if path == "" {
		t.Skip("requires B270 scout receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/270-low-diagonal-rms-spec.md") != b270SpecSHA {
		t.Fatal("B270 frozen process policy changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{b249Q0, b249Q1}, []uint64{b249P}
	blocks := []map[string]any{}
	report := map[string]any{"schema": "mollu/b270/native-low-diagonal-rms/v1", "status": "incomplete", "q": q, "p": basis,
		"blocks": &blocks, "binary_sha256": complexPanelFileHash(t, bin), "spec_sha256": b270SpecSHA,
		"source_revision": os.Getenv("MOLLU_B270_SOURCE"), "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	if len(os.Getenv("MOLLU_B270_SOURCE")) != 40 {
		t.Fatal("B270 requires the compiled source revision")
	}
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B270_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B270 fixture binding changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.MaxSlots() != 4096 || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B270 does not share the B265 sampler and dimensions")
	}
	plan := b247Pack(t, f.Rows)
	res, energy := b254References(t, plan, f, norm)
	clearSHA := b219Words(plan.words)
	report["clear_f46_sha256"] = clearSHA
	allPassed := true
	for draw := range 2 {
		kgen := rlwe.NewKeyGenerator(p)
		sk := kgen.GenSecretKeyNew()
		bank, entries := b264Issue(t, p, kgen, sk)
		arms := []*b270Arm{{}, {}}
		blocks = append(blocks, map[string]any{"draw": draw, "producer_seeded_keys": entries, "arms": arms})
		for i, label := range []string{"B", "C"} {
			b270Run(t, p, bank, kgen, sk, plan, res, energy, label, arms[i])
			t.Logf("B270 %s draw %d residual %.8g / %.8g, qualified %t, first failure %s", label, draw,
				arms[i].Residual.Read.WorstPrepared, arms[i].Residual.Read.WorstModel, arms[i].Qualified, arms[i].FirstFailure)
			allPassed = allPassed && arms[i].Qualified
		}
		if !allPassed {
			break
		}
	}
	report["accepted"], report["status"] = allPassed, "complete"
}
