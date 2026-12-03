package quantized

import (
	"crypto/sha256"
	"fmt"
	"math/big"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b223Sample struct {
	PBody  int64
	PMasks []int64
	VBody  int64
	VMasks []int64
	Torus  []uint64
	R      int64
	K      int64
	Eta    int64
}

type b223PhaseNote struct {
	Wire        terminalAttentionWire `json:"ciphertext"`
	Expected    int64                 `json:"expected_constant"`
	Argument    int64                 `json:"unwrapped_constant"`
	Actual      uint64                `json:"decoded_constant"`
	Wrap        int64                 `json:"constant_q_wrap"`
	MaxArgument int64                 `json:"maximum_abs_unwrapped_argument"`
	Wrapped     int                   `json:"wrapped_coordinates"`
	Mismatches  int                   `json:"field_mismatches"`
}

type b223CarryNote struct {
	PBody          int64                   `json:"centered_p_body"`
	VBody          int64                   `json:"rounded_body"`
	MaxTerm        int64                   `json:"max_abs_p_public_word"`
	SampleSHA      string                  `json:"torus_public_words_sha256"`
	Z              int64                   `json:"lifted_integer_phase"`
	V              int64                   `json:"rounded_integer_phase"`
	K              int64                   `json:"center_carry"`
	R              int64                   `json:"remainder"`
	Eta            int64                   `json:"raw_chart_phase_error"`
	RoundingDefect int64                   `json:"rounding_defect_pv_minus_64z"`
	Guard          bool                    `json:"guarded_raw_eta"`
	PhaseTorus     string                  `json:"torus_phase_hex"`
	Selectors      terminalAttentionWire   `json:"native_signed_selector_bank"`
	TraceKeys      []terminalAttentionWire `json:"shared_two_trace_keys"`
	Switches       int                     `json:"remainder_external_products"`
	TraceCalls     int                     `json:"trace_galois_actions"`
	RingT          int                     `json:"plaintext_ring_degree"`
	Rotor          b223PhaseNote           `json:"rotor_full_table"`
	Taps           [2]b223PhaseNote        `json:"projected_taps"`
	Remainder      b223PhaseNote           `json:"remainder_projection"`
	Stage          string                  `json:"last_phase_stage"`
	CPU            [4]int64                `json:"setup_rotor_taps_compose_diagnostic_cpu_ns"`
}

func b223ReadSample(t *testing.T, donor b223Donor, note *b223CarryNote) b223Sample {
	t.Helper()
	r := donor.High.RingQ()
	field := donor.High.PlaintextModulus()
	coeff := r.NewPoly()
	pWords := [2][]int64{make([]int64, b214N), make([]int64, b214N)}
	for i, component := range donor.Gain.Value {
		r.INTT(component, coeff)
		for j, elem := range coeff.Coeffs[1] {
			pWords[i][j] = centeredPhaseWord(fieldMulMod(elem, field, b214P), b214P)
			note.MaxTerm = max(note.MaxTerm, b214Abs(pWords[i][j]))
		}
	}
	out := b223Sample{PBody: pWords[0][0], PMasks: make([]int64, b214N), VMasks: make([]int64, b214N), Torus: make([]uint64, b214N+1)}
	out.VBody = b191NearestEven(64*out.PBody, b214P)
	out.Torus[0] = uint64(out.VBody+32) << 58
	note.PBody, note.VBody, note.Z, note.V = out.PBody, out.VBody, out.PBody, out.VBody
	torus := out.Torus[0]
	for i, secret := range donor.Secret {
		word := pWords[1][0]
		if i != 0 {
			word = -pWords[1][b214N-i]
		}
		out.PMasks[i], out.VMasks[i] = word, b191NearestEven(64*word, b214P)
		out.Torus[i+1] = uint64(out.VMasks[i]) << 58
		note.Z += secret * word
		note.V += secret * out.VMasks[i]
		torus += uint64(secret) * out.Torus[i+1]
	}
	phase := b214Phase(donor.High, rlwe.NewDecryptor(donor.High, donor.HighSK), donor.Gain)
	var chartError, chartSignal big.Int
	chartSignal.Mul(big.NewInt(b214P), big.NewInt(donor.Chart[0]))
	chartError.Mul(&phase[0], new(big.Int).SetUint64(field)).Sub(&chartError, &chartSignal)
	b220Center(&chartError, r.ModulusAtLevel[1])
	if !chartError.IsInt64() {
		t.Fatal("B223 exact raw chart error outside signed word")
	}
	out.Eta = chartError.Int64()
	note.Eta = out.Eta
	note.Guard = b214Abs(out.Eta) <= b214P/6
	publicWords := make([]int64, len(out.Torus))
	for i, word := range out.Torus {
		publicWords[i] = int64(word)
	}
	note.SampleSHA = b219Words(publicWords)
	if !note.Guard || (note.Z-out.Eta)%b214P != 0 {
		t.Fatal("B223 actual raw chart phase fails the strict B222 guarded-lift condition")
	}
	out.K = (note.Z - out.Eta) / b214P
	out.R = int64(torus >> 58)
	note.K, note.R = out.K, out.R
	note.PhaseTorus = fmt.Sprintf("%016x", torus)
	note.RoundingDefect = b214P*note.V - 64*note.Z
	if torus != uint64(out.R)<<58 || out.R != int64(uint64(note.V+32)&63) ||
		2*b214Abs(note.RoundingDefect) > 33*b214P || 2*b214Abs(note.V-64*out.K) >= 64 ||
		note.V+32-out.R != 64*out.K {
		t.Fatal("B223 exact torus rounding or guarded carry relation")
	}
	return out
}

func b223Monomial(r *ring.Ring, exponent int) ring.Poly {
	poly := r.NewMonomialXi(exponent & (2*r.N() - 1))
	r.NTT(poly, poly)
	r.MForm(poly, poly)
	return poly
}

func b223WordRotate(words []int64, power, at int) int64 {
	n := len(words)
	i := (at + power) & (2*n - 1)
	if i >= n {
		return -words[i-n]
	}
	return words[i]
}

func b223PhysicalTable() []int64 {
	words := make([]int64, b214N)
	for i := range 32 {
		words[16*i], words[16*i+1] = 1, int64(i)
	}
	return words
}

func b223Recode(p bgv.Parameters, body int64, plusMasks []int64) *rlwe.Ciphertext {
	out := bgv.NewCiphertext(p, 1, 0)
	out.IsBatched = false
	r := p.RingQ()
	packedRaiseCentered(r, []int64{body}, out.Value[0])
	masks := make([]int64, r.N())
	masks[0] = plusMasks[0]
	for i := 1; i < len(masks); i++ {
		masks[r.N()-i] = -plusMasks[i]
	}
	packedRaiseCentered(r, masks, out.Value[1])
	inv := ring.ModExp(p.PlaintextModulus(), b214Q-2, b214Q)
	for _, component := range out.Value {
		r.MulScalar(component, inv, component)
	}
	return out
}

func b223ReadArguments(t *testing.T, stage string, p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext,
	args, want []int64, note *b223PhaseNote,
) {
	t.Helper()
	b214Metadata(t, ct, p, 0, ct.Degree())
	note.Wire = terminalAttentionWireRecord(t, stage, ct)
	note.Expected, note.Argument = want[0], args[0]
	seen := make([]uint64, b214N)
	checkSignedCKKSError(t, bgv.NewEncoder(p).Decode(dec.DecryptNew(ct), seen))
	native := b214Phase(p, dec, ct)
	for j, arg := range args {
		field := p.PlaintextModulus()
		if fieldJetResidue(arg-native[j].Int64()*int64(field), b214Q) != 0 {
			t.Fatalf("B223 %s unwrapped phase model disagrees at coefficient %d", stage, j)
		}
		center := centeredPhaseWord(fieldJetResidue(arg, b214Q), b214Q)
		if seen[j] != fieldJetResidue(center, field) {
			t.Fatalf("B223 %s native decoder disagrees at coefficient %d", stage, j)
		}
		note.MaxArgument = max(note.MaxArgument, b214Abs(arg))
		if j == 0 {
			note.Actual, note.Wrap = seen[0], (arg-center)/b214Q
		}
		if center != arg {
			note.Wrapped++
		}
		if seen[j] != fieldJetResidue(want[j], field) {
			note.Mismatches++
		}
	}
}

func b223LiftStage(t *testing.T, stage string, p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext,
	want []int64, note *b223PhaseNote,
) []int64 {
	t.Helper()
	phi := b214Phase(p, dec, ct)
	inv := ring.ModExp(p.PlaintextModulus(), b214Q-2, b214Q)
	arguments := make([]int64, b214N)
	for j, w := range want {
		canonical := fieldMulMod(fieldJetResidue(w, b214Q), inv, b214Q)
		err := centeredPhaseWord(fieldJetResidue(phi[j].Int64()-int64(canonical), b214Q), b214Q)
		arguments[j] = w + int64(p.PlaintextModulus())*err
	}
	b223ReadArguments(t, stage, p, dec, ct, arguments, want, note)
	if note.Wrapped != 0 || note.Mismatches != 0 {
		t.Fatalf("B223 %s observed %d wraps and %d wrong coefficients", stage, note.Wrapped, note.Mismatches)
	}
	return arguments
}

// b223Carry converts the actual raw chart P limb. The returned ciphertext
// encrypts r at coefficient zero. The sample words are public ciphertext data.
func b223Carry(t *testing.T, donor b223Donor, note *b223CarryNote) (b223Sample, *rlwe.Ciphertext, []int64) {
	t.Helper()
	note.Stage = "raw_p_limb"
	sample := b223ReadSample(t, donor, note)
	lo, rq := donor.Low, donor.Low.RingQ()
	note.RingT = lo.RingT().N()
	start := mvbCPU(t)
	issuer := rgsw.NewEncryptor(lo, donor.LowSK)
	var keys [b214N][2]*rgsw.Ciphertext
	hash := sha256.New()
	var bytes int64
	for i, s := range donor.Secret {
		for j, sign := range []int64{1, -1} {
			bit := int64(0)
			if s == sign {
				bit = 1
			}
			key := fieldRGSW(t, lo, issuer, bit)
			n, err := key.WriteTo(hash)
			checkSignedCKKSError(t, err)
			if n != int64(key.BinarySize()) {
				t.Fatal("B223 signed key serialization")
			}
			keys[i][j], bytes = key, bytes+n
		}
	}
	note.Selectors = terminalAttentionWire{Operation: "signed_h32_qp_rgsw", Bytes: bytes, SHA: fmt.Sprintf("%x", hash.Sum(nil))}
	gal := rlwe.GaloisElementsForTrace(lo, 0)
	traceKeys := rlwe.NewKeyGenerator(lo).GenGaloisKeysNew(gal, donor.LowSK)
	for _, key := range traceKeys {
		note.TraceKeys = append(note.TraceKeys, terminalAttentionWireRecord(t, fmt.Sprintf("constant_trace_%d", key.GaloisElement), key))
	}
	eval := bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(donor.WeightRelin, traceKeys...))
	ext := rgsw.NewEvaluator(lo, nil)
	note.CPU[0] = mvbCPU(t) - start

	note.Stage, start = "signed_rotor", mvbCPU(t)
	var monos [64]ring.Poly
	for i := range monos {
		monos[i] = b223Monomial(rq, 16*i)
	}
	ct := bgv.NewCiphertext(lo, 1, 0)
	ct.IsBatched = false
	table := b223PhysicalTable()
	packedRaiseCentered(rq, table, ct.Value[0])
	rq.MulScalar(ct.Value[0], ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q), ct.Value[0])
	body := int(sample.Torus[0] >> 58)
	rq.MulCoeffsMontgomery(ct.Value[0], monos[-body&63], ct.Value[0])
	next, diff, delta := ct.CopyNew(), ct.CopyNew(), ct.CopyNew()
	for i, torus := range sample.Torus[1:] {
		digit := int(torus >> 58)
		next.Copy(ct)
		for j, power := range []int{-digit, digit} {
			for k, word := range ct.Value {
				rq.MulCoeffsMontgomery(word, monos[power&63], diff.Value[k])
				rq.Sub(diff.Value[k], word, diff.Value[k])
			}
			ext.ExternalProduct(diff, keys[i][j], delta)
			for k, word := range delta.Value {
				rq.Add(next.Value[k], word, next.Value[k])
			}
			note.Switches++
		}
		ct, next = next, ct
	}
	note.CPU[1] = mvbCPU(t) - start
	dec := rlwe.NewDecryptor(lo, donor.LowSK)
	wanted := make([]int64, b214N)
	for i := range wanted {
		wanted[i] = b223WordRotate(table, 16*int(sample.R), i)
	}
	b223LiftStage(t, "signed_rotor", lo, dec, ct, wanted, &note.Rotor)

	note.Stage, start = "constant_taps", mvbCPU(t)
	projected := [2]*rlwe.Ciphertext{ct.CopyNew(), ct.CopyNew()}
	shifted := ct.CopyNew()
	monomial := b223Monomial(rq, -1)
	for i, part := range ct.Value {
		rq.MulCoeffsMontgomery(part, monomial, shifted.Value[i])
	}
	checkSignedCKKSError(t, eval.Trace(ct, 0, projected[0]))
	checkSignedCKKSError(t, eval.Trace(shifted, 0, projected[1]))
	note.TraceCalls, note.CPU[2] = 2*len(gal), mvbCPU(t)-start
	var tapArguments [2][]int64
	for i, enc := range projected {
		ideal := make([]int64, b214N)
		ideal[0] = wanted[i]
		tapArguments[i] = b223LiftStage(t, fmt.Sprintf("tap_%d", i), lo, dec, enc, ideal, &note.Taps[i])
	}

	note.Stage, start = "composed_remainder", mvbCPU(t)
	degTwo, err := eval.MulNew(projected[0], projected[1])
	checkSignedCKKSError(t, err)
	for i, part := range projected[0].Value {
		rq.MulScalarThenAdd(part, fieldJetResidue(-16, b214Q), degTwo.Value[i])
	}
	inv := ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q)
	rq.AddScalar(degTwo.Value[0], fieldMulMod(16, inv, b214Q), degTwo.Value[0])
	remainder, err := eval.RelinearizeNew(degTwo)
	checkSignedCKKSError(t, err)
	note.CPU[3] = mvbCPU(t) - start
	before, after := b214Phase(lo, dec, degTwo), b214Phase(lo, dec, remainder)
	field := int64(lo.PlaintextModulus())
	bound := new(big.Int).Mul(big.NewInt(note.Taps[0].MaxArgument), big.NewInt(note.Taps[1].MaxArgument))
	bound.Mul(bound, big.NewInt(b214N)).Add(bound, big.NewInt(16*note.Taps[0].MaxArgument+field*(b214Q/2)+16))
	if !bound.IsInt64() {
		t.Fatal("B223 dense centered-argument reference exceeds signed-word verification envelope")
	}
	args := make([]int64, b214N)
	for i := range args {
		change := centeredPhaseWord(fieldJetResidue(after[i].Int64()-before[i].Int64(), b214Q), b214Q)
		args[i] = b214Coefficient(tapArguments[0], tapArguments[1], i) - 16*tapArguments[0][i] + field*change
	}
	args[0] += 16
	goal := make([]int64, b214N)
	goal[0] = sample.R
	b223ReadArguments(t, "composed_remainder", lo, dec, remainder, args, goal, &note.Remainder)
	if note.Remainder.Wrapped != 0 || note.Remainder.Mismatches != 0 {
		t.Fatalf("B223 composed remainder has %d wraps and %d wrong coefficients", note.Remainder.Wrapped, note.Remainder.Mismatches)
	}
	note.Stage = "exact_remainder"
	return sample, remainder, args
}
