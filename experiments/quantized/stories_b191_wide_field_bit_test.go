package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b191N = 16384

// Public masks index four separate, fixed choices in the short block key.
type wideBitInput struct {
	Tokens [2]int   `json:"tokens"`
	Slot   int      `json:"slot"`
	Body   int64    `json:"body_q_prime"`
	Masks  [4]int64 `json:"mask_q_prime"`
	Want   uint64   `json:"required_lsb"`
}

var b191Inputs = []wideBitInput{
	{[2]int{307, 479}, 178, 4049216, [4]int64{0, 0, 0, 15360}, 0},
	{[2]int{233, 109}, 226, 4049216, [4]int64{7680, 7680, 1072, 0}, 1},
	{[2]int{259, 421}, 1, -47416320, [4]int64{3856, 3824, 0, 0}, 1},
	{[2]int{163, 271}, 49, -47416320, [4]int64{34809632, 3824, 0, 0}, 0},
}

var b191ShortBits = [4]uint64{1, 1, 1, 0}

type wideBitSample struct {
	Slot                int      `json:"slot"`
	SwitchedBody        int64    `json:"switched_body"`
	SwitchedMasks       [4]int64 `json:"switched_masks"`
	SwitchedPhase       int64    `json:"switched_phase"`
	ExternalProducts    int      `json:"external_products"`
	LookupErrors        int      `json:"lookup_coefficients_mismatched"`
	ConstantTraceErrors int      `json:"traced_sign_slots_mismatched"`
	PackedCode          uint64   `json:"packed_code"`
}

type wideBitDraw struct {
	Draw             int                     `json:"draw"`
	Level            int                     `json:"level"`
	Keys             []terminalAttentionWire `json:"keys"`
	SetupCPU         int64                   `json:"setup_process_cpu_ns"`
	EvaluationCPU    int64                   `json:"stack_process_cpu_ns"`
	PackedErrors     int                     `json:"packed_slots_mismatched"`
	Passed           bool                    `json:"gate"`
	Samples          []wideBitSample         `json:"samples"`
	PackedCiphertext terminalAttentionWire   `json:"packed_ciphertext"`
}

func b191NearestEven(x, divisor int64) int64 {
	q, r := x/divisor, x%divisor
	if r < 0 {
		q, r = q-1, r+divisor
	}
	if 2*r > divisor || 2*r == divisor && q&1 != 0 {
		q++
	}
	return q
}

func b191Word(x int64) int64 {
	v := b191NearestEven(x, 16)
	c := b191NearestEven(v, 960)
	return (c << 18) + 273*(v-960*c)
}

func b191Rotate(rq *ring.Ring, ct, dst *rlwe.Ciphertext, e int64) {
	n := int64(rq.N())
	monomial := rq.NewMonomialXi(int(e & (2*n - 1)))
	rq.NTT(monomial, monomial)
	rq.MForm(monomial, monomial)
	for i := range ct.Value {
		rq.MulCoeffsMontgomery(ct.Value[i], monomial, dst.Value[i])
	}
}

func b191Lookup(input wideBitInput, params bgv.Parameters, level int, table *rlwe.Plaintext,
	eval *rgsw.Evaluator, keys []*rgsw.Ciphertext) (*rlwe.Ciphertext, wideBitSample) {
	rq := params.RingQ().AtLevel(level)
	acc := bgv.NewCiphertext(params, 1, level)
	*acc.MetaData = *table.MetaData
	acc.Value[0].Copy(table.Value)
	diff := bgv.NewCiphertext(params, 1, level)
	delta := bgv.NewCiphertext(params, 1, level)

	// Use a signed grid step of 16 on the aligned 2^19-word phase.
	stats := wideBitSample{Slot: input.Slot, SwitchedBody: b191NearestEven(b191Word(input.Body)+131072, 16) & (2*b191N - 1)}
	b191Rotate(rq, acc, acc, -stats.SwitchedBody)
	for i, a := range input.Masks {
		cell := b191NearestEven(b191Word(a), 16) & (2*b191N - 1)
		stats.SwitchedMasks[i] = cell
		if cell == 0 {
			continue
		}
		b191Rotate(rq, acc, diff, -cell)
		for j := range diff.Value {
			rq.Sub(diff.Value[j], acc.Value[j], diff.Value[j])
		}
		eval.ExternalProduct(diff, keys[i], delta)
		for j := range acc.Value {
			rq.Add(acc.Value[j], delta.Value[j], acc.Value[j])
		}
		stats.ExternalProducts++
	}
	return acc, stats
}

func b191CountMismatch(values []uint64, want func(int) uint64) (count int) {
	for i, v := range values {
		if v != want(i) {
			count++
		}
	}
	return
}

func b191Run(t *testing.T, params bgv.Parameters, gen *rlwe.KeyGenerator, sk *rlwe.SecretKey,
	draw, level int) wideBitDraw {
	t.Helper()
	result := wideBitDraw{Draw: draw, Level: level, Passed: true}
	encoder, decryptor := bgv.NewEncoder(params), bgv.NewDecryptor(params, sk)
	start := mvbCPU(t)
	const pLevel = 0
	rEnc := rgsw.NewEncryptor(params, sk)
	rEval := rgsw.NewEvaluator(params, nil)
	brk := make([]*rgsw.Ciphertext, len(b191ShortBits))
	for i, bit := range b191ShortBits {
		rawBit := rlwe.NewPlaintext(params, level)
		rawBit.IsNTT = false
		for _, coefficients := range rawBit.Value.Coeffs {
			coefficients[0] = bit
		}
		brk[i] = rgsw.NewCiphertext(*params.GetRLWEParameters(), level, pLevel, 0)
		checkSignedCKKSError(t, rEnc.Encrypt(rawBit, brk[i]))
		result.Keys = append(result.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("probe_rgsw_%d", i), brk[i]))
	}
	traceElements := rlwe.GaloisElementsForTrace(params, 0)
	traceKeys := gen.GenGaloisKeysNew(traceElements, sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
	for _, key := range traceKeys {
		result.Keys = append(result.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("trace_%d", key.GaloisElement), key))
	}
	keys := rlwe.NewMemEvaluationKeySet(nil, traceKeys...)
	trace := rlwe.NewEvaluator(params, keys)
	eval := bgv.NewEvaluator(params, nil)
	rq := params.RingQ().AtLevel(level)
	table := bgv.NewPlaintext(params, level)
	table.IsBatched = false
	table.Scale = params.NewScale(1)
	ones := make([]uint64, params.N())
	for i := range ones {
		ones[i] = 1
	}
	checkSignedCKKSError(t, encoder.Encode(ones, table))
	unit := bgv.NewPlaintext(params, level)
	unit.IsBatched = false
	unit.Scale = table.Scale
	checkSignedCKKSError(t, encoder.Encode([]uint64{1}, unit))
	selectors := make([]*rlwe.Plaintext, len(b191Inputs))
	for i, input := range b191Inputs {
		selectors[i] = bgv.NewPlaintext(params, level)
		selectors[i].Scale = table.Scale
		mask := make([]uint64, params.MaxSlots())
		mask[input.Slot] = 1
		checkSignedCKKSError(t, encoder.Encode(mask, selectors[i]))
	}
	result.SetupCPU = mvbCPU(t) - start

	out := bgv.NewCiphertext(params, 1, level)
	out.Scale = params.NewScale(2)
	coefficients := make([]uint64, params.N())
	values := make([]uint64, params.MaxSlots())
	prime := params.PlaintextModulus()
	start = mvbCPU(t)
	var excluded int64
	for i, input := range b191Inputs {
		acc, stats := b191Lookup(input, params, level, table, rEval, brk)
		d := mvbCPU(t)
		stats.SwitchedPhase = stats.SwitchedBody
		for j, k := range stats.SwitchedMasks {
			stats.SwitchedPhase += int64(b191ShortBits[j]) * k
		}
		stats.SwitchedPhase &= 2*b191N - 1
		if uint64(stats.SwitchedPhase/b191N) != input.Want {
			t.Fatal("positive probe violates its frozen clear address")
		}
		checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(acc), coefficients))
		stats.LookupErrors = b191CountMismatch(coefficients, func(j int) uint64 {
			if (int64(j)+stats.SwitchedPhase)&(2*b191N-1) >= b191N {
				return prime - 1
			}
			return 1
		})
		excluded += mvbCPU(t) - d
		traced := bgv.NewCiphertext(params, 1, level)
		checkSignedCKKSError(t, trace.Trace(acc, 0, traced))
		traced.IsBatched = true
		d = mvbCPU(t)
		checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(traced), values))
		wantSign := uint64(1)
		if input.Want == 1 {
			wantSign = prime - 1
		}
		stats.ConstantTraceErrors = b191CountMismatch(values, func(int) uint64 { return wantSign })
		excluded += mvbCPU(t) - d
		rq.Neg(traced.Value[0], traced.Value[0])
		rq.Neg(traced.Value[1], traced.Value[1])
		rq.Add(traced.Value[0], unit.Value, traced.Value[0])
		traced.Scale = params.NewScale(2)
		checkSignedCKKSError(t, eval.Mul(traced, selectors[i], traced))
		checkSignedCKKSError(t, eval.Add(out, traced, out))
		result.Passed = result.Passed && stats.LookupErrors == 0 && stats.ConstantTraceErrors == 0
		result.Samples = append(result.Samples, stats)
	}
	result.EvaluationCPU = mvbCPU(t) - start - excluded
	checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(out), values))
	expected := make([]uint64, params.MaxSlots())
	for i, input := range b191Inputs {
		expected[input.Slot] = input.Want
		result.Samples[i].PackedCode = values[input.Slot]
	}
	result.PackedErrors = b191CountMismatch(values, func(j int) uint64 { return expected[j] })
	result.Passed = result.Passed && result.PackedErrors == 0
	result.PackedCiphertext = terminalAttentionWireRecord(t, "wide_field_packed_bit", out)
	return result
}

func b191Digest(t *testing.T, path string) string {
	t.Helper()
	f, err := os.Open(path)
	checkSignedCKKSError(t, err)
	h := sha256.New()
	_, err = io.Copy(h, f)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, f.Close())
	return fmt.Sprintf("%x", h.Sum(nil))
}

func TestBatch191WideFieldBit(t *testing.T) {
	output := os.Getenv("MOLLU_B191_RECEIPT")
	if output == "" {
		t.Skip("requires a fresh Batch 191 receipt path")
	}
	file, err := os.OpenFile(output, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	q, p := []uint64{gainIngress.Q0, alignedPhaseQ1}, []uint64{alignedPhaseP}
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: q, P: p, PlaintextModulus: gainIngress.T})
	checkSignedCKKSError(t, err)
	gen := bgv.NewKeyGenerator(params)
	var draws []wideBitDraw
	highPassed := true
	for i := 0; i < 2; i++ {
		sk := gen.GenSecretKeyNew()
		for level := 0; level <= 1; level++ {
			entry := b191Run(t, params, gen, sk, i+1, level)
			draws = append(draws, entry)
			if level == 1 {
				highPassed = highPassed && entry.Passed
			}
			t.Logf("draw %d level %d passed %t with %d packed mismatches", i+1, level, entry.Passed, entry.PackedErrors)
		}
		runtime.GC()
	}
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	j := json.NewEncoder(file)
	j.SetIndent("", "  ")
	checkSignedCKKSError(t, j.Encode(map[string]any{
		"schema": "mollu/batch-191/native-wide-field-bit/v1", "q": q, "p": p, "t": params.PlaintextModulus(),
		"n": params.N(), "short_bits": b191ShortBits, "inputs": b191Inputs, "draws": draws,
		"source_sha256": b191Digest(t, "stories_b191_wide_field_bit_test.go"),
		"binary_sha256": b191Digest(t, bin), "go": runtime.Version(), "arch": runtime.GOARCH, "os": runtime.GOOS,
	}))
	checkSignedCKKSError(t, file.Close())
	if !highPassed {
		t.Fatal("Q1 native wide-field bit gate failed")
	}
}
