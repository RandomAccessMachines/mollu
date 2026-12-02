package refresh

import (
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func isMixedTrace(arm string) bool {
	return arm == pipelineMixedOne || arm == pipelineMixedTwo || arm == pipelineMixedOneCap
}

func usesNativeTrace(arm string, step int) bool {
	return isNativePipeline(arm) || (isMixedTrace(arm) && step == 0)
}

func bindPipelineEvaluator(t testing.TB, p pipelineProfile, m pipelineManifest, keys pipelineLoadedKeys) minimalPipeline {
	t.Helper()
	suffix, err := p.plan.bind(keys.native)
	r := p.returnParams(m.Arm)
	eval := minimalPipeline{must(t, suffix, err), keys.low, newSparseReturnKernel(r, p.scale()), keys.aggregate, nil, p.logSlots}
	for step, g := range p.gals {
		if usesNativeTrace(m.Arm, step) {
			if err := p.plan.validateNativeGalois(keys.native, g, p.one.BootstrappingParameters.MaxLevel()); err != nil {
				t.Fatal(err)
			}
		}
	}
	if isNativePipeline(m.Arm) {
		return eval
	}
	layout := p.layout(t, m.Layout)
	if isMixedTrace(m.Arm) {
		if len(p.gals) < 2 || len(keys.trace) != len(p.gals)-1 ||
			!slices.Equal(p.one.BootstrappingParameters.Q(), p.two.Q()) {
			t.Fatal("incompatible Q handoff or mixed Trace chain")
		}
		g := p.gals[0]
		nativeQ, groupedQ := p.one.BootstrappingParameters.RingQ(), p.two.RingQ()
		for i, limb := range nativeQ.SubRings {
			if limb.PrimitiveRoot != groupedQ.SubRings[i].PrimitiveRoot {
				t.Fatalf("NTT root differs at shared Q limb %d", i)
			}
		}
		tail := p
		tail.gals = p.gals[1:]
		eval.trace = preparePipelineTrace(t, tail, keys.trace, layout)
		eval.trace.nativeFirst = suffix.eval.Evaluator
		eval.trace.firstGalois = g
	} else {
		eval.trace = preparePipelineTrace(t, p, keys.trace, layout)
	}
	return eval
}

func (trace *pipelineTrace) normalizeMixed(in *rlwe.Ciphertext) {
	q := trace.path.params.RingQ()
	*trace.normalized.MetaData = *in.MetaData
	for j := range in.Value {
		q.MulScalarBigint(in.Value[j], trace.inverse, trace.normalized.Value[j])
	}
}

func (trace *pipelineTrace) mixedRotation(t testing.TB, step int) *rlwe.Ciphertext {
	t.Helper()
	if step != 0 {
		return trace.path.applyStep(t, trace.normalized, step-1)
	}
	if err := trace.nativeFirst.Automorphism(trace.normalized, trace.firstGalois, trace.path.rotated); err != nil {
		t.Fatal(err)
	}
	return trace.path.rotated
}

type mixedStepPhase struct {
	Galois           uint64 `json:"galois"`
	KeyID            string `json:"key_id"`
	Kernel           string `json:"kernel"`
	Local            string `json:"local_residual_linf"`
	TraceOnly        string `json:"trace_only_residual_linf"`
	WithReturn       string `json:"residual_with_return_linf"`
	PropagatedReturn string `json:"propagated_return_residual_linf"`
}

type mixedCyclePhase struct {
	Cycle            int              `json:"cycle"`
	Input            string           `json:"input_sha256"`
	Projection       string           `json:"projection_sha256"`
	InputPhase       string           `json:"input_phase_residual_linf_q0"`
	Bridge           string           `json:"bridge_phase_residual_linf_q0"`
	Return           string           `json:"return_phase_residual_linf_q"`
	NormalizedReturn string           `json:"normalized_return_residual_linf_q"`
	Trace            string           `json:"final_trace_ciphertext_sha256"`
	Steps            []mixedStepPhase `json:"steps"`
}

func decryptCoefficientPhase(params ckks.Parameters, key *rlwe.SecretKey, ct *rlwe.Ciphertext) ring.Poly {
	phase := rlwe.NewDecryptor(params, key).DecryptNew(ct).Value
	params.RingQ().AtLevel(ct.Level()).INTT(phase, phase)
	return phase
}

// Replay C's first measured input under its actual realized keys entirely
// outside the worker timers. The caller still holds the encryption secrets.
func inspectMixedPipeline(t testing.TB, p pipelineProfile, dir string, manifest pipelineManifest, fixture asymmetricFixture, sample pipelineSample) []mixedCyclePhase {
	t.Helper()
	keys := loadPipelineKeys(t, dir, p, manifest)
	eval := bindPipelineEvaluator(t, p, manifest, keys)
	params := p.one.BootstrappingParameters
	ct := readPipelineCipher(t, pipelineCipherPath(dir, 1, 0))
	clear := pipelineFixture(p.logSlots, sample.Input.Fixture)
	dense := asymmetricExtend(params, fixture.main)
	sparse := asymmetricExtend(eval.kernel.params, fixture.sparse)
	q0 := params.RingQ().AtLevel(0)
	observations := make([]mixedCyclePhase, 0, 2)
	for cycle, measured := range sample.Cycles {
		entry := mixedCyclePhase{Cycle: cycle + 1, Input: traceFingerprint(t, ct)}
		if entry.Input != measured.Source {
			t.Fatal("trusted replay lost the actual two-cycle input chain")
		}
		in := ct.CopyNew()
		in.Resize(1, 0)
		pt := ckks.NewPlaintext(params, 0)
		*pt.MetaData = *in.MetaData
		if err := ckks.NewEncoder(params).Encode(clear, pt); err != nil {
			t.Fatal(err)
		}
		q0.INTT(pt.Value, pt.Value)
		entry.InputPhase = asymmetricPhaseError(params, in, dense, pt.Value)
		scaled, _, err := eval.suffix.scaleDown(in)
		scaled = must(t, scaled, err)
		beforeBridge := decryptCoefficientPhase(params, dense, scaled)
		if err = eval.suffix.eval.ApplyEvaluationKey(scaled, keys.low, scaled); err != nil {
			t.Fatal(err)
		}
		entry.Bridge = asymmetricPhaseError(params, scaled, sparse, beforeBridge)
		intended := liftAsymmetric(eval.kernel.params, scaled, sparse, p.scale()).target
		raised, err := eval.kernel.run(scaled, []sparseReturnRow{keys.aggregate})
		raised = must(t, raised, err)
		entry.Return = asymmetricPhaseError(params, raised, dense, intended)
		trace := eval.trace
		trace.normalizeMixed(raised)
		entry.Steps, entry.NormalizedReturn = inspectMixedSteps(t, params, dense, trace, intended, p.gals)
		entry.Trace = traceFingerprint(t, trace.normalized)
		ct, _ = eval.finish(t, trace.normalized)
		entry.Projection = traceFingerprint(t, ct)
		if entry.Projection != measured.Output {
			t.Fatal("trusted mixed phase replay differs from the isolated worker")
		}
		observations = append(observations, entry)
		clear = clearApply(p.shape, clear)
	}
	return observations
}

func inspectMixedSteps(t testing.TB, params ckks.Parameters, dense *rlwe.SecretKey, trace *pipelineTrace, intended ring.Poly, gals []uint64) ([]mixedStepPhase, string) {
	t.Helper()
	q := params.RingQ()
	ideal, withoutSwitches, before := q.NewPoly(), q.NewPoly(), q.NewPoly()
	rotatedPhase, local, propagated, prevError := q.NewPoly(), q.NewPoly(), q.NewPoly(), q.NewPoly()
	observed, temp, returnOnly := q.NewPoly(), q.NewPoly(), q.NewPoly()
	decrypt := rlwe.NewDecryptor(params, dense)
	phase := func(ct *rlwe.Ciphertext, dst ring.Poly) {
		pt := decrypt.DecryptNew(ct)
		q.INTT(pt.Value, dst)
	}
	applyIdeal := func(poly ring.Poly, gal uint64) {
		tracePermute(q, poly, gal, temp)
		q.Add(poly, temp, poly)
	}
	q.MulScalarBigint(intended, trace.inverse, ideal)
	phase(trace.normalized, withoutSwitches)
	q.Sub(withoutSwitches, ideal, prevError)
	starting := asymmetricCoefficientNorm(q, prevError)
	steps := make([]mixedStepPhase, 0, len(gals))
	for j, g := range gals {
		phase(trace.normalized, before)
		rotated := trace.mixedRotation(t, j)
		if !rotated.MetaData.Equal(trace.normalized.MetaData) || rotated.Level() != q.Level() || rotated.Degree() != 1 {
			t.Fatal("mixed Trace changed the common Q representation")
		}
		phase(rotated, rotatedPhase)
		tracePermute(q, before, g, temp)
		q.Sub(rotatedPhase, temp, local)
		for i := range trace.normalized.Value {
			q.Add(trace.normalized.Value[i], rotated.Value[i], trace.normalized.Value[i])
		}
		applyIdeal(ideal, g)
		applyIdeal(withoutSwitches, g)
		phase(trace.normalized, observed)
		q.Sub(observed, ideal, propagated)
		applyIdeal(prevError, g)
		q.Add(prevError, local, prevError)
		if !traceEqual(q, prevError, propagated) {
			t.Fatalf("failed phase error recurrence at mixed Trace step %d", j)
		}
		q.Sub(observed, withoutSwitches, observed)
		q.Sub(withoutSwitches, ideal, returnOnly)
		kind := "grouped"
		kernel := "exact signed CRT and two-P centered lowering"
		if j == 0 {
			kind, kernel = "native", "pinned one-P gadget product and lowering"
		}
		steps = append(steps, mixedStepPhase{
			Galois: g, KeyID: fmt.Sprintf("%s-%d", kind, g), Kernel: kernel,
			Local: asymmetricCoefficientNorm(q, local), TraceOnly: asymmetricCoefficientNorm(q, observed),
			WithReturn: asymmetricCoefficientNorm(q, propagated), PropagatedReturn: asymmetricCoefficientNorm(q, returnOnly),
		})
	}
	// Compare the per-step forward signed negacyclic reference to the
	// ideal coefficient projection at the seven-step boundary.
	gap := params.N() / (2 * trace.normalized.Slots())
	if !traceEqual(q, ideal, asymmetricTraceTarget(q, intended, gap)) {
		t.Fatal("the mixed Trace ideal map disagrees with coefficient projection")
	}
	return steps, starting
}

const pipelineSmallMixedReportEnv = "MOLLU_PIPELINE_SMALL_MIXED_REPORT"

func TestMinimalMixedPipelineSmall(t *testing.T) {
	t.Run("shared_one_prime_return", func(t *testing.T) {
		runMinimalPipelineCampaign(t, 8, 5, "mixed-one-p", pipelineIndexed, 1, 1, "")
	})
	t.Run("shared_two_prime_return", func(t *testing.T) {
		runMinimalPipelineCampaign(t, 8, 5, "mixed-two-p", pipelineIndexed, 1, 1, "")
	})
}

// This N=2048 correctness fixture has a seven-step Trace with eight
// complex slots. It is distinct from the frozen full-ring experiment.
func TestMinimalMixedPipelineReceipt(t *testing.T) {
	path := os.Getenv(pipelineSmallMixedReportEnv)
	if path == "" {
		t.Skip("opt-in small seven-step research receipt")
	}
	runMinimalPipelineCampaign(t, 11, 3, "mixed-one-p", pipelineIndexed, 1, 1, filepath.Clean(path))
}
