package refresh

import (
	"encoding/json"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

type asymmetricReplayCycle struct {
	Cycle            int              `json:"cycle"`
	InputLevel       int              `json:"input_level"`
	InputScale       float64          `json:"input_scale"`
	Native           asymmetricSuffix `json:"native_one56"`
	Hybrid           asymmetricSuffix `json:"p56_p20_grouped_return_one56_generic"`
	HybridTracePhase string           `json:"hybrid_trace_phase_error"`
}

type asymmetricReplayRecord struct {
	N            int                     `json:"ring_degree"`
	Slots        int                     `json:"complex_slots"`
	GroupedP     []uint64                `json:"grouped_return_p"`
	NativeP      []uint64                `json:"one56_p"`
	Cycles       []asymmetricReplayCycle `json:"cycles"`
	TotalElapsed int64                   `json:"total_elapsed_ns"`
	PeakRSS      int64                   `json:"peak_rss_bytes"`
}

func replayAsymmetricRefresh(t *testing.T, logN, logSlots int) asymmetricReplayRecord {
	t.Helper()
	start := time.Now()
	n := 1 << logSlots
	ref := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	target := asymmetricParameters(t, logN, logSlots, asymmetricBases[len(asymmetricBases)-1].p)
	f := newAsymmetricFixture(t, ref.ResidualParameters)
	p, grouped := ref.BootstrappingParameters, target.BootstrappingParameters
	main := asymmetricExtend(p, f.main)
	shape := projection(n, []int{0, n / 2}, p.EncodingPrecision())
	app, err := encodeTransform(p, shape, 3, p.MaxLevelP(), logSlots, rlwe.NewScale(p.Q()[3]))
	app = must(t, app, err)
	keys, _ := asymmetricKeys(ref, main, f, app)
	native, err := bootstrapping.NewEvaluator(ref, keys)
	native = must(t, native, err)
	sparseWide := asymmetricExtend(grouped, f.sparse)
	mainWide := asymmetricExtend(grouped, f.main)
	groups := intervalGroups(t, groupEnds(t, grouped.Parameters, "greedy"))
	bank := makeIndexedPrefixBank(t, grouped.Parameters, sparseWide, mainWide, groups)
	rows := make([]rlwe.VectorQP, len(groups))
	for i, g := range groups {
		row := bank.rows[g]
		rows[i] = row.row[:]
	}
	aggregate := asymmetricAggregate(grouped.RingQP(), rows)
	ks := rlwe.NewEvaluator(grouped, nil)
	scale := native.Mod1Parameters.ScalingFactor().Float64() / native.Mod1Parameters.MessageRatio()
	x, in := asymmetricInput(t, f.residual, f, logSlots)
	control, hybrid := in.CopyNew(), in
	record := asymmetricReplayRecord{N: 1 << logN, Slots: n, GroupedP: grouped.P(), NativeP: p.P()}
	for c := 1; c <= 2; c++ {
		// The application leaves level two at the original scale. Drop the
		// two unused primes to re-enter the level-zero refresh contract.
		control.Resize(1, 0)
		hybrid.Resize(1, 0)
		if !control.Scale.Equal(p.DefaultScale()) || !hybrid.Scale.Equal(p.DefaultScale()) {
			t.Fatal("second-cycle input scale changed")
		}
		cycle := asymmetricReplayCycle{Cycle: c, InputLevel: 0, InputScale: control.Scale.Float64()}
		want := clearApply(shape, x)
		scaled, _, err := native.ScaleDown(control)
		scaled = must(t, scaled, err)
		scaled, err = native.ModUp(scaled)
		scaled = must(t, scaled, err)
		cycle.Native, control = runAsymmetricSuffix(p, native, main, scaled, logSlots, app, x, want)

		low, _, err := native.ScaleDown(hybrid)
		low = must(t, low, err)
		if err = ks.ApplyEvaluationKey(low, f.lowKey, low); err != nil {
			t.Fatal(err)
		}
		lift := liftAsymmetric(grouped, low, sparseWide, scale)
		acc := asymmetricMultiply(grouped, low.MetaData, aggregate, lift.digit)
		ct := asymmetricFinishLift(grouped, ks, acc, lift, true)
		if err = native.Trace(ct, logSlots, ct); err != nil {
			t.Fatal(err)
		}
		cycle.HybridTracePhase = asymmetricPhaseError(p, ct, main,
			asymmetricTraceTarget(p.RingQ(), lift.target, 1<<(logN-logSlots-1)))
		cycle.Hybrid, hybrid = runAsymmetricSuffix(p, native, main, ct, logSlots, app, x, want)
		if !cycle.Native.WithinTolerance || !cycle.Hybrid.WithinTolerance {
			t.Fatalf("cycle %d failed the application tolerance, native=%+v hybrid=%+v", c, cycle.Native, cycle.Hybrid)
		}
		record.Cycles = append(record.Cycles, cycle)
		t.Logf("cycle %d N=%d slots=%d native error %.4g grouped-hybrid error %.4g", c, p.N(), n, cycle.Native.ApplicationError, cycle.Hybrid.ApplicationError)
		x = want
	}
	record.TotalElapsed = time.Since(start).Nanoseconds()
	record.PeakRSS = processPeakRSS(t)
	return record
}

func TestAsymmetricRefreshReplaySmall(t *testing.T) {
	replayAsymmetricRefresh(t, 8, 5)
}

func TestAsymmetricRefreshReplayReference(t *testing.T) {
	path := os.Getenv("MOLLU_ASYMMETRIC_REPLAY_REPORT")
	if path == "" {
		t.Skip("set MOLLU_ASYMMETRIC_REPLAY_REPORT to run the two-cycle reference")
	}
	if runtime.GOMAXPROCS(0) > 2 {
		t.Fatal("run with GOMAXPROCS=2")
	}
	record := replayAsymmetricRefresh(t, 15, 7)
	data, err := json.MarshalIndent(record, "", "  ")
	data = must(t, data, err)
	if err = os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
