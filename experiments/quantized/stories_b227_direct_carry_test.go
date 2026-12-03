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

const (
	b227Strands = 4
	b227Degree  = b227Strands * b214N
	b227Turn    = 2 * b227Degree
)

type b227CarryNote struct {
	Stage          string                  `json:"last_stage"`
	Raw            b223CarryNote           `json:"independent_B223_sample"`
	Address        int                     `json:"full_signed_address_mod_4096"`
	AddressWords   string                  `json:"signed_torus_public_words_sha256"`
	Carry          int64                   `json:"true_guarded_carry"`
	Selectors      terminalAttentionWire   `json:"native_signed_selector_bank"`
	TraceKeys      []terminalAttentionWire `json:"constant_trace_keys"`
	Products       int                     `json:"signed_external_products"`
	TraceCalls     int                     `json:"constant_trace_galois_actions"`
	Strands        [4]b223PhaseNote        `json:"four_rotated_strands"`
	ProjectedCarry b223PhaseNote           `json:"direct_projected_carry"`
	CPU            [3]int64                `json:"setup_rotor_trace_diagnostic_cpu_ns"`
}

type b227WeightNote struct {
	Stage               string                `json:"last_stage"`
	RNSQuotients        int                   `json:"rns_limb_quotients_checked"`
	ExactQuotientPhases int                   `json:"degree_one_phase_quotients_checked"`
	Quotient            terminalAttentionWire `json:"degree_one_raw_quotient"`
	SelectedQuotient    int64                 `json:"quotient_at_zero"`
	MaximumOtherCarry   int64                 `json:"max_abs_off_constant_raw_carry"`
	CorrectedGain       b223PhaseNote         `json:"q_gain_after_adding_direct_carry"`
	ValueWire           terminalAttentionWire `json:"same_encrypted_q_limb_value"`
	ValueChecks         int                   `json:"value_prefix_phase_checks"`
	ValueError          int64                 `json:"value_native_error_peak"`
	Before              b223WeightedPhase     `json:"selected_before_relin"`
	After               b223WeightedPhase     `json:"selected_after_relin"`
	Expected            uint64                `json:"expected_field_residue"`
	Diagonal            string                `json:"weighted_constant_term"`
	OffConstant         string                `json:"weighted_off_constant_term"`
	RelinResidual       int64                 `json:"weighted_relin_phase_error"`
	PreparedGain        b223PhaseNote         `json:"prepared_same_value_gain"`
	PreparedBefore      b223WeightedPhase     `json:"prepared_before_relin"`
	PreparedAfter       b223WeightedPhase     `json:"prepared_after_relin"`
	CPU                 [4]int64              `json:"lower_tensor_relin_prepared_diagnostic_cpu_ns"`
}

func b227Table(t *testing.T) []int64 {
	t.Helper()
	table := make([]int64, b227Degree)
	var occupied [b227Degree]bool
	count, shared := 0, 0
	for k := int64(-16); k <= 16; k++ {
		for r := int64(-27); r <= 27; r++ {
			v := 64*k + r
			site := int(v) & (b227Turn - 1)
			coefficient, expected := site&(b227Degree-1), k
			if site >= b227Degree {
				expected = -expected
			}
			if occupied[coefficient] {
				if table[coefficient] != expected {
					t.Fatal("B227 inconsistent antipodal carry")
				}
				shared++
			}
			table[coefficient], occupied[coefficient] = expected, true
			count++
		}
	}
	if count != 1815 || shared != 55 {
		t.Fatal("B227 exact carry chart changed")
	}
	return table
}

// The logical ring is Y^2048+1 with X=Y^4. Find the source strand
// and base-ring monomial for an output strand under multiplication by Y^power.
func b227Source(output, power int) (source, exponent int) {
	source = (output - power) & (b227Strands - 1)
	exponent = ((source + power - output) / b227Strands) & (2*b214N - 1)
	return
}

func TestBatch227DirectCarryGeometry(t *testing.T) {
	table := b227Table(t)
	boundary := int64((b214P - 1) / 2)
	v := 2*b191NearestEven(64*boundary, b214P) + b191NearestEven(64, b214P)
	if 2*boundary+1 != b214P || v != 64 || b223WordRotate(table, int(v), 0) != 1 {
		t.Fatal("B227 legal nonzero carry witness changed")
	}
	for k := int64(-16); k <= 16; k++ {
		for r := int64(-27); r <= 27; r++ {
			if b223WordRotate(table, int(k*64+r), 0) != k {
				t.Fatal("B227 transparent direct carry table mismatch")
			}
		}
	}
	for shift := -b227Degree; shift < b227Degree; shift++ {
		for i := range b227Strands {
			lane, exponent := b227Source(i, shift)
			for _, row := range []int{0, 1, b214N - 1} {
				logical := (4*row + i - shift) & (b227Turn - 1)
				phys := (row - exponent) & (2*b214N - 1)
				if 4*phys+lane != logical {
					t.Fatalf("B227 signed source mismatch at strand %d, rotation %d, row %d", i, shift, row)
				}
			}
		}
	}
}

func b227Carry(t *testing.T, d b223Donor, note *b227CarryNote) (*rlwe.Ciphertext, []int64) {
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
		t.Fatal("B227 full torus address or guarded carry remainder failed")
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
				t.Fatal("B227 signed selector serialization mismatch")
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
	ev := bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(d.WeightRelin, traceKeys...))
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
		t.Fatal("B227 signed product schedule changed")
	}
	dec := rlwe.NewDecryptor(lo, d.LowSK)
	for lane, encrypted := range state {
		wanted := make([]int64, b214N)
		for row := range wanted {
			wanted[row] = b223WordRotate(table, note.Address, b227Strands*row+lane)
		}
		b223LiftStage(t, fmt.Sprintf("rotated_strand_%d", lane), lo, dec, encrypted, wanted, &note.Strands[lane])
	}

	note.Stage, start = "direct_constant_projection", mvbCPU(t)
	carry := state[0].CopyNew()
	checkSignedCKKSError(t, ev.Trace(state[0], 0, carry))
	note.CPU[2], note.TraceCalls = mvbCPU(t)-start, len(gal)
	if note.TraceCalls != 9 {
		t.Fatal("B227 constant projection schedule changed")
	}
	want := make([]int64, b214N)
	want[0] = sample.K
	argument := b223LiftStage(t, "direct_carry", lo, dec, carry, want, &note.ProjectedCarry)
	note.Stage = "exact_direct_carry"
	return carry, argument
}

func b227Quotient(t *testing.T, d b223Donor, note *b227WeightNote) (*rlwe.Ciphertext, [][]int64, *rlwe.Ciphertext) {
	t.Helper()
	lo, hi := d.Low, d.High
	rq, rp := lo.RingQ(), lo.RingP()
	base := ring.NewBasisExtender(rq, rp)
	primeInverse := ring.ModExp(b214P%b214Q, b214Q-2, b214Q)
	start := mvbCPU(t)
	raw := d.Gain.CopyNew()
	low := bgv.NewCiphertext(lo, 1, 0)
	*low.MetaData = *raw.MetaData
	for i, word := range raw.Value {
		hi.RingQ().MulScalar(word, lo.PlaintextModulus(), word)
		base.ModDownQPtoQNTT(0, 0, ring.Poly{Coeffs: word.Coeffs[:1]}, ring.Poly{Coeffs: word.Coeffs[1:]}, low.Value[i])
	}
	note.CPU[0] = mvbCPU(t) - start
	b214Metadata(t, low, lo, 0, 1)
	rho := make([][]int64, 2)
	for i, word := range raw.Value {
		qin, pin, qout := rq.NewPoly(), rp.NewPoly(), rq.NewPoly()
		rq.INTT(ring.Poly{Coeffs: word.Coeffs[:1]}, qin)
		rp.INTT(ring.Poly{Coeffs: word.Coeffs[1:]}, pin)
		rq.INTT(low.Value[i], qout)
		rho[i] = make([]int64, b214N)
		for j, residue := range pin.Coeffs[0] {
			r := centeredPhaseWord(residue, b214P)
			rho[i][j] = r
			want := fieldMulMod(fieldJetResidue(int64(qin.Coeffs[0][j])-r, b214Q), primeInverse, b214Q)
			if qout.Coeffs[0][j] != want {
				t.Fatalf("B227 degree-one exact quotient at part %d and coefficient %d", i, j)
			}
			note.RNSQuotients++
		}
	}
	note.Quotient = terminalAttentionWireRecord(t, "raw_degree_one_quotient", low)
	return low, rho, raw
}

func b227Weighted(t *testing.T, d b223Donor, carry *rlwe.Ciphertext, args []int64, trueCarry int64, note *b227WeightNote) {
	t.Helper()
	note.Stage = "degree_one_raw_quotient"
	lo, hi := d.Low, d.High
	lr, hr := rlwe.NewDecryptor(lo, d.LowSK), rlwe.NewDecryptor(hi, d.HighSK)
	tPlain := int64(lo.PlaintextModulus())
	primeP := big.NewInt(b214P)
	qCT, rho, raw := b227Quotient(t, d, note)
	lowPhase := b214Phase(lo, lr, qCT)
	highPhase := b214Phase(hi, hr, raw)
	gainArgs := make([]int64, b214N)
	for i := range gainArgs {
		z := rho[0][i] + b214Coefficient(rho[1], d.Secret, i)
		var quotient, remainder big.Int
		quotient.Sub(&highPhase[i], big.NewInt(z)).QuoRem(&quotient, primeP, &remainder)
		if remainder.Sign() != 0 || !quotient.IsInt64() || fieldJetResidue(quotient.Int64()-lowPhase[i].Int64(), b214Q) != 0 {
			t.Fatalf("B227 exact quotient phase mismatch at coefficient %d", i)
		}
		unwrapped := quotient.Int64()
		if i == 0 {
			note.SelectedQuotient = unwrapped
			if unwrapped != d.Chart[0]-trueCarry {
				t.Fatal("B227 raw quotient is inconsistent with the native guarded carry")
			}
		} else {
			note.MaximumOtherCarry = max(note.MaximumOtherCarry, b214Abs(d.Chart[i]-unwrapped))
		}
		gainArgs[i] = unwrapped + args[i]
		note.ExactQuotientPhases++
	}
	note.Stage = "add_canonical_direct_carry"
	rq := lo.RingQ()
	inv := ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q)
	for i, component := range qCT.Value {
		rq.MulScalar(component, inv, component)
		rq.Add(component, carry.Value[i], component)
	}
	b223ReadArguments(t, "q_gain_with_direct_carry", lo, lr, qCT, gainArgs, d.Chart, &note.CorrectedGain)
	if note.CorrectedGain.Wrap != 0 || note.CorrectedGain.Actual != fieldJetResidue(d.Chart[0], lo.PlaintextModulus()) {
		t.Fatal("B227 corrected selected gain is wrong")
	}

	note.Stage = "retain_same_value_q_limb"
	value := bgv.NewCiphertext(lo, 1, 0)
	*value.MetaData = *d.Value.MetaData
	for i, word := range d.Value.Value {
		copy(value.Value[i].Coeffs[0], word.Coeffs[0])
	}
	note.ValueWire = terminalAttentionWireRecord(t, "q_limb_of_original_qp_value", value)
	valueHigh, valueLow := b214Phase(hi, hr, d.Value), b214Phase(lo, lr, value)
	var lowDiff big.Int
	q := big.NewInt(b214Q)
	for i := range valueLow {
		if lowDiff.Sub(&valueHigh[i], &valueLow[i]).Mod(&lowDiff, q).Sign() != 0 {
			t.Fatalf("B227 incompatible value Q restriction at coefficient %d", i)
		}
		note.ValueChecks++
	}
	valueWords := make([]int64, b214N)
	valueWords[0] = d.Lane.Difference
	valueError, peak := b214Noise(t, valueHigh, valueWords, new(big.Int).ModInverse(big.NewInt(tPlain), hi.RingQ().ModulusAtLevel[1]), rlwe.DefaultXe)
	note.ValueError = peak
	for i, e := range valueError {
		valueWords[i] += tPlain * e
	}
	product := func(ga []int64) (*big.Int, *big.Int, *big.Int) {
		constant := new(big.Int).Mul(big.NewInt(ga[0]), big.NewInt(valueWords[0]))
		var term, off big.Int
		for j := 1; j < b214N; j++ {
			term.SetInt64(ga[j]).Mul(&term, big.NewInt(valueWords[b214N-j]))
			off.Sub(&off, &term)
		}
		return new(big.Int).Add(constant, &off), constant, &off
	}

	note.Stage = "actual_q_product"
	ev := bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(d.WeightRelin))
	time := mvbCPU(t)
	before, err := ev.MulNew(qCT, value)
	checkSignedCKKSError(t, err)
	note.CPU[1] = mvbCPU(t) - time
	base, constant, off := product(gainArgs)
	note.Diagonal, note.OffConstant = constant.String(), off.String()
	time = mvbCPU(t)
	after, err := ev.RelinearizeNew(before)
	checkSignedCKKSError(t, err)
	note.CPU[2] = mvbCPU(t) - time
	note.Before = b223WeightSelected(t, "direct_carry_q_product", lo, lr, before, base)
	note.RelinResidual = b223RelinResidual(lo, lr, before, after)
	note.After = b223WeightSelected(t, "direct_carry_q_product_relinearized", lo, lr, after,
		new(big.Int).Add(base, big.NewInt(tPlain*note.RelinResidual)))
	note.Expected = fieldJetResidue(d.Chart[0]*d.Lane.Difference, lo.PlaintextModulus())

	note.Stage = "prepared_q_gain_same_value"
	time = mvbCPU(t)
	pt := bgv.NewPlaintext(lo, 0)
	pt.IsBatched = false
	packedRaiseCentered(rq, d.Chart, pt.Value)
	rq.MulScalar(pt.Value, inv, pt.Value)
	control, err := rlwe.NewEncryptor(lo, d.LowSK).EncryptNew(pt)
	checkSignedCKKSError(t, err)
	cBefore, err := ev.MulNew(control, value)
	checkSignedCKKSError(t, err)
	cAfter, err := ev.RelinearizeNew(cBefore)
	checkSignedCKKSError(t, err)
	note.CPU[3] = mvbCPU(t) - time
	canonical := b223LiftStage(t, "prepared_q_gain", lo, lr, control, d.Chart, &note.PreparedGain)
	cBase, _, _ := product(canonical)
	note.PreparedBefore = b223WeightSelected(t, "prepared_q_product", lo, lr, cBefore, cBase)
	note.PreparedAfter = b223WeightSelected(t, "prepared_q_product_relinearized", lo, lr, cAfter,
		new(big.Int).Add(cBase, big.NewInt(tPlain*b223RelinResidual(lo, lr, cBefore, cAfter))))
	if note.PreparedBefore.Wrap != "0" || note.PreparedAfter.Wrap != "0" || note.PreparedBefore.Residue != note.Expected || note.PreparedAfter.Residue != note.Expected {
		t.Fatal("B227 prepared same-value control violates the selected q product contract")
	}
	if note.Before.Wrap != "0" || note.After.Wrap != "0" || note.Before.Residue != note.Expected || note.After.Residue != note.Expected {
		t.Fatal("B227 q-only direct carry weighted output failed the selected no-wrap and residue contract")
	}
	note.Stage = "qualified_selected_weighted_head"
}

func TestBatch227NativeDirectCarry(t *testing.T) {
	fixture, qk := os.Getenv("MOLLU_B227_FIXTURE"), os.Getenv("MOLLU_B227_QK")
	path, source := os.Getenv("MOLLU_B227_RECEIPT"), os.Getenv("MOLLU_B227_SOURCE")
	if fixture == "" && qk == "" && path == "" && source == "" {
		t.Skip("requires pinned B220 donor fixtures and fresh B227 receipt")
	}
	if fixture == "" || qk == "" || path == "" || len(source) != 40 || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B227 missing frozen source, fixtures, fresh receipt or worker environment")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var donor b223DonorNote
	var rotor b227CarryNote
	var weight b227WeightNote
	stage := "protected_F40_donor"
	receipt := map[string]any{
		"schema": "mollu/batch-227/native-direct-carry/v1", "source_revision": source,
		"binary_sha256": complexPanelFileHash(t, exe), "new_test_sha256": complexPanelFileHash(t, "stories_b227_direct_carry_test.go"),
		"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS, "lattigo": "v6.2.0",
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"timing_class": "diagnostic_correctness", "target_weight": b214Weight, "key_draws": 1,
		"physical_degree": b214N, "logical_degree": b227Degree, "q": uint64(b214Q), "p": uint64(b214P), "t": b223Field,
		"sampling_error": rlwe.DefaultXe, "donor": &donor, "carry": &rotor, "weighted": &weight,
	}
	t.Cleanup(func() {
		receipt["execution_ok"], receipt["first_incomplete_stage"] = !t.Failed(), stage
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		if err := encoder.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := file.Close(); err != nil {
			t.Error(err)
		}
	})
	d := b223RunDonor(t, fixture, qk, &donor)
	stage = "direct_carry"
	carry, args := b227Carry(t, d, &rotor)
	stage = "aligned_weighted_head"
	b227Weighted(t, d, carry, args, rotor.Carry, &weight)
	stage = "none"
}
