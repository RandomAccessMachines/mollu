package quantized

import (
	"crypto/sha256"
	"fmt"
	"math/big"
	"os"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

// Keep the archived B223 driver and its source fingerprint stable. This path
// uses the same paid rotor and projections but commits neither composition
// until the two arms fork from the same realized taps.
func b226Taps(t *testing.T, donor b223Donor, note *b223CarryNote) (b223Sample, [2]*rlwe.Ciphertext) {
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
	rq.MulCoeffsMontgomery(ct.Value[0], monos[-int(sample.Torus[0]>>58)&63], ct.Value[0])
	next, diff, delta := ct.CopyNew(), ct.CopyNew(), ct.CopyNew()
	for i, word := range sample.Torus[1:] {
		digit := int(word >> 58)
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
	for i, enc := range projected {
		ideal := make([]int64, b214N)
		ideal[0] = wanted[i]
		b223LiftStage(t, fmt.Sprintf("tap_%d", i), lo, dec, enc, ideal, &note.Taps[i])
	}
	note.Stage = "paid_taps"
	return sample, projected
}

func b226PublicOffset(p bgv.Parameters, ct *rlwe.Ciphertext, word int64) {
	field := p.PlaintextModulus()
	scale := centeredPhaseWord(ct.Scale.Uint64()%field, field)
	inverse := ring.ModExp(field, b214Q-2, b214Q)
	encoded := fieldMulMod(fieldJetResidue(word*scale, b214Q), inverse, b214Q)
	p.RingQ().AddScalar(ct.Value[0], encoded, ct.Value[0])
}

type b226Phase struct {
	Scale      uint64                `json:"scale_mod_field"`
	Expected   uint64                `json:"expected_residue"`
	Decoded    uint64                `json:"decoded_residue"`
	Argument   int64                 `json:"chosen_argument_at_zero"`
	Peak       int64                 `json:"peak_abs_chosen_argument"`
	Wraps      int                   `json:"q_wraps"`
	Bad        int                   `json:"field_mismatches"`
	Checked    int                   `json:"observed_coefficient_count"`
	Ciphertext terminalAttentionWire `json:"ciphertext"`
}

func b226Read(t *testing.T, p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, label string, expected, args []int64) b226Phase {
	t.Helper()
	if ct.Level() != 0 || ct.N() != b214N || !ct.IsNTT || ct.IsMontgomery || ct.IsBatched || ct.Scale.Uint64()%p.PlaintextModulus() == 0 {
		t.Fatalf("invalid native metadata at %s", label)
	}
	field := p.PlaintextModulus()
	scale := ct.Scale.Uint64() % field
	invScale := ring.ModExp(scale, field-2, field)
	native := make([]uint64, b214N)
	checkSignedCKKSError(t, bgv.NewEncoder(p).Decode(dec.DecryptNew(ct), native))
	observed := b225ScaledPhase(p, dec, ct)
	note := b226Phase{Scale: scale, Expected: fieldJetResidue(expected[0], field),
		Decoded: native[0], Argument: args[0], Checked: len(args),
		Ciphertext: terminalAttentionWireRecord(t, label, ct)}
	for i, arg := range args {
		center := centeredPhaseWord(fieldJetResidue(arg, b214Q), b214Q)
		if observed[i] != center {
			t.Fatalf("exact phase mismatch at %s coefficient %d", label, i)
		}
		digit := fieldMulMod(fieldJetResidue(center, field), invScale, field)
		if digit != native[i] {
			t.Fatalf("backend decoder mismatch at %s coefficient %d", label, i)
		}
		note.Peak = max(note.Peak, b214Abs(arg))
		if center != arg {
			note.Wraps++
		}
		if i < len(expected) && digit != fieldJetResidue(expected[i], field) {
			note.Bad++
		}
	}
	return note
}

// Select centered error relative to the claimed scaled plaintext. A possibly
// large q multiple is discarded only inside this explicit phase diagnostic.
func b226Lift(p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, words []int64) []int64 {
	phi := b214Phase(p, dec, ct)
	field := p.PlaintextModulus()
	scale := centeredPhaseWord(ct.Scale.Uint64()%field, field)
	inverse := ring.ModExp(field, b214Q-2, b214Q)
	args := make([]int64, len(words))
	for i, word := range words {
		signal := scale * word
		ideal := int64(fieldMulMod(fieldJetResidue(signal, b214Q), inverse, b214Q))
		err := centeredPhaseWord(fieldJetResidue(phi[i].Int64()-ideal, b214Q), b214Q)
		args[i] = signal + int64(field)*err
	}
	return args
}

// b226ProductInteger is independent of the backend's NTT and auxiliary basis.
func b226ProductInteger(left, right []int64, index int) *big.Int {
	var acc, x, y, term big.Int
	for i, a := range left {
		j := index - i
		if j >= 0 {
			acc.Add(&acc, term.Mul(x.SetInt64(a), y.SetInt64(right[j])))
		} else {
			acc.Sub(&acc, term.Mul(x.SetInt64(a), y.SetInt64(right[j+b214N])))
		}
	}
	return &acc
}

func b226Coefficients(p bgv.Parameters, ct *rlwe.Ciphertext) [][]int64 {
	r := p.RingQ()
	out := make([][]int64, len(ct.Value))
	for i, v := range ct.Value {
		tmp := r.NewPoly()
		r.INTT(v, tmp)
		out[i] = make([]int64, b214N)
		for j, c := range tmp.Coeffs[0] {
			out[i][j] = centeredPhaseWord(c, b214Q)
		}
	}
	return out
}

func b226LiftMultiples(t *testing.T, p bgv.Parameters, components [][]int64, args, s []int64) []int64 {
	t.Helper()
	out := make([]int64, b214N)
	for i := range out {
		phase := components[0][i] + b214Coefficient(components[1], s, i)
		difference := int64(p.PlaintextModulus())*phase - args[i]
		if difference%b214Q != 0 {
			t.Fatalf("native input and BFV lift differ at coefficient %d", i)
		}
		out[i] = difference / b214Q
	}
	return out
}

// Audit the three rounded integer component quotients and reconstruct a
// reduced phase including the actual q-lift cross terms.
func b226BFVArguments(t *testing.T, p bgv.Parameters, left, right, tensor *rlwe.Ciphertext,
	leftArgs, rightArgs, secret []int64,
) []int64 {
	t.Helper()
	aa, bb := b226Coefficients(p, left), b226Coefficients(p, right)
	ia, ib := b226LiftMultiples(t, p, aa, leftArgs, secret), b226LiftMultiples(t, p, bb, rightArgs, secret)
	out := b226Coefficients(p, tensor)
	var rho [3][]int64
	for i := range rho {
		rho[i] = make([]int64, b214N)
	}
	q, field := big.NewInt(b214Q), big.NewInt(int64(p.PlaintextModulus()))
	for i := range b214N {
		f := [3]*big.Int{b226ProductInteger(aa[0], bb[0], i),
			b226ProductInteger(aa[0], bb[1], i), b226ProductInteger(aa[1], bb[1], i)}
		f[1].Add(f[1], b226ProductInteger(aa[1], bb[0], i))
		for k, word := range f {
			remainder := new(big.Int).Set(word)
			b220Center(remainder, q)
			rho[k][i] = remainder.Int64()
			word.Sub(word, remainder).Quo(word, q).Mul(word, field)
			b220Center(word, q)
			if word.Int64() != out[k][i] {
				t.Fatalf("BFV coefficient division mismatch at component %d coefficient %d", k, i)
			}
		}
	}
	s2 := make([]int64, b214N)
	for i := range s2 {
		s2[i] = b214Coefficient(secret, secret, i)
	}
	t2 := new(big.Int).Mul(field, field)
	args := make([]int64, b214N)
	for i := range args {
		mask := rho[0][i] + b214Coefficient(rho[1], secret, i) + b214Coefficient(rho[2], s2, i)
		ideal := b226ProductInteger(leftArgs, rightArgs, i)
		ideal.Sub(ideal, new(big.Int).Mul(big.NewInt(mask), t2))
		quotient, residual := new(big.Int), new(big.Int)
		quotient.QuoRem(ideal, q, residual)
		quotient.Add(quotient, b226ProductInteger(leftArgs, ib, i))
		quotient.Add(quotient, b226ProductInteger(ia, rightArgs, i))
		if residual.Sign() != 0 || !quotient.IsInt64() {
			t.Fatal("BFV argument not an exact word-sized lift")
		}
		args[i] = quotient.Int64()
	}
	return args
}

func b226AddRelin(p bgv.Parameters, dec *rlwe.Decryptor, tensor, out *rlwe.Ciphertext, args []int64) {
	first, second := b214Phase(p, dec, tensor), b214Phase(p, dec, out)
	field := int64(p.PlaintextModulus())
	for i := range args {
		delta := centeredPhaseWord(fieldJetResidue(second[i].Int64()-first[i].Int64(), b214Q), b214Q)
		args[i] += field * delta
	}
}

type b226Outcome struct {
	Remainder      b226Phase `json:"remainder"`
	Quotient       b226Phase `json:"retained_gain"`
	OrdinaryWeight b226Phase `json:"ordinary_weight"`
	BfvWeight      b226Phase `json:"scale_invariant_weight"`
	ComposeCPU     int64     `json:"compose_process_cpu_ns"`
	FusedCPU       int64     `json:"fused_public_map_process_cpu_ns"`
	OrdinaryCPU    int64     `json:"ordinary_weight_process_cpu_ns"`
	BfvCPU         int64     `json:"scale_invariant_weight_process_cpu_ns"`
}

func b226Compose(t *testing.T, d b223Donor, ev *bgv.Evaluator, dec *rlwe.Decryptor, taps [2]*rlwe.Ciphertext,
	sample b223Sample, scaleInvariant bool, out *b226Outcome,
) (*rlwe.Ciphertext, []int64) {
	t.Helper()
	p := d.Low
	start := mvbCPU(t)
	left, right := taps[0].CopyNew(), taps[1].CopyNew()
	// The donor's RLWE constructor supplies real scale one. Type that
	// same integer encoding modulo t before the BFV division.
	left.Scale = rlwe.NewScaleModT(uint64(1), p.PlaintextModulus())
	right.Scale = left.Scale
	b226PublicOffset(p, right, -16)
	var raw *rlwe.Ciphertext
	var err error
	if scaleInvariant {
		raw, err = ev.MulScaleInvariantNew(left, right)
	} else {
		raw, err = ev.MulNew(left, right)
	}
	checkSignedCKKSError(t, err)
	tensor := raw.CopyNew()
	b226PublicOffset(p, tensor, 16)
	remainder, err := ev.RelinearizeNew(tensor)
	checkSignedCKKSError(t, err)
	out.ComposeCPU = mvbCPU(t) - start
	scale := uint64(1)
	if scaleInvariant {
		scale = ring.ModExp(p.PlaintextModulus()-b214Q%p.PlaintextModulus(), p.PlaintextModulus()-2, p.PlaintextModulus())
	}
	if remainder.Scale.Uint64() != scale {
		t.Fatal("unexpected actual remainder scale")
	}
	tap0 := make([]int64, b214N)
	tap1 := make([]int64, b214N)
	tap0[0] = 1
	if sample.R >= 32 {
		tap0[0] = -1
	}
	tap1[0] = tap0[0]*(sample.R%32) - 16
	a, b := b226Lift(p, dec, left, tap0), b226Lift(p, dec, right, tap1)
	args := make([]int64, b214N)
	if scaleInvariant {
		args = b226BFVArguments(t, p, left, right, raw, a, b, d.Secret)
	} else {
		for i := range args {
			product := b226ProductInteger(a, b, i)
			if !product.IsInt64() {
				t.Fatal("ordinary remainder phase exceeded the integer certificate envelope")
			}
			args[i] = product.Int64()
		}
	}
	args[0] += 16 * centeredPhaseWord(scale, p.PlaintextModulus())
	b226AddRelin(p, dec, tensor, remainder, args)
	expected := make([]int64, b214N)
	expected[0] = sample.R
	out.Remainder = b226Read(t, p, dec, remainder, "remainder", expected, args)
	return remainder, args
}

func b226Product(t *testing.T, d b223Donor, ev *bgv.Evaluator, dec *rlwe.Decryptor, gain, value *rlwe.Ciphertext,
	a, b []int64, invariant bool, expected int64,
) (b226Phase, int64) {
	t.Helper()
	start := mvbCPU(t)
	var tensor *rlwe.Ciphertext
	var err error
	if invariant {
		tensor, err = ev.MulScaleInvariantNew(gain, value)
	} else {
		tensor, err = ev.MulNew(gain, value)
	}
	checkSignedCKKSError(t, err)
	linear, err := ev.RelinearizeNew(tensor)
	checkSignedCKKSError(t, err)
	cpu := mvbCPU(t) - start
	scale := gain.Scale
	var args []int64
	if invariant {
		scale = bgv.MulScaleInvariant(d.Low, gain.Scale, value.Scale, 0)
		args = b226BFVArguments(t, d.Low, gain, value, tensor, a, b, d.Secret)
	} else {
		product := b226ProductInteger(a, b, 0)
		if !product.IsInt64() {
			t.Fatal("ordinary final chosen argument exceeded the integer certificate envelope")
		}
		args = []int64{product.Int64()}
	}
	if !linear.Scale.Equal(scale) {
		t.Fatal("unexpected weighted output scale")
	}
	b226AddRelin(d.Low, dec, tensor, linear, args)
	return b226Read(t, d.Low, dec, linear, "weighted", []int64{expected}, args), cpu
}

func b226Weight(t *testing.T, d b223Donor, ev *bgv.Evaluator, dec *rlwe.Decryptor, sample b223Sample,
	remainder *rlwe.Ciphertext, rargs []int64, out *b226Outcome,
) {
	t.Helper()
	p, field := d.Low, d.Low.PlaintextModulus()
	begin := mvbCPU(t)
	limb := b225ConvertLimb(p, d.Gain)
	delta := centeredPhaseWord(remainder.Scale.Uint64(), field)
	scale := fieldJetResidue(64*delta, field)
	gain := b225ScaledMap(p, d.Gain, limb, 64*delta, delta)
	b225SubtractR(p, gain, remainder, 1)
	gain.Scale = rlwe.NewScaleModT(scale, field)
	out.FusedCPU = mvbCPU(t) - begin
	early := b225ScaledPhase(p, dec, b225StockQuotient(p, d.Gain))
	if early[0] != d.Chart[0]-sample.K {
		t.Fatal("actual raw quotient selected carry differs from B223 integer readout")
	}
	var args []int64
	for i, word := range early {
		v := limb.rounded[0][i] + b214Coefficient(limb.rounded[1], d.Secret, i)
		if i == 0 {
			v += 32
		}
		args = append(args, delta*(64*word+v)-rargs[i])
	}
	out.Quotient = b226Read(t, p, dec, gain, "restored_gain", d.Chart[:1], args)
	value := d.Value.CopyNew()
	value.Resize(1, 0)
	value.Scale = rlwe.NewScaleModT(uint64(1), field)
	vWords := make([]int64, b214N)
	vWords[0] = d.Lane.Difference
	v := b225FreshArgs(t, p, dec, value, vWords)
	expected := d.Chart[0] * d.Lane.Difference
	out.OrdinaryWeight, out.OrdinaryCPU = b226Product(t, d, ev, dec, gain, value, args, v, false, expected)
	out.BfvWeight, out.BfvCPU = b226Product(t, d, ev, dec, gain, value, args, v, true, expected)
}

func TestBatch226ScaledNativeRemainder(t *testing.T) {
	path := os.Getenv("MOLLU_B226_RECEIPT")
	if path == "" {
		t.Skip("set B226 receipt, field, and source fixture paths")
	}
	field, err := strconv.ParseUint(os.Getenv("MOLLU_B226_FIELD"), 10, 64)
	checkSignedCKKSError(t, err)
	if field != 193 && field != 1249 {
		t.Fatal("unregistered B226 field")
	}
	var dnote b223DonorNote
	var tapsNote b223CarryNote
	var ordinary, invariant, prepared b226Outcome
	var stage string
	var clean b226Phase
	t.Cleanup(func() {
		b225WriteReceipt(t, path, map[string]any{
			"schema": "mollu/batch-226/scaled-remainder/v1", "field": field, "execution_ok": !t.Failed(),
			"source_revision": os.Getenv("MOLLU_B226_REVISION"), "last_stage": stage,
			"donor": dnote, "shared_taps": tapsNote, "ordinary_composition": ordinary,
			"bfv_composition": invariant, "prepared_remainder": prepared, "fresh_q_control": clean,
		})
	})
	stage = "protected_gap_and_raw_chart"
	d := b223RunDonorAtField(t, os.Getenv("MOLLU_B226_FIXTURE"), os.Getenv("MOLLU_B226_QK"), field, &dnote)
	stage = "paid_signed_taps"
	sample, taps := b226Taps(t, d, &tapsNote)
	ev := bgv.NewEvaluator(d.Low, rlwe.NewMemEvaluationKeySet(d.WeightRelin))
	dec := rlwe.NewDecryptor(d.Low, d.LowSK)
	enc := rlwe.NewEncryptor(d.Low, d.LowSK)

	stage = "bfv_and_bgv_composition"
	bfvR, bfvArgs := b226Compose(t, d, ev, dec, taps, sample, true, &invariant)
	ordinaryR, ordinaryArgs := b226Compose(t, d, ev, dec, taps, sample, false, &ordinary)
	stage = "weighted_releases"
	b226Weight(t, d, ev, dec, sample, bfvR, bfvArgs, &invariant)
	b226Weight(t, d, ev, dec, sample, ordinaryR, ordinaryArgs, &ordinary)
	rWords := make([]int64, b214N)
	rWords[0] = sample.R
	preparedR := b225LowIssue(t, d.Low, enc, rWords)
	preparedArgs := b225FreshArgs(t, d.Low, dec, preparedR, rWords)
	prepared.Remainder = b226Read(t, d.Low, dec, preparedR, "prepared", rWords, preparedArgs)
	b226Weight(t, d, ev, dec, sample, preparedR, preparedArgs, &prepared)
	v := d.Value.CopyNew()
	v.Resize(1, 0)
	g := b225LowIssue(t, d.Low, enc, d.Chart)
	words := make([]int64, b214N)
	words[0] = d.Lane.Difference
	clean, _ = b226Product(t, d, ev, dec, g, v,
		b225FreshArgs(t, d.Low, dec, g, d.Chart), b225FreshArgs(t, d.Low, dec, v, words),
		false, d.Chart[0]*d.Lane.Difference)
	stage = "complete"
}
