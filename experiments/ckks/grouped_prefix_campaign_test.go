package refresh

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"slices"
	"strconv"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const switchSlotTolerance = 2e-4

type prefixKernelStats struct {
	Policy           string  `json:"policy"`
	Mode             string  `json:"mode"`
	Ends             []int   `json:"group_end_exclusive,omitempty"`
	Groups           [][]int `json:"group_q_indices,omitempty"`
	Rows             int     `json:"active_rows"`
	KeyPayload       int     `json:"active_key_coefficient_bytes"`
	SharedPayload    int     `json:"shared_bank_coefficient_bytes"`
	NativeSerialized int     `json:"native_serialized_bytes,omitempty"`
	Transforms       int     `json:"forward_and_inverse_ntt_limbs,omitempty"`
	LiftCoordinates  int     `json:"digit_and_lowering_lift_coordinates,omitempty"`
	ExternalProducts int     `json:"external_product_coefficient_multiplies,omitempty"`
	ScalarProducts   int     `json:"scale_and_lowering_coefficient_multiplies,omitempty"`
	CoeffError       uint64  `json:"max_incremental_coefficient_error"`
	SlotError        float64 `json:"max_absolute_complex_slot_error"`
	AddedSlotError   float64 `json:"max_incremental_complex_slot_error"`
	WithinTolerance  bool    `json:"within_sampled_tolerance"`
}

type prefixKernelTiming struct {
	Case        int    `json:"case_index"`
	Trial       int    `json:"trial"`
	Position    int    `json:"position"`
	Input       int    `json:"input_index"`
	Nanoseconds int64  `json:"wall_ns"`
	Bytes       uint64 `json:"allocated_bytes"`
	GC          uint32 `json:"gc_cycles"`
}

type prefixProfile struct {
	Name    string               `json:"name"`
	ParamsP []uint64             `json:"common_exact_p"`
	NativeP []uint64             `json:"native_p,omitempty"`
	LogQP   float64              `json:"common_exact_log2_qp"`
	Cases   []prefixKernelStats  `json:"cases"`
	Timings []prefixKernelTiming `json:"timings"`
}

type prefixCampaign struct {
	GoVersion  string          `json:"go_version"`
	GOARCH     string          `json:"goarch"`
	GOOS       string          `json:"goos"`
	Workers    int             `json:"gomaxprocs"`
	N          int             `json:"n"`
	Q          []uint64        `json:"q"`
	Level      int             `json:"input_and_output_level"`
	STolerance float64         `json:"sampled_absolute_complex_slot_tolerance"`
	Slots      int             `json:"slots"`
	Scale      float64         `json:"scale"`
	Xs         string          `json:"secret_sampler"`
	Xe         string          `json:"error_sampler"`
	Profiles   []prefixProfile `json:"profiles"`
}

type prefixKernelCase struct {
	stats prefixKernelStats
	run   func(*rlwe.Ciphertext, *rlwe.Ciphertext)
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

func preparePrefixCases(t *testing.T, name string, params ckks.Parameters, src, dst *rlwe.SecretKey) []prefixKernelCase {
	t.Helper()
	if name == "two-35" {
		return prepareIndexedCases(t, params, src, dst)
	}
	policies := []string{"singleton", "greedy", "alternative"}
	layouts := make([][]int, len(policies))
	for i, policy := range policies {
		layouts[i] = groupEnds(t, params.Parameters, policy)
	}
	bank := makePrefixKeyBank(t, params.Parameters, src, dst, layouts...)
	q, n := params.QCount(), params.N()
	cases := make([]prefixKernelCase, 0, 10)
	for i, ends := range layouts {
		policy := policies[i]
		if policy == "alternative" && slices.Equal(ends, layouts[1]) {
			continue
		}
		sw := bank.prepare(t, params.MaxLevel(), ends)
		for _, spec := range prefixModes {
			mode := spec.mode
			if (policy == "alternative" && mode < prefixKeepQ) ||
				(name == "two-36" && mode != prefixDivisionKeepQ) {
				continue
			}
			c := makePrefixCase(bank, sw, policy, mode, spec.name)
			c.stats.Ends = ends
			cases = append(cases, c)
		}
	}
	if name == "two-42" {
		p56 := prefixCKKS(t, params.LogN(), groupedSwitchOneP)
		key, _ := groupedNativeKey(p56.Parameters, src, dst)
		eval := rlwe.NewEvaluator(p56, nil)
		cases = append(cases, prefixKernelCase{
			stats: prefixKernelStats{
				Policy: "singleton", Mode: "native-one-56-different-p", Rows: len(key.Value),
				KeyPayload: 2 * n * (q + 1) * len(key.Value) * 8, NativeSerialized: key.BinarySize(),
			},
			run: func(in, out *rlwe.Ciphertext) {
				if err := eval.ApplyEvaluationKey(in, key, out); err != nil {
					t.Fatal(err)
				}
			},
		})
	}
	return cases
}

func makePrefixCase(bank prefixKeyBank, sw *prefixSwitch, policy string, mode prefixMode, modeName string) prefixKernelCase {
	params := bank.params
	q, p, n := params.QCount(), params.PCount(), params.N()
	rows := len(sw.groups)
	rowBytes := 2 * n * (q + p) * 8
	return prefixKernelCase{
		stats: prefixKernelStats{
			Policy: policy, Mode: modeName, Rows: rows,
			KeyPayload: rows * rowBytes, SharedPayload: len(bank.rows) * rowBytes,
			Transforms:       sw.limbNTTs(mode),
			LiftCoordinates:  n * (rows*(q+p) - q + 2*q),
			ExternalProducts: 2 * n * rows * (q + p), ScalarProducts: 3 * n * q,
		},
		run: func(in, out *rlwe.Ciphertext) { sw.apply(in, out, mode) },
	}
}

func prepareIndexedCases(t *testing.T, params ckks.Parameters, source, target *rlwe.SecretKey) []prefixKernelCase {
	t.Helper()
	interval := intervalGroups(t, groupEnds(t, params.Parameters, "greedy"))
	indexed := noncontiguous35Groups()
	bank := makeIndexedPrefixBank(t, params.Parameters, source, target, interval, indexed)
	var cases []prefixKernelCase
	for i, groups := range [][]groupedIndices{interval, indexed} {
		sw := bank.prepareIndices(t, params.MaxLevel(), groups)
		c := makePrefixCase(bank, sw, []string{"contiguous", "indexed"}[i],
			prefixDivisionKeepQ, "division-reuse-and-keep-q-ntt")
		for _, group := range groups {
			c.stats.Groups = append(c.stats.Groups, group.members())
		}
		cases = append(cases, c)
	}
	return cases
}

func runPrefixProfile(t *testing.T, name string, p []uint64, reps int) prefixProfile {
	t.Helper()
	params := prefixCKKS(t, 15, p)
	keys := rlwe.NewKeyGenerator(params)
	src, dst := keys.GenSecretKeyNew(), keys.GenSecretKeyNew()
	cases := preparePrefixCases(t, name, params, src, dst)
	state := prefixProfile{Name: name, ParamsP: p, LogQP: params.LogQP()}
	if name == "two-42" {
		state.NativeP = groupedSwitchOneP
	}
	inputs := make([]*rlwe.Ciphertext, 5)
	targets := make([][]complex128, len(inputs))
	decoded := make([][]complex128, len(inputs))
	for i := range inputs {
		inputs[i], targets[i] = prefixInput(t, params, src, i)
		decoded[i] = prefixDecode(t, params, inputs[i], src)
	}
	out := rlwe.NewCiphertext(params, 1, params.MaxLevel())
	for _, c := range cases {
		for i, in := range inputs {
			c.run(in, out)
			if out.Level() != in.Level() || out.LogSlots() != in.LogSlots() || out.Degree() != 1 || out.Scale.Cmp(in.Scale) != 0 || !out.IsNTT {
				t.Fatal("benchmark case changed output metadata")
			}
			value := prefixDecode(t, params, out, dst)
			c.stats.CoeffError = max(c.stats.CoeffError, prefixCoefficientError(t, params, in, out, src, dst))
			c.stats.SlotError = max(c.stats.SlotError, maxError(value, targets[i]))
			c.stats.AddedSlotError = max(c.stats.AddedSlotError, maxError(value, decoded[i]))
		}
		c.stats.WithinTolerance = c.stats.SlotError <= switchSlotTolerance
		if name == "two-35" && !c.stats.WithinTolerance {
			t.Logf("skipping timing because %s exceeded the common precision threshold", c.stats.Policy)
			reps = 0
		}
		if math.IsNaN(c.stats.SlotError) || math.IsInf(c.stats.SlotError, 0) {
			t.Fatalf("nonfinite error for %s/%s", c.stats.Policy, c.stats.Mode)
		}
		state.Cases = append(state.Cases, c.stats)
	}
	runtime.GC()
	t.Logf("%s N=%d exact P=%v common exposure rows=%d starting %d paired repetitions",
		name, params.N(), params.P(), state.Cases[0].SharedPayload/(2*params.N()*(params.QCount()+params.PCount())*8), reps)
	for trial := range reps {
		idx := trial % len(inputs)
		for position := range cases {
			slot := (trial + position) % len(cases)
			if trial%2 != 0 {
				slot = len(cases) - 1 - slot
			}
			c := cases[slot]
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			start := time.Now()
			c.run(inputs[idx], out)
			ns := time.Since(start).Nanoseconds()
			runtime.ReadMemStats(&after)
			state.Timings = append(state.Timings, prefixKernelTiming{
				Case: slot, Trial: trial, Position: position, Input: idx,
				Nanoseconds: ns, Bytes: after.TotalAlloc - before.TotalAlloc, GC: after.NumGC - before.NumGC,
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
	if err != nil || reps < 0 || reps > 20 || (reps == 0 && !aux36) {
		t.Fatal("set MOLLU_GROUPED_PREFIX_REPS to a count from 1 to 20, or 0 for the two-36 calibration")
	}
	procs := runtime.GOMAXPROCS(0)
	if procs > 2 {
		t.Fatal("limit GOMAXPROCS to two")
	}
	xs := fmt.Sprintf("%#v", prefixCKKS(t, 15, groupedSwitchTwoP).Xs())
	out := prefixCampaign{
		GoVersion: runtime.Version(), GOARCH: runtime.GOARCH, GOOS: runtime.GOOS, Workers: procs,
		N: 32768, Q: groupedSwitchQ, Level: len(groupedSwitchQ) - 1, STolerance: switchSlotTolerance,
		Slots: sparseSlots, Scale: 1 << 31, Xs: xs, Xe: fmt.Sprintf("%#v", rlwe.DefaultXe),
	}
	if aux35 {
		out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-35", prefixAux35(t), reps))
	} else if aux36 {
		out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-36", prefixAux36(t), reps))
	} else {
		out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-42", groupedSwitchTwoP, reps))
		runtime.GC()
		out.Profiles = append(out.Profiles, runPrefixProfile(t, "two-37", prefixAux37(t), reps))
	}
	serialized, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, append(serialized, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
