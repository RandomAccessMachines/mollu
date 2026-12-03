package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b234Arm struct {
	Name          string                `json:"name"`
	Stage         string                `json:"first_incomplete_stage"`
	InputGain     terminalAttentionWire `json:"used_protected_chart"`
	InputValue    terminalAttentionWire `json:"used_shared_q_value"`
	Carry         b227CarryNote         `json:"own_centered_carry"`
	CarryWords    [b227Strands][]int64  `json:"checked_signed_carry_strand_arguments"`
	Quotient      b227WeightNote        `json:"own_native_quotient"`
	QuotientWords []int64               `json:"quotient_integer_arguments"`
	Trace         b228ProjectionStep    `json:"fused_constant_projection"`
	Output        b228Arm               `json:"weighted_output"`
	Pass          bool                  `json:"passed"`
}

type b234Receipt struct {
	LegacyCarrierMiss bool                    `json:"legacy_donor_carrier_miss"`
	Value             b228ReceiverNote        `json:"one_shared_value"`
	Arms              [2]b234Arm              `json:"protected_arms"`
	Prepared          b228Arm                 `json:"prepared_same_value_control"`
	PreparedPass      bool                    `json:"prepared_passed"`
	CarryIssuances    int                     `json:"signed_carry_and_trace_issuances"`
	CarryReuses       int                     `json:"exact_carry_and_trace_reuses"`
	FinalCarryBank    terminalAttentionWire   `json:"checked_final_signed_bank"`
	FinalTrace        []terminalAttentionWire `json:"checked_final_trace_keys"`
	FinalRelin        terminalAttentionWire   `json:"checked_final_common_relin"`
}

type b234CarryCache struct {
	owner     *testing.T
	donorT    *testing.T
	arm       *b234Arm
	info      *b234Receipt
	sk        *rlwe.SecretKey
	relin     *rlwe.RelinearizationKey
	keys      [b214N][2]*rgsw.Ciphertext
	trace     []*rlwe.GaloisKey
	bankWire  terminalAttentionWire
	traceWire []terminalAttentionWire
}

// The archival overlays defer to the original behavior during any other test.
var b234Shared *b234CarryCache

func b234DeferLegacyCarrierMiss(t *testing.T, peak string) bool {
	state := b234Shared
	n, ok := new(big.Int).SetString(peak, 10)
	if state == nil || state.donorT != t || !ok || n.Cmp(big.NewInt(b214P/2)) < 0 {
		return false
	}
	state.info.LegacyCarrierMiss = true
	return true
}

func b234SkipLegacyChart(t *testing.T) bool {
	return b234Shared != nil && b234Shared.donorT == t && b234Shared.info.LegacyCarrierMiss
}

func b234BorrowCarry(t *testing.T, d b223Donor, note *b227CarryNote) ([b214N][2]*rgsw.Ciphertext, []*rlwe.GaloisKey, bool) {
	t.Helper()
	state := b234Shared
	if state == nil || state.owner != t || state.info.CarryIssuances == 0 {
		return [b214N][2]*rgsw.Ciphertext{}, nil, false
	}
	if state.info.CarryIssuances != 1 || state.sk != d.LowSK || state.relin != d.WeightRelin || len(state.trace) != 9 {
		t.Fatal("B234 mismatched reused receiver material")
	}
	note.Selectors, note.TraceKeys = state.bankWire, slices.Clone(state.traceWire)
	state.info.CarryReuses++
	return state.keys, state.trace, true
}

func b234RememberCarry(t *testing.T, d b223Donor, note *b227CarryNote, keys [b214N][2]*rgsw.Ciphertext, trace []*rlwe.GaloisKey) {
	t.Helper()
	state := b234Shared
	if state == nil || state.owner != t {
		return
	}
	if state.info.CarryIssuances != 0 || len(trace) != 9 || note.Selectors.Bytes <= 0 {
		t.Fatal("B234 invalid complete signed-key issuance")
	}
	state.sk, state.relin, state.keys, state.trace = d.LowSK, d.WeightRelin, keys, trace
	state.bankWire, state.traceWire = note.Selectors, slices.Clone(note.TraceKeys)
	state.info.CarryIssuances++
}

func b234RecordCarryStrand(t *testing.T, lane int, args []int64) {
	if state := b234Shared; state != nil && state.owner == t {
		state.arm.CarryWords[lane] = args
	}
}

func b234CheckCarryWires(t *testing.T, state *b234CarryCache) {
	t.Helper()
	if state.info.CarryIssuances == 0 {
		return
	}
	hash := sha256.New()
	var bytes int64
	for _, pair := range state.keys {
		for _, key := range pair {
			n, err := key.WriteTo(hash)
			checkSignedCKKSError(t, err)
			if n != int64(key.BinarySize()) {
				t.Fatal("B234 signed key serialization length")
			}
			bytes += n
		}
	}
	state.info.FinalCarryBank = terminalAttentionWire{Operation: state.bankWire.Operation, Bytes: bytes, SHA: fmt.Sprintf("%x", hash.Sum(nil))}
	for _, key := range state.trace {
		state.info.FinalTrace = append(state.info.FinalTrace, terminalAttentionWireRecord(t, fmt.Sprintf("constant_trace_%d", key.GaloisElement), key))
	}
	if state.info.FinalCarryBank != state.bankWire || !slices.Equal(state.info.FinalTrace, state.traceWire) {
		t.Fatal("B234 retained carry or Trace keys mutated")
	}
}

func b234ReleasePass(note b228Arm) bool {
	return note.Gain.Wrapped == 0 && note.Gain.Mismatches == 0 && len(note.After.Residues) == b214N &&
		note.Before.ActiveErrors == 0 && note.Before.PaddingErrors == 0 && note.Before.Wraps == 0 &&
		note.After.ActiveErrors == 0 && note.After.PaddingErrors == 0 && note.After.Wraps == 0
}

func b234EarlyWeightedGate(t *testing.T) bool {
	return b234Shared != nil && b234Shared.owner == t
}

func b234RequireCheckedGain(t *testing.T, note *b228Arm) {
	t.Helper()
	if b234EarlyWeightedGate(t) && (note.Gain.Wrapped != 0 || note.Gain.Mismatches != 0) {
		if arm := b234Shared.arm; arm != nil {
			arm.Stage = "projected_gain_gate"
		}
		t.Fatal("B234 projected gain fails its coefficient/no-wrap gate")
	}
}

func b234RequireCheckedBefore(t *testing.T, note *b228Arm) {
	t.Helper()
	if note.Before.ActiveErrors != 0 || note.Before.PaddingErrors != 0 || note.Before.Wraps != 0 {
		if arm := b234Shared.arm; arm != nil {
			arm.Stage = "weighted_before_relin_gate"
		}
		t.Fatal("B234 weighted before-relin residue/no-wrap gate failed")
	}
}

func TestBatch234DeferredCarrierGate(t *testing.T) {
	work := &b234Receipt{}
	b234Shared = &b234CarryCache{donorT: t, info: work}
	t.Cleanup(func() { b234Shared = nil })
	if b234DeferLegacyCarrierMiss(t, "bad") || b234DeferLegacyCarrierMiss(t, fmt.Sprint(b214P/2-1)) || b234SkipLegacyChart(t) {
		t.Fatal("B234 declined a malformed phase or suppressed a valid legacy carrier")
	}
	if !b234DeferLegacyCarrierMiss(t, fmt.Sprint(b214P/2)) || !b234SkipLegacyChart(t) || !work.LegacyCarrierMiss {
		t.Fatal("B234 did not isolate the original numerical carrier guard for the peer")
	}
}

func b234RunArm(t *testing.T, d b223Donor, a *b234Arm, shared *b234CarryCache, value *rlwe.Ciphertext, vWords, expected []int64) {
	t.Helper()
	shared.owner, shared.arm = t, a
	a.InputGain = terminalAttentionWireRecord(t, "retained_"+a.Name+"_chart", d.Gain)
	a.InputValue = terminalAttentionWireRecord(t, shared.info.Value.ValuesQ.Operation, value)
	if a.InputValue != shared.info.Value.ValuesQ {
		t.Fatal("B234 protected arm lost its original shared encrypted value")
	}
	a.Stage = "signed_carry"
	carry, kWords, traceKeys := b228Rotor(t, d, &a.Carry)
	if len(traceKeys) != 9 || !slices.Equal(traceKeys, shared.trace) || a.Carry.Products != 4096 {
		t.Fatal("B234 did not receive the same actual Trace and complete carry schedule")
	}
	a.Stage = "centered_degree_one_quotient"
	q, qWords := b228Quotient(t, d, a.Carry.Carry, &a.Quotient)
	a.QuotientWords = qWords
	a.Stage = "fused_constant_trace"
	ev := bgv.NewEvaluator(d.Low, rlwe.NewMemEvaluationKeySet(d.WeightRelin, traceKeys...))
	sum, inputWords := b228Add(d.Low, q, carry, qWords, kWords)
	gain, gWords, trace := b228Trace(t, d, ev, sum, inputWords, a.Name+"_trace_quotient_plus_carry")
	a.Trace = trace
	a.Output.TraceActions = len(traceKeys)
	a.Output.CPU[0] = trace.CPU
	a.Stage = "weighted_tensor_and_relin"
	b228ExerciseArm(t, d, ev, gain, value, gWords, vWords, expected, &a.Output)
	a.Pass = b234ReleasePass(a.Output)
	if !a.Pass {
		t.Fatal("B234 full 64-active/448-padded residue or wrapping gate failed")
	}
	a.Stage = "none"
}

func b234Prepared(t *testing.T, d b223Donor, value *rlwe.Ciphertext, vWords, expected []int64, note *b228Arm) {
	t.Helper()
	lo := d.Low
	plain := make([]int64, b214N)
	plain[0] = d.Chart[0]
	pt := bgv.NewPlaintext(lo, 0)
	pt.IsBatched = false
	packedRaiseCentered(lo.RingQ(), plain, pt.Value)
	lo.RingQ().MulScalar(pt.Value, ring.ModExp(lo.PlaintextModulus(), b214Q-2, b214Q), pt.Value)
	gain, err := rlwe.NewEncryptor(lo, d.LowSK).EncryptNew(pt)
	checkSignedCKKSError(t, err)
	args := b223LiftStage(t, "prepared_constant_gain", lo, rlwe.NewDecryptor(lo, d.LowSK), gain, plain, &b223PhaseNote{})
	ev := bgv.NewEvaluator(lo, rlwe.NewMemEvaluationKeySet(d.WeightRelin))
	b228ExerciseArm(t, d, ev, gain, value, args, vWords, expected, note)
}

func TestBatch234WeightedBlockDonor(t *testing.T) {
	fixture, qk, values := os.Getenv("MOLLU_B234_FIXTURE"), os.Getenv("MOLLU_B234_QK"), os.Getenv("MOLLU_B234_VALUES")
	path, source := os.Getenv("MOLLU_B234_RECEIPT"), os.Getenv("MOLLU_B234_SOURCE")
	donorFile, carryFile := os.Getenv("MOLLU_B234_OVERLAID_DONOR"), os.Getenv("MOLLU_B234_OVERLAID_CARRY")
	if fixture == "" && path == "" && donorFile == "" && carryFile == "" {
		t.Skip("requires the original B220/B132 fixtures and both B234 overlays")
	}
	if fixture == "" || qk == "" || values == "" || path == "" || len(source) != 40 || donorFile == "" || carryFile == "" ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B234 incomplete fixture, worker, source or overlay contract")
	}
	out, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var donor b223DonorNote
	pair := &b233Pair{owner: t, Arms: [2]b233Arm{{Name: "sequential"}, {Name: "fused"}}}
	work := &b234Receipt{Arms: [2]b234Arm{{Name: "sequential", Stage: "donor_guard", Output: b228Arm{Name: "sequential"}},
		{Name: "fused", Stage: "donor_guard", Output: b228Arm{Name: "fused"}}}, Prepared: b228Arm{Name: "prepared_reference"}}
	cache := &b234CarryCache{donorT: t, info: work}
	b233Active, b234Shared = pair, cache
	stage := "actual_protected_donor"
	receipt := map[string]any{
		"schema": "mollu/batch-234/weighted-block-donor/v1", "source_revision": source,
		"binary_sha256": complexPanelFileHash(t, exe), "driver_sha256": complexPanelFileHash(t, "stories_b234_weighted_block_donor_test.go"),
		"original_donor_sha256": complexPanelFileHash(t, "stories_b223_donor_test.go"), "overlaid_donor_sha256": complexPanelFileHash(t, donorFile),
		"original_carry_sha256": complexPanelFileHash(t, "stories_b228_fused_projection_test.go"), "overlaid_carry_sha256": complexPanelFileHash(t, carryFile),
		"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS, "lattigo": "v6.2.0",
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"n": b214N, "rank": b220Rank, "q": uint64(b214Q), "p": uint64(b214P), "r": uint64(b220Aux), "t": b223Field, "width": b228Width,
		"target_weight": b214Weight, "sample_error": rlwe.DefaultXe, "key_draws": 1,
		"timing_class": "diagnostic_correctness", "donor": &donor, "pair": pair, "weight": work,
	}
	t.Cleanup(func() {
		b233Active, b234Shared = nil, nil
		receipt["execution_ok"], receipt["first_incomplete_stage"] = !t.Failed(), stage
		enc := json.NewEncoder(out)
		enc.SetIndent("", "  ")
		if err := enc.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := out.Close(); err != nil {
			t.Error(err)
		}
	})
	d := b223RunDonor(t, fixture, qk, &donor)
	if pair.CheckedBlocks != 229 || pair.state[0][0] == nil || pair.state[1][0] == nil {
		t.Fatal("B234 original donor overlay was not executed")
	}
	bank, relin := false, terminalAttentionWireRecord(t, "receiver_relin", d.WeightRelin)
	var sameRelin bool
	for _, key := range donor.Keys {
		if key.Operation == "qPR_binary_switch_rows" {
			bank = key.SHA == pair.Bank
		}
		if key.Operation == "receiver_relin" {
			sameRelin = key == relin
		}
	}
	if !bank || !sameRelin {
		t.Fatal("B234 source/transcript digest mismatch")
	}
	stage = "shared_encoded_value"
	value, vWords := b228Value(t, d, values, donor.ValueSHA, &work.Value)
	stage = "paired_protected_continuations"
	var errors [2][]big.Int
	for i := range work.Arms {
		arm, current := &work.Arms[i], d
		t.Run(arm.Name, func(st *testing.T) {
			current.CarrierErrors = b233CheckArm(st, d, pair.state[i], &pair.Arms[i])
			errors[i] = current.CarrierErrors
			if !pair.Arms[i].CarrierGuard || !pair.Arms[i].ChartGuard {
				st.Fatal("B234 donor rejected by original carrier/selected-chart guard")
			}
			if i == 1 {
				current.Gain = b220Readout(d.High, pair.state[i], d.Lane.Chart, 0)
			}
			if current.Gain == nil || terminalAttentionWireRecord(st, pair.Arms[i].Gain.Operation, current.Gain) != pair.Arms[i].Gain {
				st.Fatal("B234 continuation chart is not the guarded same-arm chart")
			}
			b234RunArm(st, current, arm, cache, value, vWords, work.Value.Expected)
		})
	}
	if len(errors[0]) == b220N && len(errors[1]) == b220N {
		var peak, delta big.Int
		for i := range errors[0] {
			delta.Sub(&errors[1][i], &errors[0][i])
			b220Center(&delta, d.High.RingQ().ModulusAtLevel[1])
			if delta.Sign() != 0 {
				pair.NonzeroDifference++
			}
			if delta.Abs(&delta).Cmp(&peak) > 0 {
				peak.Set(&delta)
			}
		}
		pair.DifferencePeak = peak.String()
	}
	stage = "prepared_canonical_same_value_control"
	t.Run("prepared_reference", func(st *testing.T) {
		cache.owner, cache.arm = st, nil
		b234Prepared(st, d, value, vWords, work.Value.Expected, &work.Prepared)
		work.PreparedPass = b234ReleasePass(work.Prepared)
		if !work.PreparedPass {
			st.Fatal("B234 prepared canonical 64-active/448-padded residue or wrapping gate failed")
		}
	})
	stage = "key_and_value_integrity"
	b234CheckCarryWires(t, cache)
	work.FinalRelin = terminalAttentionWireRecord(t, "receiver_relin", d.WeightRelin)
	var carryConsumers int
	for _, arm := range work.Arms {
		if arm.Carry.Selectors.Bytes > 0 {
			carryConsumers++
		}
	}
	if work.FinalRelin != relin || terminalAttentionWireRecord(t, work.Value.ValuesQ.Operation, value) != work.Value.ValuesQ ||
		work.CarryIssuances != min(carryConsumers, 1) || work.CarryReuses != max(carryConsumers-1, 0) {
		t.Fatal("B234 reused material changed or was reissued")
	}
	if !t.Failed() {
		stage = "none"
	} else {
		stage = "numerical_or_stage_rejection"
	}
}
