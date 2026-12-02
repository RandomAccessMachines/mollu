package refresh

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"math"
	"reflect"
	"slices"
	"testing"
)

var pipelineStages = []string{
	"copy_and_drop", "scale_down", "dense_to_sparse", "aggregate_return", "trace",
	"coeffs_to_slots", "eval_mod", "slots_to_coeffs", "application",
}

func pipelineSHA(s string) bool {
	decoded, err := hex.DecodeString(s)
	return err == nil && len(decoded) == sha256.Size
}

func acceptPipelineSample(s pipelineSample, want pipelineInput, logSlots int) error {
	if s.OnlineNS <= 0 || s.Input != want || len(s.Cycles) != 2 || !pipelineSHA(want.SHA256) {
		return fmt.Errorf("missing timing or cycles, or initial input pairing mismatch")
	}
	input := want.SHA256
	var covered int64
	for _, cycle := range s.Cycles {
		if cycle.Failure != "" {
			return fmt.Errorf("cycle failure: %s", cycle.Failure)
		}
		if cycle.Source != input || !pipelineSHA(cycle.Output) {
			return fmt.Errorf("wrong ciphertext chain")
		}
		input = cycle.Output
		if len(cycle.Stages) != len(pipelineStages) {
			return fmt.Errorf("missing pipeline stage")
		}
		for j, stage := range cycle.Stages {
			if stage.Name != pipelineStages[j] || stage.NS <= 0 {
				return fmt.Errorf("invalid stage timing %s", stage.Name)
			}
			covered += stage.NS
		}
		a := cycle.Accuracy
		if a == nil || a.Level != 2 || a.Degree != 1 || a.LogSlots != logSlots || a.Rows != 0 ||
			!a.NTT || !a.Batched || a.Montgomery || a.BitReversed ||
			a.Scale <= 0 || !asymmetricFinite(a.Scale) || math.Abs(math.Log2(a.Scale)-31) > 1e-9 {
			return fmt.Errorf("missing or invalid output metadata")
		}
		for _, v := range [...]float64{a.Max, a.RMS, a.Relative, a.Imag} {
			if v < 0 || !asymmetricFinite(v) {
				return fmt.Errorf("nonfinite or invalid precision metric")
			}
		}
		if a.Max > asymmetricTolerance || a.RMS > a.Max+1e-15 || a.Imag > a.Max+1e-15 || a.Count < 0 || a.Count > 1<<logSlots {
			return fmt.Errorf("output violates the complex error contract")
		}
	}
	if covered > s.OnlineNS {
		return fmt.Errorf("stage timings exceed whole online time")
	}
	return nil
}

func acceptPipelineReport(r pipelineReport) error {
	if r.Mode == pipelineBalancedCap &&
		(r.ExpectedDraws != len(balancedCapOrders) || r.ExpectedPairs != 2) {
		return fmt.Errorf("invalid balanced cap campaign dimensions")
	}
	if len(r.Blocks) != r.ExpectedDraws || r.ExpectedDraws < 1 || r.ExpectedPairs < 1 {
		return fmt.Errorf("missing required independent key draws or timed inputs")
	}
	seenInputs := make(map[string]bool)
	seenBridge := make(map[string]bool)
	seenPIDs := make(map[int]bool)
	for i, block := range r.Blocks {
		order := pipelineOrder(r.Mode, i)
		if block.Draw != i || len(block.Workers) != len(order) || len(block.Manifests) != len(order) || len(block.Inputs) != r.ExpectedPairs+1 ||
			block.FixtureNS <= 0 || block.IssuerNS <= 0 {
			return fmt.Errorf("incomplete key block %d", i)
		}
		for j, x := range block.Inputs {
			if x.Fixture != pipelineFixtureID(r.Mode, i, j) || !pipelineSHA(x.SHA256) || seenInputs[x.SHA256] {
				return fmt.Errorf("wrong or repeated encrypted input in block %d", i)
			}
			seenInputs[x.SHA256] = true
		}
		shared := make(map[string]pipelineKey)
		for j, w := range block.Workers {
			m := block.Manifests[j]
			if w.Failure != "" {
				return fmt.Errorf("worker failed in draw %d (%s): %s", i, w.Arm, w.Failure)
			}
			if w.PID < 1 || seenPIDs[w.PID] || w.Arm != order[j] || m.Arm != w.Arm || m.LogN != r.LogN || m.LogSlots != r.LogSlots ||
				w.Warmups != 1 || w.WarmupInput != block.Inputs[0] || len(w.Samples) != r.ExpectedPairs ||
				len(m.Keys) == 0 || len(m.Keys) != len(w.LoadedIDs) ||
				w.PublicSetupNS <= 0 || w.KeyLoadNS <= 0 || w.BindNS <= 0 || w.InputLoadNS <= 0 || w.RSS <= 0 ||
				w.LoadedHeap <= w.PlanHeap || w.ReturnScratch <= 0 || w.ReturnOutput <= 0 ||
				!isNativePipeline(w.Arm) != (w.GroupedScratch > 0) {
				return fmt.Errorf("incomplete or inconsistent %s worker in block %d", w.Arm, i)
			}
			seenPIDs[w.PID] = true
			if err := acceptPipelineInventory(m, w, r.Layout, r.Bases, shared); err != nil {
				return fmt.Errorf("draw %d %s: %w", i, w.Arm, err)
			}
			for k, sample := range w.Samples {
				if err := acceptPipelineSample(sample, block.Inputs[k+1], r.LogSlots); err != nil {
					return fmt.Errorf("draw %d %s sample %d: %w", i, w.Arm, k, err)
				}
			}
		}
		if r.Mode == "mixed-one-p" || r.Mode == "mixed-two-p" {
			if err := acceptMixedBlock(block, r); err != nil {
				return fmt.Errorf("draw %d: %w", i, err)
			}
		}
		if isCapComparison(r.Mode) {
			if err := acceptCappedPipelineBlock(block); err != nil {
				return fmt.Errorf("draw %d: %w", i, err)
			}
		}
		token := shared["bridge"].SHA256
		if token == "" || seenBridge[token] {
			return fmt.Errorf("missing shared bridge or reused independent key draw")
		}
		seenBridge[token] = true
	}
	return nil
}

func acceptMixedBlock(b pipelineBlock, r pipelineReport) error {
	var sharedReturn *pipelineKey
	var mixed *pipelineWorker
	var mixedKeys []pipelineKey
	for i, m := range b.Manifests {
		if isMixedTrace(m.Arm) {
			mixed, mixedKeys = &b.Workers[i], m.Keys
		}
		if r.Mode == "mixed-two-p" && m.Arm == pipelineNative {
			continue
		}
		for _, key := range m.Keys {
			if key.Kind != pipelineReturnKind {
				continue
			}
			if sharedReturn != nil && !compatiblePipelineKey(*sharedReturn, key) {
				return fmt.Errorf("comparison arms do not load the same realized return")
			}
			clone := key
			sharedReturn = &clone
		}
	}
	if mixed == nil || sharedReturn == nil {
		return fmt.Errorf("missing mixed or common-return deployment")
	}
	if b.Draw != 0 {
		return nil
	}
	if len(b.MixedPhase) != 2 {
		return fmt.Errorf("missing two-cycle mixed phase receipt")
	}
	for i, cycle := range b.MixedPhase {
		actual := mixed.Samples[0].Cycles[i]
		if cycle.Cycle != i+1 || cycle.Input != actual.Source || cycle.Projection != actual.Output ||
			!pipelineSHA(cycle.Trace) || len(cycle.Steps) != r.LogN-r.LogSlots-1 {
			return fmt.Errorf("mixed phase receipt does not match the paired ciphertext chain")
		}
		for j, step := range cycle.Steps {
			kind := pipelineGroupedKind
			if j == 0 {
				kind = pipelineNativeKind
			}
			if !slices.ContainsFunc(mixedKeys, func(key pipelineKey) bool {
				return key.ID == step.KeyID && key.Galois == step.Galois && key.Kind == kind &&
					slices.ContainsFunc(key.Consumes, func(use pipelineUse) bool {
						return use.Stage == "trace" && use.Detail == fmt.Sprintf("step_%d", j)
					})
			}) {
				return fmt.Errorf("mixed phase step %d lacks the declared material", j)
			}
		}
	}
	return nil
}

func acceptPipelineInventory(m pipelineManifest, w pipelineWorker, layout string, bases map[string]pipelineBasis, issued map[string]pipelineKey) error {
	grouped := !isNativePipeline(m.Arm)
	if (grouped && m.Layout != layout) || (!grouped && m.Layout != "") {
		return fmt.Errorf("worker used unselected Trace layout")
	}
	seen := make(map[string]bool)
	var bytes, raw int64
	var returns, bridges, relins int
	for i, k := range m.Keys {
		basis, ok := bases[k.Basis]
		expect := int64(k.Rows * 16 * (1 << m.LogN) * (len(basis.Q) + len(basis.P)))
		if !ok || k.ID != w.LoadedIDs[i] || seen[k.ID] || k.Rows < 1 || len(k.Consumes) < 1 || k.Format == "" ||
			!pipelineSHA(k.SHA256) || k.CoefficientBytes != expect || k.SerializedBytes <= expect {
			return fmt.Errorf("invalid loaded key %q", k.ID)
		}
		switch k.Kind {
		case pipelineBridgeKind:
			bridges++
		case pipelineReturnKind:
			returns++
			if k.Rows != 1 {
				return fmt.Errorf("return worker retained multiple rows")
			}
		case pipelineRelinKind:
			relins++
		}
		if other, ok := issued[k.ID]; ok && !compatiblePipelineKey(k, other) {
			return fmt.Errorf("incompatible realized shared key %q", k.ID)
		}
		issued[k.ID] = k
		seen[k.ID] = true
		bytes += k.SerializedBytes
		raw += k.CoefficientBytes
	}
	if returns != 1 || bridges != 1 || relins != 1 || bytes != w.LoadedSerialized || raw != w.LoadedCoeff ||
		!slices.IsSorted(w.LoadedIDs) {
		return fmt.Errorf("incomplete loaded key totals")
	}
	return nil
}

func compatiblePipelineKey(a, b pipelineKey) bool {
	// Compatible material can serve a different subset of operations in
	// each arm. All payload and realized-material fields must agree.
	a.Consumes, b.Consumes = nil, nil
	return reflect.DeepEqual(a, b)
}

func TestMinimalPipelineAcceptanceRejectsBadCycles(t *testing.T) {
	input := pipelineInput{0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
	firstHash := "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
	secondHash := "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
	accuracy := pipelineAccuracy{Degree: 1, Level: 2, LogSlots: 7, Scale: 1 << 31, NTT: true, Batched: true}
	stages := make([]pipelineStage, len(pipelineStages))
	for i, name := range pipelineStages {
		stages[i] = pipelineStage{name, 1}
	}
	build := func() pipelineSample {
		a, b := accuracy, accuracy
		return pipelineSample{Input: input, OnlineNS: 100, Cycles: []pipelineCycleRecord{
			{Source: input.SHA256, Output: firstHash, Stages: stages, Accuracy: &a},
			{Source: firstHash, Output: secondHash, Stages: stages, Accuracy: &b},
		}}
	}
	if err := acceptPipelineSample(build(), input, 7); err != nil {
		t.Fatalf("valid fixture rejected: %v", err)
	}
	for name, corrupt := range map[string]func(*pipelineSample){
		"missing cycles": func(s *pipelineSample) { s.Cycles = s.Cycles[:1] },
		"nonfinite":      func(s *pipelineSample) { s.Cycles[1].Accuracy.Max = math.Inf(1) },
		"bad scale":      func(s *pipelineSample) { s.Cycles[1].Accuracy.Scale = -1 },
		"accuracy":       func(s *pipelineSample) { s.Cycles[1].Accuracy.Max = 2 * asymmetricTolerance },
		"unchained":      func(s *pipelineSample) { s.Cycles[1].Source = input.SHA256 },
		"missing timing": func(s *pipelineSample) { s.OnlineNS = 0 },
		"bit order":      func(s *pipelineSample) { s.Cycles[0].Accuracy.BitReversed = true },
	} {
		t.Run(name, func(t *testing.T) {
			c := build()
			corrupt(&c)
			if err := acceptPipelineSample(c, input, 7); err == nil {
				t.Fatal("bad sample was accepted")
			}
		})
	}
}
