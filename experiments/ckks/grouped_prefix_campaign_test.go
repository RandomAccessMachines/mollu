package refresh

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"math/rand"
	"os"
	"runtime"
	"slices"
	"strconv"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/sampling"
)

const switchSlotTolerance = 2e-4
const prefixRelativeMin = 0.05
const prefixMasterSeed = 2026120210

type prefixKernelStats struct {
	Policy           string               `json:"policy"`
	Mode             string               `json:"mode"`
	Groups           [][]int              `json:"group_q_indices"`
	Rows             int                  `json:"active_rows"`
	KeyPayload       int                  `json:"active_key_coefficient_bytes"`
	SharedPayload    int                  `json:"shared_bank_coefficient_bytes"`
	SerializedRows   int                  `json:"shared_bank_serialized_row_bytes"`
	ScratchPayload   int                  `json:"scratch_coefficient_bytes"`
	Transforms       int                  `json:"static_forward_and_inverse_ntt_limbs"`
	Trace            prefixTransformTrace `json:"observed_single_switch_limb_trace"`
	LiftCoordinates  int                  `json:"digit_and_lowering_lift_coordinates"`
	ExternalProducts int                  `json:"external_product_coefficient_multiplies"`
	ScalarProducts   int                  `json:"scale_and_lowering_coefficient_multiplies"`
	CoeffError       uint64               `json:"max_incremental_coefficient_error"`
	CoeffBound       string               `json:"deterministic_coefficient_bound_exact"`
	DigitErrorBound  string               `json:"digit_term_coefficient_bound_exact"`
	Errors           []prefixInputErrors  `json:"input_checks"`
}

type prefixInputErrors struct {
	Input   string              `json:"input_id"`
	Total   *prefixComplexError `json:"total,omitempty"`
	Added   *prefixComplexError `json:"incremental,omitempty"`
	Failure string              `json:"failure,omitempty"`
}

type prefixComplexError struct {
	Max      float64 `json:"max_absolute"`
	RMS      float64 `json:"rms"`
	Relative float64 `json:"max_relative"`
	Count    int     `json:"relative_slots"`
}

type prefixTrial struct {
	PairSeed int64  `json:"order_pair_seed"`
	Trial    int    `json:"trial"`
	Key      string `json:"key_id"`
	Input    string `json:"input_id"`
	Shape    int    `json:"signal_shape_index"`
	Order    []int  `json:"candidate_order"`
}

type prefixKernelTiming struct {
	Case        int    `json:"case_index"`
	Trial       int    `json:"trial"`
	Position    int    `json:"position"`
	Nanoseconds int64  `json:"wall_ns"`
	Bytes       uint64 `json:"allocated_bytes"`
	Allocs      uint64 `json:"allocations"`
	GC          uint32 `json:"gc_cycles"`
}

type prefixProfile struct {
	Name    string               `json:"name"`
	Key     string               `json:"key_id"`
	ParamsP []uint64             `json:"common_exact_p"`
	LogQP   float64              `json:"common_exact_log2_qp"`
	SetupNS int64                `json:"key_generation_wall_ns"`
	Heap    uint64               `json:"post_validation_heap_live_bytes"`
	Cases   []prefixKernelStats  `json:"cases"`
	Trials  []prefixTrial        `json:"trials"`
	Timings []prefixKernelTiming `json:"timings"`
}

type prefixCampaign struct {
	GoVersion   string          `json:"go_version"`
	GOARCH      string          `json:"goarch"`
	GOOS        string          `json:"goos"`
	Workers     int             `json:"gomaxprocs"`
	MasterSeed  int             `json:"master_seed"`
	Reps        int             `json:"repetitions_per_key"`
	KeySets     int             `json:"key_sets_per_basis"`
	N           int             `json:"n"`
	Q           []uint64        `json:"q"`
	Level       int             `json:"input_and_output_level"`
	STolerance  float64         `json:"sampled_absolute_complex_slot_tolerance"`
	RelativeMin float64         `json:"relative_minimum_target_magnitude"`
	Slots       int             `json:"slots"`
	Scale       float64         `json:"scale"`
	Xs          string          `json:"secret_sampler"`
	Xe          string          `json:"error_sampler"`
	PeakRSS     int64           `json:"process_peak_rss_bytes"`
	Profiles    []prefixProfile `json:"profiles"`
}

type prefixKernelCase struct {
	stats prefixKernelStats
	sw    *prefixSwitch
	mode  prefixMode
}

var prefixModes = []struct {
	mode prefixMode
	name string
}{
	{prefixDivisionReference, "division-reference"},
	{prefixFullTransforms, "mixed-radix-full-transforms"},
	{prefixReuseDigits, "reuse-group-ntt"},
	{prefixKeepQ, "reuse-and-keep-q-ntt"},
	{prefixDivisionKeepQ, "division-reuse-and-keep-q-ntt"},
}

// These public streams make experimental fixtures reproducible.
func prefixFixturePRNG(t *testing.T, id, stream string) sampling.PRNG {
	t.Helper()
	key := sha256.Sum256([]byte(fmt.Sprintf("mollu-prefix-v1/%d/%s/%s", prefixMasterSeed, id, stream)))
	p, err := sampling.NewKeyedPRNG(key[:])
	return must(t, p, err)
}

func prefixFixtureSecret(t *testing.T, params ckks.Parameters, keyID, side string) *rlwe.SecretKey {
	t.Helper()
	r := params.RingQP()
	sk := rlwe.NewSecretKey(params)
	sampler, err := ring.NewSampler(prefixFixturePRNG(t, keyID, side), r.RingQ, params.Xs(), false)
	must(t, sampler, err).Read(sk.Value.Q)
	r.ExtendBasisSmallNormAndCenter(sk.Value.Q, sk.LevelP(), sk.Value.Q, sk.Value.P)
	r.NTT(sk.Value, sk.Value)
	r.MForm(sk.Value, sk.Value)
	return sk
}

func prefixFixtureInput(t *testing.T, params ckks.Parameters, sk *rlwe.SecretKey, id string, shape int) (*rlwe.Ciphertext, []complex128) {
	t.Helper()
	target := sparseInput(shape)
	pt := ckks.NewPlaintext(params, params.MaxLevel())
	pt.LogDimensions.Cols = sparseLogSlots
	if err := ckks.NewEncoder(params).Encode(target, pt); err != nil {
		t.Fatal(err)
	}
	return prefixFixtureEncrypt(t, params, sk, id, pt), target
}

func prefixFixtureEncrypt(t *testing.T, params ckks.Parameters, sk *rlwe.SecretKey, id string, pt *rlwe.Plaintext) *rlwe.Ciphertext {
	t.Helper()
	ct := ckks.NewCiphertext(params, 1, pt.Level())
	*ct.MetaData = *pt.MetaData
	r := params.RingQ().AtLevel(pt.Level())
	ring.NewUniformSampler(prefixFixturePRNG(t, id, "input-mask"), r).Read(ct.Value[1])
	sampler, err := ring.NewSampler(prefixFixturePRNG(t, id, "input-error"), r, params.Xe(), false)
	must(t, sampler, err).Read(ct.Value[0])
	r.NTT(ct.Value[0], ct.Value[0])
	r.MulCoeffsMontgomeryThenSub(ct.Value[1], sk.Value.Q, ct.Value[0])
	r.Add(ct.Value[0], pt.Value, ct.Value[0])
	return ct
}

func prefixBalancedSchedule(candidates, reps int, key string) []prefixTrial {
	out := make([]prefixTrial, 0, reps)
	for i := 0; i < reps; i += 2 {
		hash := sha256.Sum256([]byte(fmt.Sprintf("mollu-prefix-v1/%d/%s/order/%d", prefixMasterSeed, key, i/2)))
		seed := int64(binary.LittleEndian.Uint64(hash[:8]) >> 1)
		order := rand.New(rand.NewSource(seed)).Perm(candidates)
		reversed := slices.Clone(order)
		slices.Reverse(reversed)
		for j, p := range [][]int{order, reversed} {
			if i+j < reps {
				out = append(out, prefixTrial{seed, i + j, key, fmt.Sprintf("%s/input-%d", key, i+j), (i + j) % 5, p})
			}
		}
	}
	return out
}

func TestPrefixCampaignOrderAndPrecisionGates(t *testing.T) {
	for _, n := range []int{2, 5, 12} {
		schedule := prefixBalancedSchedule(n, 6, "ordering-fixture")
		replay := prefixBalancedSchedule(n, 6, "ordering-fixture")
		wins := make([]int, n*n)
		for i, p := range schedule {
			if !slices.Equal(p.Order, replay[i].Order) || p.Input == "" || p.Key != "ordering-fixture" {
				t.Fatalf("nonreproducible or unidentified trial %+v", p)
			}
			permutation := slices.Clone(p.Order)
			slices.Sort(permutation)
			for j, v := range permutation {
				if v != j {
					t.Fatalf("not a permutation: %v", p.Order)
				}
			}
			for j, first := range p.Order {
				for _, second := range p.Order[j+1:] {
					wins[first*n+second]++
				}
			}
		}
		for first := range n {
			for second := range n {
				if first != second && wins[first*n+second] != 3 {
					t.Fatalf("unbalanced %d before %d in %d candidates", first, second, n)
				}
			}
		}
	}
	for _, bad := range []complex128{complex(math.NaN(), 0), complex(0, math.Inf(1)), 2 * switchSlotTolerance} {
		if _, err := prefixSlotErrors([]complex128{bad}, []complex128{0}, switchSlotTolerance); err == nil {
			t.Fatalf("accepted out-of-contract slot %v", bad)
		}
	}
}

func prefixSlotErrors(got, want []complex128, tolerance float64) (*prefixComplexError, error) {
	if len(got) != len(want) || len(got) == 0 {
		return nil, fmt.Errorf("slot length mismatch or empty input")
	}
	var report prefixComplexError
	var squares float64
	for i, v := range got {
		d := cmplx.Abs(v - want[i])
		if math.IsNaN(d) || math.IsInf(d, 0) {
			return nil, fmt.Errorf("nonfinite slot %d", i)
		}
		report.Max = max(report.Max, d)
		squares += d * d
		if magnitude := cmplx.Abs(want[i]); magnitude >= prefixRelativeMin {
			report.Count++
			report.Relative = max(report.Relative, d/magnitude)
		}
	}
	report.RMS = math.Sqrt(squares / float64(len(got)))
	if math.IsInf(report.RMS, 0) || report.Max > tolerance {
		return &report, fmt.Errorf("precision violation %.9g exceeds %.9g", report.Max, tolerance)
	}
	return &report, nil
}

func preparePrefixCases(t *testing.T, name, key string, params ckks.Parameters, src, dst *rlwe.SecretKey) ([]prefixKernelCase, int64) {
	t.Helper()
	policies := []string{"singleton", "greedy", "alternative"}
	if name == "two-35" {
		policies = []string{"contiguous", "indexed"}
	}
	layouts := make([][]groupedIndices, len(policies))
	for i, policy := range policies {
		switch policy {
		case "indexed":
			layouts[i] = noncontiguous35Groups()
		case "contiguous":
			layouts[i] = intervalGroups(t, groupEnds(t, params.Parameters, "greedy"))
		default:
			layouts[i] = intervalGroups(t, groupEnds(t, params.Parameters, policy))
		}
	}
	start := time.Now()
	bank := makeIndexedPrefixBankWithPRNG(t, params.Parameters, src, dst,
		prefixFixturePRNG(t, key, "bank-masks"), prefixFixturePRNG(t, key, "bank-errors"), layouts...)
	setupNS := time.Since(start).Nanoseconds()
	var cases []prefixKernelCase
	for i, groups := range layouts {
		policy := policies[i]
		if policy == "alternative" && slices.Equal(groups, layouts[1]) {
			continue
		}
		sw := bank.prepareIndices(t, params.MaxLevel(), groups)
		for _, spec := range prefixModes {
			if (policy == "alternative" && spec.mode < prefixKeepQ) ||
				((name == "two-35" || name == "two-36") && spec.mode != prefixDivisionKeepQ) {
				continue
			}
			cases = append(cases, makePrefixCase(bank, sw, policy, spec.mode, spec.name, groups))
		}
	}
	return cases, setupNS
}

func makePrefixCase(bank prefixKeyBank, sw *prefixSwitch, policy string, mode prefixMode, modeName string, groups []groupedIndices) prefixKernelCase {
	params := bank.params
	q, p, n := params.QCount(), params.PCount(), params.N()
	rows := len(sw.groups)
	rowBytes := 2 * n * (q + p) * 8
	var serialized int
	for _, row := range bank.rows {
		serialized += row.row[0].BinarySize() + row.row[1].BinarySize()
	}
	var indices [][]int
	for _, group := range groups {
		indices = append(indices, group.members())
	}
	digit, bound := prefixBounds(sw, params)
	return prefixKernelCase{
		stats: prefixKernelStats{
			Policy: policy, Mode: modeName, Rows: rows, Groups: indices,
			KeyPayload: rows * rowBytes, SharedPayload: len(bank.rows) * rowBytes, SerializedRows: serialized,
			ScratchPayload:   n * (2*q + 3*(q+p)) * 8,
			Transforms:       sw.limbNTTs(mode),
			LiftCoordinates:  n * (rows*(q+p) - q + 2*q),
			ExternalProducts: 2 * n * rows * (q + p), ScalarProducts: 3 * n * q,
			CoeffBound: bound.RatString(), DigitErrorBound: digit.RatString(),
		},
		sw: sw, mode: mode,
	}
}

func runPrefixProfile(t *testing.T, name string, p []uint64, reps, keyIndex int) prefixProfile {
	t.Helper()
	params := prefixCKKS(t, 15, p)
	key := fmt.Sprintf("%s/key-%d", name, keyIndex)
	src := prefixFixtureSecret(t, params, key, "source-secret")
	dst := prefixFixtureSecret(t, params, key, "target-secret")
	cases, generation := preparePrefixCases(t, name, key, params, src, dst)
	state := prefixProfile{
		Name: name, Key: key, ParamsP: p, LogQP: params.LogQP(), SetupNS: generation,
		Trials: prefixBalancedSchedule(len(cases), reps, key),
	}
	inputs := make([]*rlwe.Ciphertext, max(1, reps))
	targets := make([][]complex128, len(inputs))
	decoded := make([][]complex128, len(inputs))
	for i := range inputs {
		inputs[i], targets[i] = prefixFixtureInput(t, params, src, fmt.Sprintf("%s/input-%d", key, i), i%5)
		decoded[i] = prefixDecode(t, params, inputs[i], src)
	}
	out := rlwe.NewCiphertext(params, 1, params.MaxLevel())
	ref := rlwe.NewCiphertext(params, 1, params.MaxLevel())
	valid := true
	for _, c := range cases {
		for i, in := range inputs {
			if i == 0 {
				c.sw.trace = &c.stats.Trace
			}
			c.sw.apply(in, out, c.mode)
			c.sw.trace = nil
			if i == 0 && c.stats.Trace.total() != c.stats.Transforms {
				t.Fatalf("%s/%s static %d versus observed %d transforms", c.stats.Policy, c.stats.Mode, c.stats.Transforms, c.stats.Trace.total())
			}
			if out.Level() != in.Level() || out.LogSlots() != in.LogSlots() || out.Degree() != 1 || out.Scale.Cmp(in.Scale) != 0 || !out.IsNTT {
				t.Fatal("benchmark case changed output metadata")
			}
			if c.mode != prefixDivisionReference {
				c.sw.apply(in, ref, prefixDivisionReference)
				prefixEqual(t, ref, out)
			}
			value := prefixDecode(t, params, out, dst)
			c.stats.CoeffError = max(c.stats.CoeffError, prefixCoefficientError(t, params, in, out, src, dst))
			metrics := prefixInputErrors{Input: fmt.Sprintf("%s/input-%d", key, i)}
			var totalErr, addedErr error
			metrics.Total, totalErr = prefixSlotErrors(value, targets[i], switchSlotTolerance)
			metrics.Added, addedErr = prefixSlotErrors(value, decoded[i], 2*switchSlotTolerance)
			if totalErr != nil || addedErr != nil {
				valid = false
				metrics.Failure = fmt.Sprintf("total=%v incremental=%v", totalErr, addedErr)
				t.Errorf("%s %s/%s: %s", metrics.Input, c.stats.Policy, c.stats.Mode, metrics.Failure)
			}
			c.stats.Errors = append(c.stats.Errors, metrics)
		}
		prefixBound(t, c.sw, params, c.stats.CoeffError)
		state.Cases = append(state.Cases, c.stats)
	}
	if !valid || reps == 0 {
		return state
	}

	for _, index := range state.Trials[0].Order {
		c := cases[index]
		c.sw.apply(inputs[0], out, c.mode)
	}
	runtime.GC()
	var heap runtime.MemStats
	runtime.ReadMemStats(&heap)
	state.Heap = heap.HeapAlloc
	t.Logf("%s N=%d exact P=%v starting %d paired repetitions", key, params.N(), params.P(), reps)
	for _, trial := range state.Trials {
		for position, slot := range trial.Order {
			c := cases[slot]
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			start := time.Now()
			c.sw.apply(inputs[trial.Trial], out, c.mode)
			ns := time.Since(start).Nanoseconds()
			runtime.ReadMemStats(&after)
			state.Timings = append(state.Timings, prefixKernelTiming{
				Case: slot, Trial: trial.Trial, Position: position,
				Nanoseconds: ns, Bytes: after.TotalAlloc - before.TotalAlloc,
				Allocs: after.Mallocs - before.Mallocs, GC: after.NumGC - before.NumGC,
			})
		}
	}
	return state
}

func TestGroupedPrefixCampaign(t *testing.T) {
	path := os.Getenv("MOLLU_GROUPED_PREFIX_REPORT")
	if path == "" {
		t.Skip("set MOLLU_GROUPED_PREFIX_REPORT to capture the measured-size suite")
	}
	reps, err := strconv.Atoi(os.Getenv("MOLLU_GROUPED_PREFIX_REPS"))
	aux35 := os.Getenv("MOLLU_GROUPED_PREFIX_AUX35") == "1"
	aux36 := os.Getenv("MOLLU_GROUPED_PREFIX_AUX36") == "1"
	if err != nil || reps < 0 || reps > 20 || reps%2 != 0 || (reps == 0 && !aux36) || (aux35 && aux36) {
		t.Fatal("set MOLLU_GROUPED_PREFIX_REPS to an even count from 2 to 20, or 0 for the two-36 calibration")
	}
	keySets := 1
	if raw := os.Getenv("MOLLU_GROUPED_PREFIX_KEYSETS"); raw != "" {
		keySets, err = strconv.Atoi(raw)
		if err != nil || keySets < 1 || keySets > 8 {
			t.Fatal("set MOLLU_GROUPED_PREFIX_KEYSETS to a count from 1 to 8")
		}
	}
	procs := runtime.GOMAXPROCS(0)
	if procs > 2 {
		t.Fatal("limit GOMAXPROCS to two")
	}
	xs := fmt.Sprintf("%#v", prefixCKKS(t, 15, groupedSwitchTwoP).Xs())
	out := prefixCampaign{
		GoVersion: runtime.Version(), GOARCH: runtime.GOARCH, GOOS: runtime.GOOS, Workers: procs,
		MasterSeed: prefixMasterSeed, Reps: reps, KeySets: keySets,
		N: 32768, Q: groupedSwitchQ, Level: len(groupedSwitchQ) - 1, STolerance: switchSlotTolerance,
		RelativeMin: prefixRelativeMin, Slots: sparseSlots, Scale: 1 << 31, Xs: xs, Xe: fmt.Sprintf("%#v", rlwe.DefaultXe),
	}
	for key := range keySets {
		if aux35 {
			out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-35", prefixAux35(t), reps, key))
		} else if aux36 {
			out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-36", prefixAux36(t), reps, key))
		} else {
			out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-42", groupedSwitchTwoP, reps, key))
			runtime.GC()
			out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-37", prefixAux37(t), reps, key))
		}
		runtime.GC()
	}
	out.PeakRSS = processPeakRSS(t)
	serialized, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, append(serialized, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}

func TestAsymmetricIsolatedSwitch(t *testing.T) {
	path := os.Getenv("MOLLU_ASYMMETRIC_SWITCH_REPORT")
	if path == "" {
		t.Skip("set MOLLU_ASYMMETRIC_SWITCH_REPORT for a full-degree isolated correctness check")
	}
	var results []prefixProfile
	for _, basis := range asymmetricBases[1:] {
		params := prefixCKKS(t, 15, basis.p)
		key := "isolated/" + basis.name
		src := prefixFixtureSecret(t, params, key, "source-secret")
		dst := prefixFixtureSecret(t, params, key, "target-secret")
		groups := intervalGroups(t, groupEnds(t, params.Parameters, "greedy"))
		bank := makeIndexedPrefixBankWithPRNG(t, params.Parameters, src, dst,
			prefixFixturePRNG(t, key, "bank-masks"), prefixFixturePRNG(t, key, "bank-errors"), groups)
		sw := bank.prepareIndices(t, params.MaxLevel(), groups)
		c := makePrefixCase(bank, sw, "greedy", prefixDivisionKeepQ, "division-reuse-and-keep-q-ntt", groups)
		in, target := prefixFixtureInput(t, params, src, key+"/input-0", 0)
		out := rlwe.NewCiphertext(params, 1, in.Level())
		ref := rlwe.NewCiphertext(params, 1, in.Level())
		sw.apply(in, ref, prefixDivisionReference)
		sw.trace = &c.stats.Trace
		sw.apply(in, out, c.mode)
		sw.trace = nil
		prefixEqual(t, ref, out)
		c.stats.CoeffError = prefixCoefficientError(t, params, in, out, src, dst)
		prefixBound(t, sw, params, c.stats.CoeffError)
		slot := prefixDecode(t, params, out, dst)
		total, err := prefixSlotErrors(slot, target, switchSlotTolerance)
		total = must(t, total, err)
		added, err := prefixSlotErrors(slot, prefixDecode(t, params, in, src), 2*switchSlotTolerance)
		added = must(t, added, err)
		c.stats.Errors = []prefixInputErrors{{Input: key + "/input-0", Total: total, Added: added}}
		t.Logf("%s max coefficient=%d complex=%g trace=%d", key, c.stats.CoeffError, total.Max, c.stats.Trace.total())
		results = append(results, prefixProfile{Name: basis.name, Key: key, ParamsP: basis.p,
			LogQP: params.LogQP(), Cases: []prefixKernelStats{c.stats}})
	}
	record := struct {
		N        int             `json:"n"`
		Q        []uint64        `json:"q"`
		Seed     int             `json:"master_seed"`
		Profiles []prefixProfile `json:"profiles"`
	}{32768, groupedSwitchQ, prefixMasterSeed, results}
	data, err := json.MarshalIndent(record, "", "  ")
	data = must(t, data, err)
	if err := os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
