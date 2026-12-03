package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

// The B227 rotor is identical until the point where B228 needs to retain
// an unprojected input and share one realized Trace bank across arms.
func b228Rotor(t *testing.T, d b223Donor, note *b227CarryNote) (*rlwe.Ciphertext, []int64, []*rlwe.GaloisKey) {
	t.Helper()
	note.Stage = "raw_p_limb"
	sample := b223ReadSample(t, d, &note.Raw)
	note.Carry = sample.K
	words := make([]int64, b214N+1)
	words[0] = int64(uint64(sample.VBody) << 52)
	torus := uint64(words[0])
	for i, v := range sample.VMasks {
		words[i+1] = int64(uint64(v) << 52)
		torus += uint64(d.Secret[i]) * uint64(words[i+1])
	}
	note.Address = int(torus >> 52)
	note.AddressWords = b219Words(words)
	if torus != uint64(note.Raw.V)<<52 || note.Address != int(note.Raw.V)&(b227Turn-1) || b214Abs(note.Raw.V-64*sample.K) > 27 {
		t.Fatal("B228 full torus address or guarded carry remainder failed")
	}
	lo, rq := d.Low, d.Low.RingQ()
	note.Stage = "selector_and_trace_setup"
	start := mvbCPU(t)
	issuer := rgsw.NewEncryptor(lo, d.LowSK)
	var keys [b214N][2]*rgsw.Ciphertext
	hash := sha256.New()
	var bytes int64
	for i, s := range d.Secret {
		for j, sign := range []int64{1, -1} {
			var bit int64
			if s == sign {
				bit = 1
			}
			key := fieldRGSW(t, lo, issuer, bit)
			n, err := key.WriteTo(hash)
			checkSignedCKKSError(t, err)
			if n != int64(key.BinarySize()) {
				t.Fatal("B228 signed selector serialization mismatch")
			}
			keys[i][j], bytes = key, bytes+n
		}
	}
	note.Selectors = terminalAttentionWire{Operation: "signed_h32_qp_rgsw", Bytes: bytes, SHA: fmt.Sprintf("%x", hash.Sum(nil))}
	gal := rlwe.GaloisElementsForTrace(lo, 0)
	traceKeys := rlwe.NewKeyGenerator(lo).GenGaloisKeysNew(gal, d.LowSK)
	for _, key := range traceKeys {
		note.TraceKeys = append(note.TraceKeys, terminalAttentionWireRecord(t, fmt.Sprintf("constant_trace_%d", key.GaloisElement), key))
	}
	ext := rgsw.NewEvaluator(lo, nil)
	monos := make([]ring.Poly, 2*b214N)
	for i := range monos {
		monos[i] = b223Monomial(rq, i)
	}
	table := b227Table(t)
	pieces := make([]ring.Poly, b227Strands)
	for lane := range pieces {
		entries := make([]int64, b214N)
		for i := range entries {
			entries[i] = table[i*b227Strands+lane]
		}
		pieces[lane] = rq.NewPoly()
		packedRaiseCentered(rq, entries, pieces[lane])
		rq.MulScalar(pieces[lane], ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q), pieces[lane])
	}
	var state, next [b227Strands]*rlwe.Ciphertext
	for lane := range state {
		state[lane] = bgv.NewCiphertext(lo, 1, 0)
		state[lane].IsBatched = false
		source, exponent := b227Source(lane, -int(sample.VBody))
		rq.MulCoeffsMontgomery(pieces[source], monos[exponent], state[lane].Value[0])
		next[lane] = state[lane].CopyNew()
	}
	diff, delta := state[0].CopyNew(), state[0].CopyNew()
	note.CPU[0] = mvbCPU(t) - start

	note.Stage, start = "signed_four_strand_rotor", mvbCPU(t)
	for i, v := range sample.VMasks {
		for lane := range state {
			next[lane].Copy(state[lane])
			for j, power := range []int{-int(v), int(v)} {
				source, exponent := b227Source(lane, power)
				for k, word := range state[source].Value {
					rq.MulCoeffsMontgomery(word, monos[exponent], diff.Value[k])
					rq.Sub(diff.Value[k], state[lane].Value[k], diff.Value[k])
				}
				ext.ExternalProduct(diff, keys[i][j], delta)
				for k, word := range delta.Value {
					rq.Add(next[lane].Value[k], word, next[lane].Value[k])
				}
				note.Products++
			}
		}
		state, next = next, state
	}
	note.CPU[1] = mvbCPU(t) - start
	if note.Products != 4096 {
		t.Fatal("B228 signed product schedule changed")
	}
	dec := rlwe.NewDecryptor(lo, d.LowSK)
	var retained []int64
	for lane, encrypted := range state {
		wanted := make([]int64, b214N)
		for row := range wanted {
			wanted[row] = b223WordRotate(table, note.Address, b227Strands*row+lane)
		}
		args := b223LiftStage(t, fmt.Sprintf("rotated_strand_%d", lane), lo, dec, encrypted, wanted, &note.Strands[lane])
		if lane == 0 {
			retained = args
		}
	}

	note.Stage = "exact_unprojected_direct_table"
	return state[0], retained, traceKeys
}

const b228Width = 64

type b228Values struct {
	ValueFrac int `json:"value_frac"`
	Pairs     []struct {
		Tokens [2]int    `json:"tokens"`
		U      [][]int64 `json:"u"`
		V      [][]int64 `json:"v"`
	} `json:"pairs"`
}

type b228ProjectionStep struct {
	Wire              terminalAttentionWire `json:"ciphertext"`
	InputConstant     int64                 `json:"input_constant_argument"`
	LocalErrorMaximum int64                 `json:"max_abs_native_trace_phase_error"`
	CPU               int64                 `json:"diagnostic_cpu_ns"`
}

type b228ProductStage struct {
	Wire          terminalAttentionWire `json:"ciphertext"`
	Arguments     []string              `json:"unwrapped_arguments"`
	Residues      []uint64              `json:"decoded_residues"`
	ActiveErrors  int                   `json:"sixty_four_feature_mismatches"`
	PaddingErrors int                   `json:"padding_mismatches"`
	Wraps         int                   `json:"centered_q_wraps"`
	Maximum       string                `json:"max_abs_unwrapped_argument"`
}

type b228Arm struct {
	Name          string           `json:"name"`
	TraceActions  int              `json:"effective_galois_actions"`
	Gain          b223PhaseNote    `json:"gain"`
	GainArguments []int64          `json:"gain_unwrapped_arguments"`
	Before        b228ProductStage `json:"before_relin"`
	After         b228ProductStage `json:"after_relin"`
	RelinDelta    []int64          `json:"native_relin_phase_deltas"`
	CPU           [3]int64         `json:"trace_tensor_relin_diagnostic_cpu_ns"`
}

type b228ReceiverNote struct {
	Stage               string                `json:"last_stage"`
	Quotient            b227WeightNote        `json:"degree_one_quotient"`
	ValuesSHA           string                `json:"B132_values_sha256"`
	PaddedDifferenceSHA string                `json:"padded_signed_difference_sha256"`
	ValuesQP            terminalAttentionWire `json:"issued_qp_vector"`
	ValuesQ             terminalAttentionWire `json:"same_q_limb_vector"`
	ValuePhaseChecks    int                   `json:"value_prefix_phase_checks"`
	ValueArguments      []int64               `json:"actual_value_arguments"`
	Expected            []int64               `json:"padded_clear_numerators"`
	ValueErrorPeak      int64                 `json:"max_abs_native_value_phase_error"`
	Projections         []b228ProjectionStep  `json:"shared_and_fused_projections"`
	Arms                []b228Arm             `json:"arms"`
}

func b228Quotient(t *testing.T, d b223Donor, carry int64, note *b227WeightNote) (*rlwe.Ciphertext, []int64) {
	t.Helper()
	qCT, rho, raw := b227Quotient(t, d, note)
	high := b214Phase(d.High, rlwe.NewDecryptor(d.High, d.HighSK), raw)
	low := b214Phase(d.Low, rlwe.NewDecryptor(d.Low, d.LowSK), qCT)
	words := make([]int64, b214N)
	for i := range words {
		z := rho[0][i] + b214Coefficient(rho[1], d.Secret, i)
		var division, remainder big.Int
		division.Sub(&high[i], big.NewInt(z)).QuoRem(&division, big.NewInt(b214P), &remainder)
		if remainder.Sign() != 0 || !division.IsInt64() || fieldJetResidue(division.Int64()-low[i].Int64(), b214Q) != 0 {
			t.Fatalf("B228 degree-one phase quotient disagrees at %d", i)
		}
		words[i] = division.Int64()
		note.ExactQuotientPhases++
	}
	note.SelectedQuotient = words[0]
	if words[0] != d.Chart[0]-carry {
		t.Fatal("B228 selected quotient not equal to J minus k")
	}
	rq := d.Low.RingQ()
	inv := ring.ModExp(d.Low.PlaintextModulus(), b214Q-2, b214Q)
	for _, component := range qCT.Value {
		rq.MulScalar(component, inv, component)
	}
	return qCT, words
}

func b228Add(p bgv.Parameters, x, y *rlwe.Ciphertext, xWords, yWords []int64) (*rlwe.Ciphertext, []int64) {
	out := x.CopyNew()
	for i, v := range out.Value {
		p.RingQ().Add(v, y.Value[i], v)
	}
	words := make([]int64, b214N)
	for i := range words {
		words[i] = xWords[i] + yWords[i]
	}
	return out, words
}

func b228Trace(t *testing.T, d b223Donor, ev *bgv.Evaluator, ct *rlwe.Ciphertext, args []int64, name string) (*rlwe.Ciphertext, []int64, b228ProjectionStep) {
	t.Helper()
	out := ct.CopyNew()
	start := mvbCPU(t)
	checkSignedCKKSError(t, ev.Trace(ct, 0, out))
	note := b228ProjectionStep{CPU: mvbCPU(t) - start, InputConstant: args[0], Wire: terminalAttentionWireRecord(t, name, out)}
	b214Metadata(t, out, d.Low, 0, 1)
	phase := b214Phase(d.Low, rlwe.NewDecryptor(d.Low, d.LowSK), out)
	words := make([]int64, b214N)
	inv := ring.ModExp(d.Low.PlaintextModulus(), b214Q-2, b214Q)
	words[0] = args[0]
	for i, w := range words {
		ideal := fieldMulMod(fieldJetResidue(w, b214Q), inv, b214Q)
		errorWord := centeredPhaseWord(fieldJetResidue(phase[i].Int64()-int64(ideal), b214Q), b214Q)
		note.LocalErrorMaximum = max(note.LocalErrorMaximum, b214Abs(errorWord))
		words[i] += int64(d.Low.PlaintextModulus()) * errorWord
	}
	return out, words, note
}

func b228Value(t *testing.T, d b223Donor, path, originalValueSHA string, note *b228ReceiverNote) (*rlwe.Ciphertext, []int64) {
	t.Helper()
	var v b228Values
	note.ValuesSHA = oddGapLoad(t, path, &v)
	if note.ValuesSHA != originalValueSHA || v.ValueFrac != 13 || len(v.Pairs) != 32 || v.Pairs[0].Tokens != [2]int{259, 421} {
		t.Fatal("B228 incompatible pinned B132 value fixture")
	}
	u, p := v.Pairs[0].U, v.Pairs[0].V
	if len(u) != 8 || len(p) != 8 || len(u[0]) != b228Width || len(p[0]) != b228Width {
		t.Fatal("B228 wrong value-head dimensions")
	}
	words := make([]int64, b214N)
	for i := range b228Width {
		words[i] = u[0][i] - p[0][i]
	}
	if words[0] != d.Lane.Difference {
		t.Fatal("B228 vector's first word disagrees with protected donor fixture")
	}
	note.PaddedDifferenceSHA = b219Words(words)
	note.Expected = make([]int64, b214N)
	for i, x := range words {
		note.Expected[i] = d.Chart[0] * x
	}
	inverse := new(big.Int).ModInverse(new(big.Int).SetUint64(d.High.PlaintextModulus()), d.High.RingQ().ModulusAtLevel[1])
	valueHigh := b214Issue(t, d.High, rlwe.NewEncryptor(d.High, d.HighSK), words, inverse)
	note.ValuesQP = terminalAttentionWireRecord(t, "native_64_F13_values_at_qp", valueHigh)
	value := bgv.NewCiphertext(d.Low, 1, 0)
	*value.MetaData = *valueHigh.MetaData
	for i, component := range valueHigh.Value {
		copy(value.Value[i].Coeffs[0], component.Coeffs[0])
	}
	note.ValuesQ = terminalAttentionWireRecord(t, "q_limb_of_native_F13_vector", value)
	highPhase := b214Phase(d.High, rlwe.NewDecryptor(d.High, d.HighSK), valueHigh)
	lowPhase := b214Phase(d.Low, rlwe.NewDecryptor(d.Low, d.LowSK), value)
	noise, peak := b214Noise(t, highPhase, words, inverse, rlwe.DefaultXe)
	note.ValueErrorPeak = peak
	q := big.NewInt(b214Q)
	for i, e := range noise {
		var delta big.Int
		if delta.Sub(&highPhase[i], &lowPhase[i]).Mod(&delta, q).Sign() != 0 {
			t.Fatalf("B228 original value prefix phase disagrees at coefficient %d", i)
		}
		note.ValuePhaseChecks++
		words[i] += int64(d.Low.PlaintextModulus()) * e
	}
	note.ValueArguments = words
	return value, words
}

func b228Product(gain, value []int64) []big.Int {
	out := make([]big.Int, b214N)
	for j := range out {
		var left, right big.Int
		for i, a := range gain {
			k := (j - i) & (b214N - 1)
			left.SetInt64(a).Mul(&left, right.SetInt64(value[k]))
			if i <= j {
				out[j].Add(&out[j], &left)
			} else {
				out[j].Sub(&out[j], &left)
			}
		}
	}
	return out
}

func b228CheckProduct(t *testing.T, d b223Donor, ct *rlwe.Ciphertext, args []big.Int, expected []int64, name string) b228ProductStage {
	t.Helper()
	lo := d.Low
	b214Metadata(t, ct, lo, 0, ct.Degree())
	note := b228ProductStage{Wire: terminalAttentionWireRecord(t, name, ct), Arguments: make([]string, b214N), Residues: make([]uint64, b214N)}
	dec := rlwe.NewDecryptor(lo, d.LowSK)
	checkSignedCKKSError(t, bgv.NewEncoder(lo).Decode(dec.DecryptNew(ct), note.Residues))
	phase := b214Phase(lo, dec, ct)
	q, tPlain := big.NewInt(b214Q), new(big.Int).SetUint64(lo.PlaintextModulus())
	var peak, word, test big.Int
	for i := range args {
		arg := &args[i]
		if test.Mul(&phase[i], tPlain).Sub(&test, arg).Mod(&test, q).Sign() != 0 {
			t.Fatalf("B228 %s dense reference phase mismatch at coefficient %d", name, i)
		}
		word.Set(arg)
		b220Center(&word, q)
		if word.Cmp(arg) != 0 {
			note.Wraps++
		}
		if test.Mod(&word, tPlain).Uint64() != note.Residues[i] {
			t.Fatalf("B228 %s dense decoder mismatch at coefficient %d", name, i)
		}
		if note.Residues[i] != fieldJetResidue(expected[i], lo.PlaintextModulus()) {
			if i < b228Width {
				note.ActiveErrors++
			} else {
				note.PaddingErrors++
			}
		}
		note.Arguments[i] = arg.String()
		if test.Abs(arg).Cmp(&peak) > 0 {
			peak.Set(&test)
		}
	}
	note.Maximum = peak.String()
	return note
}

func b228ExerciseArm(t *testing.T, d b223Donor, ev *bgv.Evaluator, gain, value *rlwe.Ciphertext, gArgs, vArgs, expected []int64, note *b228Arm) {
	t.Helper()
	lo := d.Low
	dec := rlwe.NewDecryptor(lo, d.LowSK)
	want := make([]int64, b214N)
	want[0] = d.Chart[0]
	b223ReadArguments(t, note.Name+"_gain", lo, dec, gain, gArgs, want, &note.Gain)
	note.GainArguments = gArgs
	start := mvbCPU(t)
	before, err := ev.MulNew(gain, value)
	checkSignedCKKSError(t, err)
	note.CPU[1] = mvbCPU(t) - start
	start = mvbCPU(t)
	after, err := ev.RelinearizeNew(before)
	checkSignedCKKSError(t, err)
	note.CPU[2] = mvbCPU(t) - start
	b214Metadata(t, before, lo, 0, 2)
	b214Metadata(t, after, lo, 0, 1)
	args := b228Product(gArgs, vArgs)
	note.Before = b228CheckProduct(t, d, before, args, expected, note.Name+"_before")
	p0, p1 := b214Phase(lo, dec, before), b214Phase(lo, dec, after)
	note.RelinDelta = make([]int64, b214N)
	for i := range args {
		delta := centeredPhaseWord(fieldJetResidue(p1[i].Int64()-p0[i].Int64(), b214Q), b214Q)
		note.RelinDelta[i] = delta
		args[i].Add(&args[i], big.NewInt(delta*int64(lo.PlaintextModulus())))
	}
	note.After = b228CheckProduct(t, d, after, args, expected, note.Name+"_after")
}

func TestBatch228FusedConstantProjection(t *testing.T) {
	fixture, qk, values := os.Getenv("MOLLU_B228_FIXTURE"), os.Getenv("MOLLU_B228_QK"), os.Getenv("MOLLU_B228_VALUES")
	path, source := os.Getenv("MOLLU_B228_RECEIPT"), os.Getenv("MOLLU_B228_SOURCE")
	if fixture == "" && qk == "" && values == "" && path == "" && source == "" {
		t.Skip("requires pinned donor and values plus a fresh B228 receipt")
	}
	if fixture == "" || qk == "" || values == "" || path == "" || len(source) != 40 || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B228 missing frozen fixtures, receipt, source or worker environment")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var donor b223DonorNote
	var rotor b227CarryNote
	var work b228ReceiverNote
	stage := "protected_donor"
	receipt := map[string]any{
		"schema": "mollu/batch-228/fused-constant-projection/v1", "source_revision": source,
		"binary_sha256": complexPanelFileHash(t, exe), "new_test_sha256": complexPanelFileHash(t, "stories_b228_fused_projection_test.go"),
		"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS, "lattigo": "v6.2.0",
		"input_width": b228Width, "n": b214N, "field": b223Field, "q": uint64(b214Q), "p": uint64(b214P),
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"target_weight": b214Weight, "key_draws": 1, "timing_class": "diagnostic_correctness", "sample_error": rlwe.DefaultXe,
		"donor": &donor, "rotor": &rotor, "receiver": &work,
	}
	t.Cleanup(func() {
		receipt["execution_ok"], receipt["first_incomplete_stage"] = !t.Failed(), stage
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		if err := enc.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := file.Close(); err != nil {
			t.Error(err)
		}
	})
	d := b223RunDonor(t, fixture, qk, &donor)
	stage = "unprojected_signed_carry"
	rawK, kWords, traceKeys := b228Rotor(t, d, &rotor)
	if len(traceKeys) != 9 {
		t.Fatal("B228 different constant Trace key rotation count")
	}
	stage = "native_quotient_and_value"
	a, aWords := b228Quotient(t, d, rotor.Carry, &work.Quotient)
	value, vWords := b228Value(t, d, values, donor.ValueSHA, &work)
	ev := bgv.NewEvaluator(d.Low, rlwe.NewMemEvaluationKeySet(d.WeightRelin, traceKeys...))
	stage = "compare_projection_order"
	traceK, trKWords, trK := b228Trace(t, d, ev, rawK, kWords, "project_only_K")
	traceA, trAWords, trA := b228Trace(t, d, ev, a, aWords, "project_only_A")
	beforeSum, beforeWords := b228Add(d.Low, a, rawK, aWords, kWords)
	fused, fusedWords, trSum := b228Trace(t, d, ev, beforeSum, beforeWords, "project_A_plus_K")
	work.Projections = []b228ProjectionStep{trK, trA, trSum}
	old, oldWords := b228Add(d.Low, a, traceK, aWords, trKWords)
	separate, separateWords := b228Add(d.Low, traceA, traceK, trAWords, trKWords)

	lo := d.Low
	words := make([]int64, b214N)
	words[0] = d.Chart[0]
	pt := bgv.NewPlaintext(lo, 0)
	pt.IsBatched = false
	packedRaiseCentered(lo.RingQ(), words, pt.Value)
	lo.RingQ().MulScalar(pt.Value, ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q), pt.Value)
	clean, err := rlwe.NewEncryptor(lo, d.LowSK).EncryptNew(pt)
	checkSignedCKKSError(t, err)
	cleanWords := b223LiftStage(t, "prepared_constant_gain", lo, rlwe.NewDecryptor(lo, d.LowSK), clean, words, &b223PhaseNote{})
	work.Arms = []b228Arm{{Name: "scalar_order", TraceActions: 9}, {Name: "separate_traces", TraceActions: 18}, {Name: "fused_trace", TraceActions: 9}, {Name: "prepared_reference"}}
	work.Arms[0].CPU[0], work.Arms[1].CPU[0], work.Arms[2].CPU[0] = trK.CPU, trK.CPU+trA.CPU, trSum.CPU
	for i, trial := range []struct {
		gain  *rlwe.Ciphertext
		words []int64
	}{{old, oldWords}, {separate, separateWords}, {fused, fusedWords}, {clean, cleanWords}} {
		work.Stage = work.Arms[i].Name
		b228ExerciseArm(t, d, ev, trial.gain, value, trial.words, vWords, work.Expected, &work.Arms[i])
	}
	stage = "native_full_vector_accuracy"
	for _, arm := range work.Arms[1:] {
		if arm.Gain.Mismatches != 0 || arm.Gain.Wrapped != 0 || arm.Before.ActiveErrors != 0 || arm.Before.PaddingErrors != 0 || arm.Before.Wraps != 0 ||
			arm.After.ActiveErrors != 0 || arm.After.PaddingErrors != 0 || arm.After.Wraps != 0 {
			t.Errorf("B228 %s fails projected gain or full-vector residue/no-wrap gate", arm.Name)
		}
	}
	if !t.Failed() {
		stage, work.Stage = "none", "matched_full_vector"
	}
}
