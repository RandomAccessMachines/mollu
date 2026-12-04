package quantized

import (
	"encoding/binary"
	"encoding/json"
	"math"
	"math/bits"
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

const (
	b279Q0      = 16580609
	b279K       = 23034
	b279Tag     = 1 << 20
	b279SpecSHA = "2d93af9db48ef90257a2929bc78bb0c5f779328f755ad9969b1515e631ae09ad"
)

type b279EnergyRead struct {
	b270Chart
	SquareDiagnostic   float64 `json:"square_vs_decoded_input_maximum_complex_error"`
	DiagonalDiagnostic float64 `json:"diagonal_vs_decoded_square_maximum_complex_error"`
	PreFoldPhase       []byte  `json:"pre_fold_centered_i32_le,omitempty"`
	WidePreFoldPhase   []byte  `json:"pre_fold_centered_i64_le,omitempty"`
	FoldSwitchPeak     int64   `json:"fold_vs_ideal_add_automorphism_peak_words"`
	FoldSwitchL1       int64   `json:"fold_vs_ideal_add_automorphism_l1_words"`
	PreFoldScale       string  `json:"pre_fold_scale_hex"`
}

type b279Arm struct {
	b271Arm
	Energy *b279EnergyRead `json:"reduced_modulus_energy,omitempty"`
}

type b279Policy struct {
	Q0, Paid, StrictTag        uint64
	Env, Schema, Spec, SpecSHA string
}

var b279Original = b279Policy{
	Q0: b279Q0, Paid: b279K, StrictTag: b279Tag,
	Env: "MOLLU_B279", Schema: "mollu/b279/reduced-energy/v1",
	Spec: "279-reduced-energy-spec.md", SpecSHA: b279SpecSHA,
}

func (p b279Policy) phaseEncoding() string {
	if p.Q0 >= 1<<32 {
		return "centered signed int64 little-endian"
	}
	return "centered signed int32 little-endian"
}

func (p b279Policy) appendPhase(out []byte, word uint64) []byte {
	centered := b270Centered(word, p.Q0)
	if p.Q0 >= 1<<32 {
		return binary.LittleEndian.AppendUint64(out, uint64(centered))
	}
	return binary.LittleEndian.AppendUint32(out, uint32(int32(centered)))
}

func b279Decode(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []complex128 {
	t.Helper()
	values := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(ct), values))
	for _, value := range values {
		if !finiteB277(real(value)) || !finiteB277(imag(value)) {
			t.Fatal("B279 decoded nonfinite value")
		}
	}
	return values
}

func b279MappedReference(values []complex128, stride, slot int) complex128 {
	exponent := 1
	for i := 0; i < slot%16; i++ {
		exponent = (exponent * 5) % 64
	}
	var sum complex128
	for shift := 0; shift < stride; shift++ {
		rotation := (exponent * ((slot + shift) % stride)) % 64
		sum += values[(slot+shift)%len(values)] * cmplx.Rect(1, math.Pi*float64(rotation)/32)
	}
	return sum
}

func b279IdealFold(p ckks.Parameters, phase []uint64, stride int) []uint64 {
	q := p.Q()[0]
	expected := slices.Clone(phase)
	for _, composition := range b264FeatureUnits {
		shift := 0
		for _, step := range composition {
			shift += stride * step
		}
		g := p.GaloisElement(shift)
		scratch := slices.Clone(expected)
		for i, word := range expected {
			idx := (uint64(i) * g) % (2 * uint64(p.N()))
			if idx >= uint64(p.N()) {
				word = q - word
				idx -= uint64(p.N())
			}
			scratch[idx] = (scratch[idx] + word) % q
		}
		expected = scratch
	}
	return expected
}

func b279Paid(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, internal *rlwe.Ciphertext, k uint64, arm *b279Arm) *rlwe.Ciphertext {
	t.Helper()
	paid, err := ev.ScaleUpNew(internal, p.NewScale(k))
	checkSignedCKKSError(t, err)
	for j, poly := range internal.Value {
		for limb, values := range poly.Coeffs {
			for index, word := range values {
				hi, lo := bits.Mul64(word, k)
				_, want := bits.Div64(hi, lo, p.Q()[limb])
				if paid.Value[j].Coeffs[limb][index] != want {
					t.Fatal("B279 paid scaling disagrees with exact modular multiplication")
				}
				arm.ScaleUpWords++
			}
		}
	}
	checkSignedCKKSError(t, ev.Rescale(paid, paid))
	inputScale := internal.Scale.Mul(p.NewScale(k)).Div(p.NewScale(b271Q2))
	b263Metadata(t, p, paid, 1, inputScale)
	arm.ReducedInput = inputScale.Value.Text('x', -1)
	return paid
}

func b279Strict(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, dec *rlwe.Decryptor, energy *rlwe.Ciphertext,
	phase []uint64, tag uint64, out *b279EnergyRead) bool {
	t.Helper()
	clone := energy.CopyNew()
	clone.Scale = p.NewScale(tag)
	clone.LogDimensions = ring.Dimensions{Cols: 4}
	out.StrictTag = clone.Scale.Value.Text('x', -1)
	boot := bootstrapping.Evaluator{
		Parameters:     bootstrapping.Parameters{ResidualParameters: p, BootstrappingParameters: p},
		Evaluator:      ev,
		Mod1Parameters: mod1.Parameters{LogMessageRatio: 3},
	}
	strict, scaleError, err := boot.ScaleDown(clone)
	if err != nil {
		out.StrictError = err.Error()
		return false
	}
	q := p.Q()[0]
	target := p.NewScale(2 * tag)
	if strict.Level() != 0 || strict.Degree() != 1 || strict.N() != p.N() ||
		strict.LogDimensions != (ring.Dimensions{Cols: 4}) || !strict.IsBatched ||
		!strict.IsNTT || strict.IsMontgomery || !strict.Scale.Equal(target) ||
		scaleError == nil || !scaleError.Equal(target.Div(p.NewScale(q).Div(p.NewScale(8)))) {
		out.StrictError = "metadata or scale mismatch"
		return false
	}
	out.StrictScale = strict.Scale.Value.Text('x', -1)
	for j, poly := range strict.Value {
		for i, word := range poly.Coeffs[0] {
			if word != 2*energy.Value[j].Coeffs[0][i]%q {
				t.Fatal("B279 strict ScaleDown changed a modular product")
			}
			out.StrictWords++
		}
	}
	for i, word := range b270Phase(t, p, dec, strict) {
		if word != 2*phase[i]%q {
			t.Fatal("B279 strict ScaleDown phase differs from exact doubling")
		}
		centered := b270Centered(word, q)
		out.StrictPhaseMax = max(out.StrictPhaseMax, uint64(max(centered, -centered)))
	}
	if 8*out.StrictPhaseMax >= q {
		out.StrictError = "principal phase reaches ratio-eight boundary"
		return false
	}
	return true
}

func b279Diagnose(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, codec *ckks.Encoder, dec *rlwe.Decryptor,
	internal *rlwe.Ciphertext, matrix lintrans.LinearTransformation, ref [2][]float64, policy b279Policy, arm *b279Arm) {
	t.Helper()
	paired := arm.Arm == "C"
	stride := 32
	if paired {
		stride = 16
	}
	out := &b279EnergyRead{b270Chart: b270Chart{MinimumChart: math.MaxFloat64, MaximumChart: -math.MaxFloat64}}
	arm.Energy = out
	paid := b279Paid(t, p, ev, internal, policy.Paid, arm)
	effective := p.NewScale(uint64(1) << 51).Mul(p.NewScale(policy.Paid)).Div(p.NewScale(b271Q2))
	arm.Effective = effective.Value.Text('x', -1)
	paidValues := b279Decode(t, p, codec, dec, paid)
	square := b270Square(t, p, ev, paid, effective, paired)
	squared := b279Decode(t, p, codec, dec, square)
	constant := successorEpsilon - successorCenter
	for i, value := range paidValues {
		want := value*value + complex(constant, 0)
		if paired {
			want = complex(real(value)*real(value)+constant, imag(value)*imag(value)+constant)
		}
		out.SquareDiagnostic = max(out.SquareDiagnostic, cmplx.Abs(squared[i]-want))
	}

	mapped, err := lintrans.NewEvaluator(ev).EvaluateNew(square, matrix)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(mapped, mapped))
	prefoldScale := effective.Mul(effective).Mul(p.NewScale(1 << 19)).Div(p.NewScale(b249Q1))
	b263Metadata(t, p, mapped, 0, prefoldScale)
	out.PreFoldScale = prefoldScale.Value.Text('x', -1)
	for i, value := range b279Decode(t, p, codec, dec, mapped) {
		out.DiagonalDiagnostic = max(out.DiagonalDiagnostic, cmplx.Abs(value-b279MappedReference(squared, stride, i)))
	}
	q := p.Q()[0]
	prefold := b270Phase(t, p, dec, mapped)
	var preFoldFrame []byte
	for _, word := range prefold {
		preFoldFrame = policy.appendPhase(preFoldFrame, word)
	}
	if policy.Q0 >= 1<<32 {
		out.WidePreFoldPhase = preFoldFrame
	} else {
		out.PreFoldPhase = preFoldFrame
	}
	ideal := b279IdealFold(p, prefold, stride)

	energy := mapped
	for _, composition := range b264FeatureUnits {
		rotated := energy
		for _, shift := range composition {
			rotated, err = ev.RotateNew(rotated, shift*stride)
			checkSignedCKKSError(t, err)
		}
		checkSignedCKKSError(t, ev.Add(energy, rotated, energy))
	}
	energy.Scale = energy.Scale.Mul(p.NewScale(7))
	wantScale := prefoldScale.Mul(p.NewScale(7))
	out.Metadata = b263Metadata(t, p, energy, 0, wantScale)
	energy, out.Frame = b263Transfer(t, p, "coefficient_energy", energy, 0, wantScale)
	phase := b270Phase(t, p, dec, energy)
	values := make([]float64, 32)
	for i, word := range phase {
		delta := b270Centered((word+q-ideal[i])%q, q)
		out.FoldSwitchPeak = max(out.FoldSwitchPeak, delta, -delta)
		out.FoldSwitchL1 += max(delta, -delta)
		centered := b270Centered(word, q)
		out.Phase = policy.appendPhase(out.Phase, word)
		value := float64(centered) / wantScale.Float64()
		if i%256 != 0 {
			out.OffSupportMax = max(out.OffSupportMax, math.Abs(value))
			out.OffSupportL1 += math.Abs(value)
		} else {
			values[i/256] = value
			out.MinimumChart = min(out.MinimumChart, value)
			out.MaximumChart = max(out.MaximumChart, value)
		}
	}
	for i := 0; i < stride; i++ {
		var errors [2]float64
		for j, targets := range ref {
			errors[j] = math.Abs(values[i] - targets[i])
			if paired {
				errors[j] = math.Hypot(errors[j], values[i+16]-targets[i+16])
			}
		}
		out.PreparedError = max(out.PreparedError, errors[0])
		out.ModelError = max(out.ModelError, errors[1])
	}
	strict := b279Strict(t, p, ev, dec, energy, phase, policy.StrictTag, out)
	if out.PreparedError > b247Gate || out.ModelError > b247Gate || out.OffSupportMax > b247Gate ||
		out.MinimumChart <= -1 || out.MaximumChart >= 1 {
		arm.FirstFailure = "coefficient_chart"
	} else if !strict {
		arm.FirstFailure = "strict_scale_down"
	} else {
		arm.Qualified = true
	}
}

func TestBatch279ReducedEnergy(t *testing.T) {
	b279Scout(t, b279Original)
}

func b279Scout(t *testing.T, policy b279Policy) {
	t.Helper()
	path := os.Getenv(policy.Env + "_RECEIPT")
	if path == "" {
		t.Skip("requires a B279 scout receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/"+policy.Spec) != policy.SpecSHA {
		t.Fatal("B279 frozen process policy or specification changed")
	}
	rev := os.Getenv(policy.Env + "_SOURCE")
	if len(rev) != 40 {
		t.Fatal("B279 needs the full compiled source revision")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{policy.Q0, b249Q1, b271Q2}, []uint64{b249P}
	var blocks []map[string]any
	report := map[string]any{"schema": policy.Schema, "status": "incomplete", "q": q, "p": basis,
		"blocks": &blocks, "binary_sha256": complexPanelFileHash(t, bin), "spec_sha256": policy.SpecSHA,
		"source_revision": rev, "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"paid_integer": policy.Paid, "strict_input_scale": policy.StrictTag, "phase_encoding": policy.phaseEncoding()}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var fixture b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv(policy.Env+"_FIXTURE"), &fixture) != b219FixtureSHA || len(fixture.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B279 input fixture changed")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B279 sampler or ring changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	plan := b247Pack(t, fixture.Rows)
	report["clear_f46_sha256"] = b219Words(plan.words)
	residualRef, energyRef := b254References(t, plan, fixture, norm)
	codec := ckks.NewEncoder(p)
	allPassed := true
	for draw := range 2 {
		kgen := rlwe.NewKeyGenerator(p)
		sk := kgen.GenSecretKeyNew()
		bank, wires := b271HighBank(t, p, kgen, sk)
		arms := []*b279Arm{{b271Arm: b271Arm{b270Arm: b270Arm{Arm: "B"}}},
			{b271Arm: b271Arm{b270Arm: b270Arm{Arm: "C"}}}}
		blocks = append(blocks, map[string]any{"draw": draw, "key_union": &wires, "arms": arms})
		enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
		ev := ckks.NewEvaluator(p, bank)
		pending := make([]*rlwe.Ciphertext, len(arms))
		matrices := make([]lintrans.LinearTransformation, len(arms))
		union := make(map[uint64]int)
		for i, arm := range arms {
			pending[i] = b271Residual(t, p, ev, codec, enc, dec, plan, residualRef, &arm.b271Arm)
			if arm.FirstFailure != "" {
				continue
			}
			stride := 32
			if arm.Arm == "C" {
				stride = 16
			}
			matrices[i], arm.MatrixBytes = b270Matrix(t, p, codec, stride)
			arm.Demands = b271Requirement(p, &arm.b271Arm, arm.Arm == "C", &matrices[i])
			for _, need := range arm.Demands {
				if need.Cap < 2 {
					union[need.Element] = max(union[need.Element], need.Cap)
				}
			}
		}
		elements := make([]uint64, 0, len(union))
		for g := range union {
			elements = append(elements, g)
		}
		slices.Sort(elements)
		for _, g := range elements {
			if bank.GaloisKeys[g] == nil {
				wires = append(wires, b271AddSwitch(t, p, bank, kgen, sk, g, union[g]))
			}
		}
		ev = ckks.NewEvaluator(p, bank)
		for i, arm := range arms {
			if arm.FirstFailure == "" {
				b279Diagnose(t, p, ev, codec, dec, pending[i], matrices[i], energyRef, policy, arm)
			}
			t.Logf("B279 %s draw %d residual %.8g / %.8g, qualified %t, first failure %s",
				arm.Arm, draw, arm.Residual.Read.WorstPrepared, arm.Residual.Read.WorstModel, arm.Qualified, arm.FirstFailure)
			allPassed = allPassed && arm.Qualified
		}
		if !allPassed {
			break
		}
	}
	report["accepted"], report["status"] = allPassed, "complete"
}
