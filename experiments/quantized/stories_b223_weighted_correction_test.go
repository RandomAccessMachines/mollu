package quantized

import (
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b223WeightedPhase struct {
	Ciphertext terminalAttentionWire `json:"ciphertext"`
	Argument   string                `json:"unwrapped_argument"`
	Center     int64                 `json:"centered_argument"`
	Wrap       string                `json:"q_wrap_quotient"`
	Residue    uint64                `json:"observed_field_residue"`
}

type b223WeightedNote struct {
	Stage               string                `json:"last_stage"`
	OriginalGainTensor  terminalAttentionWire `json:"original_high_tensor"`
	Original            b220Output            `json:"wrong_high_weighting_control"`
	CanonicalGain       terminalAttentionWire `json:"fresh_canonical_high_gain"`
	CanonicalBefore     b223WeightedPhase     `json:"fresh_canonical_before_relin"`
	CanonicalAfter      b223WeightedPhase     `json:"fresh_canonical_after_relin"`
	CanonicalQuotients  int                   `json:"fresh_canonical_exact_quotients"`
	RestrictedValue     terminalAttentionWire `json:"same_value_at_q"`
	ValueErrorMax       int64                 `json:"value_noise_maximum"`
	ValuePhaseChecks    int                   `json:"retained_q_value_phase_checks"`
	Inverse64           int64                 `json:"centered_inverse_64_mod_t"`
	InverseP            int64                 `json:"centered_inverse_p_mod_t"`
	AffineArgument      int64                 `json:"affine_public_argument_at_zero"`
	RecodeArgument      int64                 `json:"multiplied_recode_argument_at_zero"`
	RecodeArgumentMax   int64                 `json:"dense_recode_maximum_abs_argument"`
	RecodeChecks        int                   `json:"affine_and_remainder_phase_checks"`
	CorrectionConstant  string                `json:"correction_constant_contribution"`
	CorrectionAmbient   string                `json:"correction_negacyclic_off_constant_contribution"`
	Correction          b223WeightedPhase     `json:"correction_tensor"`
	CandidateBefore     b223WeightedPhase     `json:"corrected_before_relin"`
	CandidateAfter      b223WeightedPhase     `json:"corrected_after_relin"`
	CandidateRelinError int64                 `json:"corrected_relin_error"`
	CPU                 [4]int64              `json:"original_canonical_correction_relin_diagnostic_cpu_ns"`
}

func b223WeightSelected(t *testing.T, name string, p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, argument *big.Int) b223WeightedPhase {
	t.Helper()
	b214Metadata(t, ct, p, 0, ct.Degree())
	var field, q, centered, wrap, check big.Int
	field.SetUint64(p.PlaintextModulus())
	q.SetInt64(b214Q)
	phi := b214Phase(p, dec, ct)
	if check.Mul(&phi[0], &field).Sub(&check, argument).Mod(&check, &q).Sign() != 0 {
		t.Fatalf("B223 %s exact weighted phase mismatch", name)
	}
	centered.Set(argument)
	b220Center(&centered, &q)
	wrap.Sub(argument, &centered).Quo(&wrap, &q)
	values := make([]uint64, b214N)
	checkSignedCKKSError(t, bgv.NewEncoder(p).Decode(dec.DecryptNew(ct), values))
	if check.Mod(&centered, &field).Uint64() != values[0] {
		t.Fatalf("B223 %s native decoder and weighted phase disagree", name)
	}
	return b223WeightedPhase{Ciphertext: terminalAttentionWireRecord(t, name, ct), Argument: argument.String(),
		Center: centered.Int64(), Wrap: wrap.String(), Residue: values[0]}
}

func b223WeightedQuotient(t *testing.T, high, low bgv.Parameters, eh, el *bgv.Evaluator, gain, value *rlwe.Ciphertext) (
	tensor, before, after *rlwe.Ciphertext, remainders [][]int64, checks int,
) {
	t.Helper()
	var err error
	tensor, err = eh.MulNew(gain, value)
	checkSignedCKKSError(t, err)
	b214Metadata(t, tensor, high, 1, 2)
	var diag b214Sample
	before, remainders = b214Lower(t, low, tensor, &diag)
	after, err = el.RelinearizeNew(before)
	checkSignedCKKSError(t, err)
	return tensor, before, after, remainders, diag.ExactQuotientCoordinates
}

func b223RelinResidual(p bgv.Parameters, dec *rlwe.Decryptor, before, after *rlwe.Ciphertext) int64 {
	a, b := b214Phase(p, dec, before), b214Phase(p, dec, after)
	return centeredPhaseWord(fieldJetResidue(b[0].Int64()-a[0].Int64(), b214Q), b214Q)
}

// The unwrapped integer argument, including errors at inactive coefficients,
// determines whether the weighted correction survives RNS lowering and decode.
func b223WeightedControls(t *testing.T, d b223Donor, note *b223WeightedNote) (*rlwe.Ciphertext, []int64) {
	t.Helper()
	note.Stage = "original_bad_weighting"
	lo, hi := d.Low, d.High
	eh, el := bgv.NewEvaluator(hi, nil), bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(d.WeightRelin))
	hr, lr := rlwe.NewDecryptor(hi, d.HighSK), rlwe.NewDecryptor(lo, d.LowSK)
	start := mvbCPU(t)
	tensor, before, after, rho, count := b223WeightedQuotient(t, hi, lo, eh, el, d.Gain, d.Value)
	note.CPU[0] = mvbCPU(t) - start
	note.OriginalGainTensor = terminalAttentionWireRecord(t, "original_bad_high_tensor", tensor)
	note.Original = b220CheckProduct(t, hi, lo, hr, lr, tensor, before, after, rho, d.Secret, d.Gain, d.Value, d.Lane,
		d.CarrierErrors, d.Address, 0)
	note.Original.Value = terminalAttentionWireRecord(t, "original_value", d.Value)
	note.Original.Output = terminalAttentionWireRecord(t, "original_bad_weighting", after)
	note.Original.QuotientChecks = count
	if note.Original.Wrapped || note.Original.Actual == note.Original.Expected || note.Original.CorrectionModField == 0 {
		t.Fatal("B223 realized uncorrected output does not isolate a nonzero residue without q wrap")
	}
	note.Stage = "fresh_canonical_weighting"
	field, primeP, modulus := big.NewInt(b223Field), big.NewInt(b214P), hi.RingQ().ModulusAtLevel[1]
	inv := new(big.Int).ModInverse(field, modulus)
	canonical := b214Issue(t, hi, rlwe.NewEncryptor(hi, d.HighSK), d.Chart, new(big.Int).Mul(inv, primeP))
	note.CanonicalGain = terminalAttentionWireRecord(t, "fresh_canonical_chart", canonical)
	gainError, _ := b214Noise(t, b214Phase(hi, hr, canonical), d.Chart, new(big.Int).Mul(inv, primeP), rlwe.DefaultXe)
	valueWords := make([]int64, b214N)
	valueWords[0] = d.Lane.Difference
	valueError, peak := b214Noise(t, b214Phase(hi, hr, d.Value), valueWords, inv, rlwe.DefaultXe)
	note.ValueErrorMax = peak
	for j, e := range valueError {
		valueWords[j] += b223Field * e
	}
	start = mvbCPU(t)
	_, lhs, rhs, canonicalRho, counts := b223WeightedQuotient(t, hi, lo, eh, el, canonical, d.Value)
	note.CPU[1], note.CanonicalQuotients = mvbCPU(t)-start, counts
	squared := make([]int64, b214N)
	for j := range squared {
		squared[j] = b214Coefficient(d.Secret, d.Secret, j)
	}
	phaseRho := canonicalRho[0][0] + b214Coefficient(canonicalRho[1], d.Secret, 0) + b214Coefficient(canonicalRho[2], squared, 0)
	var local, rem big.Int
	local.SetInt64(b214Coefficient(gainError, valueWords, 0)-phaseRho).Mul(&local, field).QuoRem(&local, primeP, &rem)
	if rem.Sign() != 0 {
		t.Fatal("B223 canonical weighted control has no exact centered quotient")
	}
	base := new(big.Int).Add(big.NewInt(b214Coefficient(d.Chart, valueWords, 0)), &local)
	note.CanonicalBefore = b223WeightSelected(t, "fresh_canonical_before_relin", lo, lr, lhs, base)
	final := new(big.Int).Add(base, big.NewInt(b223Field*b223RelinResidual(lo, lr, lhs, rhs)))
	note.CanonicalAfter = b223WeightSelected(t, "fresh_canonical_after_relin", lo, lr, rhs, final)
	if note.CanonicalBefore.Wrap != "0" || note.CanonicalAfter.Wrap != "0" ||
		note.CanonicalBefore.Residue != note.Original.Expected || note.CanonicalAfter.Residue != note.Original.Expected {
		t.Fatal("B223 canonical weighted control fails its residue/no-wrap gate")
	}
	return before, valueWords
}

func b223Correct(t *testing.T, d b223Donor, s b223Sample, remainder *rlwe.Ciphertext, rArgs []int64,
	original *rlwe.Ciphertext, valueWords []int64, note *b223WeightedNote,
) {
	t.Helper()
	note.Stage = "asterisk_low_recode"
	lo, rq := d.Low, d.Low.RingQ()
	lr := rlwe.NewDecryptor(lo, d.LowSK)
	ev := bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(d.WeightRelin))
	w := centeredPhaseWord(ring.ModExp(64, b223Field-2, b223Field), b223Field)
	m := centeredPhaseWord(ring.ModExp(b214P%b223Field, b223Field-2, b223Field), b223Field)
	note.Inverse64, note.InverseP = w, m
	center := func(u, v int64) int64 { return centeredPhaseWord(fieldJetResidue(m*u-w*v, b223Field), b223Field) }
	plus := make([]int64, b214N)
	for j := range plus {
		plus[j] = center(s.PMasks[j], s.VMasks[j])
	}
	body := center(s.PBody, s.VBody+32)
	recode := b223Recode(lo, body, plus)
	for j, poly := range remainder.Value {
		rq.MulScalarThenAdd(poly, fieldJetResidue(w, b214Q), recode.Value[j])
	}
	// Convert independently from plus-LWE sign order to polynomial order.
	masks := make([]int64, b214N)
	masks[0] = plus[0]
	for j := 1; j < b214N; j++ {
		masks[b214N-j] = -plus[j]
	}
	args := make([]int64, b214N)
	p := b214Phase(lo, lr, recode)
	for j := range args {
		a := b214Coefficient(masks, d.Secret, j)
		if j == 0 {
			a += body
			note.AffineArgument = a
		}
		args[j] = a + w*rArgs[j]
		if fieldJetResidue(args[j]-b223Field*p[j].Int64(), b214Q) != 0 {
			t.Fatalf("B223 recoded affine plus remainder phase mismatch at %d", j)
		}
		note.RecodeChecks++
		note.RecodeArgumentMax = max(note.RecodeArgumentMax, b214Abs(args[j]))
	}
	note.RecodeArgument = args[0]
	if fieldJetResidue(args[0], b223Field) != fieldJetResidue(m*s.Eta, b223Field) {
		t.Fatal("B223 protected correction does not give m eta at coefficient zero")
	}
	value := bgv.NewCiphertext(lo, 1, 0)
	value.MetaData = d.Value.MetaData.CopyNew()
	for i, highPart := range d.Value.Value {
		copy(value.Value[i].Coeffs[0], highPart.Coeffs[0])
	}
	b214Metadata(t, value, lo, 0, 1)
	note.RestrictedValue = terminalAttentionWireRecord(t, "original_qp_value_restricted_to_q", value)
	p = b214Phase(lo, lr, value)
	for j, arg := range valueWords {
		if fieldJetResidue(arg-b223Field*p[j].Int64(), b214Q) != 0 {
			t.Fatalf("B223 retained encrypted value phase mismatch at %d", j)
		}
		note.ValuePhaseChecks++
	}
	note.Stage = "paid_weighted_correction"
	start := mvbCPU(t)
	correction, err := ev.MulNew(recode, value)
	checkSignedCKKSError(t, err)
	candidate, err := ev.SubNew(original, correction)
	checkSignedCKKSError(t, err)
	note.CPU[2] = mvbCPU(t) - start
	var constant, dense, a, b, word big.Int
	constant.Mul(a.SetInt64(args[0]), b.SetInt64(valueWords[0]))
	for j := 1; j < b214N; j++ {
		word.Mul(a.SetInt64(args[j]), b.SetInt64(valueWords[b214N-j]))
		dense.Sub(&dense, &word)
	}
	note.CorrectionConstant, note.CorrectionAmbient = constant.String(), dense.String()
	corrArg := new(big.Int).Add(&constant, &dense)
	note.Correction = b223WeightSelected(t, "paid_weighted_correction", lo, lr, correction, corrArg)
	before, ok := new(big.Int).SetString(note.Original.DecoderArgument, 10)
	if !ok {
		t.Fatal("B223 missing exact uncorrected argument")
	}
	before.Sub(before, big.NewInt(b223Field*note.Original.RelinResidual)).Sub(before, corrArg)
	note.CandidateBefore = b223WeightSelected(t, "corrected_before_relin", lo, lr, candidate, before)
	if note.CandidateBefore.Wrap != "0" || note.CandidateBefore.Residue != note.Original.Expected {
		t.Fatal("B223 paid correction wraps or does not recover the intended field residue before relin")
	}
	note.Stage, start = "paid_corrected_relinearization", mvbCPU(t)
	after, err := ev.RelinearizeNew(candidate)
	checkSignedCKKSError(t, err)
	note.CPU[3] = mvbCPU(t) - start
	note.CandidateRelinError = b223RelinResidual(lo, lr, candidate, after)
	final := new(big.Int).Add(before, big.NewInt(b223Field*note.CandidateRelinError))
	note.CandidateAfter = b223WeightSelected(t, "corrected_after_relin", lo, lr, after, final)
	if note.CandidateAfter.Wrap != "0" || note.CandidateAfter.Residue != note.CanonicalAfter.Residue || note.CandidateAfter.Residue != note.Original.Expected {
		t.Fatal("B223 corrected native output fails its residue/no-wrap gate")
	}
	note.Stage = "expected_weighted_field_residue"
}

func b223ExactAddresses(t *testing.T) map[string]any {
	t.Helper()
	table := b223PhysicalTable()
	for r := range 64 {
		sigma, ell := b223WordRotate(table, 16*r, 0), b223WordRotate(table, 16*r, 1)
		if sigma*ell+16*(1-sigma) != int64(r) {
			t.Fatalf("B223 signed table law at %d", r)
		}
	}
	// A legal guarded nonzero remainder witness independent of the fresh draw.
	// u0=1 and all mask words zero imply eta=1, v=k=0 and r=32.
	canonicalDelta := ring.ModExp(b214P%b223Field, b223Field-2, b223Field)
	if canonicalDelta == 0 || b191NearestEven(64, b214P) != 0 {
		t.Fatal("B223 fixed legal nonzero remainder witness")
	}
	return map[string]any{"address_pairs": 64, "witness_p_body": 1, "witness_eta": 1,
		"witness_difference": 1, "witness_v": 0, "witness_k": 0, "witness_r": 32, "witness_delta_mod_t": canonicalDelta}
}

func TestBatch223SignedTable(t *testing.T) { b223ExactAddresses(t) }

func TestBatch223ProtectedRemainder(t *testing.T) {
	fixture, qk := os.Getenv("MOLLU_B223_FIXTURE"), os.Getenv("MOLLU_B223_QK")
	path, source := os.Getenv("MOLLU_B223_RECEIPT"), os.Getenv("MOLLU_B223_SOURCE")
	if fixture == "" && qk == "" && path == "" && source == "" {
		t.Skip("requires pinned B220 donor fixtures and fresh B223 receipt")
	}
	if fixture == "" || qk == "" || path == "" || len(source) != 40 || runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("B223 missing frozen source, fixtures, fresh receipt, or worker environment")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var donor b223DonorNote
	var carry b223CarryNote
	var weighted b223WeightedNote
	stage := "donor"
	receipt := map[string]any{
		"schema": "mollu/batch-223/protected-remainder/v1", "source_revision": source,
		"binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(),
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "lattigo": "v6.2.0",
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"timing_class": "diagnostic_correctness", "target_weight": b214Weight, "key_draws": 1,
		"n": b214N, "q": uint64(b214Q), "p": uint64(b214P), "b220_aux": uint64(b220Aux), "t": b223Field,
		"error_distribution": rlwe.DefaultXe, "donor": &donor, "carry": &carry, "weighted": &weighted,
	}
	t.Cleanup(func() {
		receipt["execution_ok"], receipt["last_stage"] = !t.Failed(), stage
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		if err := encoder.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := file.Close(); err != nil {
			t.Error(err)
		}
	})
	receipt["exact_reference"] = b223ExactAddresses(t)
	d := b223RunDonor(t, fixture, qk, &donor)
	stage = "weighted_controls"
	wrong, values := b223WeightedControls(t, d, &weighted)
	stage = "protected_remainder"
	s, r, args := b223Carry(t, d, &carry)
	if weighted.Original.RawReadoutError != fmt.Sprint(s.Eta) {
		t.Fatal("B223 two independent raw chart error derivations disagree")
	}
	stage = "corrected_weighting"
	b223Correct(t, d, s, r, args, wrong, values, &weighted)
	stage = "complete"
}
