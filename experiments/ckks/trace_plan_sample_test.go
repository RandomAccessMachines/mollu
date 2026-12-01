package refresh

import (
	"encoding/json"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type tracePlanSample struct {
	Name        string           `json:"name"`
	Rows        []int            `json:"rows_by_stage"`
	KeyBytes    int64            `json:"active_trace_key_coefficient_bytes"`
	Transforms  int              `json:"modeled_limb_transforms"`
	Isolated    string           `json:"isolated_final_trace_residual"`
	WithRaise   string           `json:"final_trace_residual_against_intended_raise"`
	Application asymmetricSuffix `json:"application"`
}

func TestTracePlanSample(t *testing.T) {
	file := os.Getenv("MOLLU_TRACE_PLAN_REPORT")
	if file == "" {
		t.Skip("set MOLLU_TRACE_PLAN_REPORT to check public stage plans at full size")
	}
	if runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("set GOMAXPROCS=2")
	}
	const logN, logSlots = 15, 7
	literal := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	one := literal.BootstrappingParameters
	grouped := asymmetricParameters(t, logN, logSlots, asymmetricBases[3].p).BootstrappingParameters
	fixture := newAsymmetricFixture(t, literal.ResidualParameters)
	main, dense, sparse := asymmetricExtend(one, fixture.main), asymmetricExtend(grouped, fixture.main), asymmetricExtend(grouped, fixture.sparse)
	x, in := asymmetricInput(t, literal.ResidualParameters, fixture, logSlots)
	shape := projection(len(x), []int{0, len(x) / 2}, one.EncodingPrecision())
	app, err := encodeTransform(one, shape, 3, one.MaxLevelP(), logSlots, rlwe.NewScale(one.Q()[3]))
	app = must(t, app, err)
	keys, _ := asymmetricKeys(literal, main, fixture, app)
	eval, err := bootstrapping.NewEvaluator(literal, keys)
	eval = must(t, eval, err)

	policy := intervalGroups(t, groupEnds(t, grouped.Parameters, "greedy"))
	bank := makeIndexedPrefixBank(t, grouped.Parameters, sparse, dense, policy)
	var returnRows []rlwe.VectorQP
	for _, g := range policy {
		row := bank.rows[g]
		returnRows = append(returnRows, row.row[:])
	}
	pre, intended := tracePre(t, eval, grouped, fixture, sparse, asymmetricAggregate(grouped.RingQP(), returnRows), in)
	q := one.RingQ()
	actual := rlwe.NewDecryptor(one, main).DecryptNew(pre).Value
	q.INTT(actual, actual)
	reference := asymmetricTraceTarget(q, actual, q.N()/(2*len(x)))
	raisedReference := asymmetricTraceTarget(q, intended, q.N()/(2*len(x)))

	layouts := [][]groupedIndices{
		noncontiguous35Groups(),
		{{0, -1}, {1, 3}, {2, 6}, {4, -1}, {5, -1}},
		{{0, -1}, {1, 2}, {3, -1}, {4, -1}, {5, -1}, {6, -1}},
	}
	for i := 1; i < len(layouts); i++ {
		for j := 7; j < grouped.QCount(); j++ {
			layouts[i] = append(layouts[i], groupedIndices{j, -1})
		}
	}
	gals := rlwe.GaloisElementsForTrace(one, logSlots)
	var banks []prefixKeyBank
	for _, g := range gals {
		banks = append(banks, makeIndexedPrefixBank(t, grouped.Parameters, dense, inverseTraceSecret(t, grouped, dense, g), layouts...))
	}
	var paths []*tracePath
	for _, layout := range layouts {
		paths = append(paths, makeTracePath(t, "exact", "planned", grouped, gals, layout, banks, nil))
	}
	inverse := traceScale(q, len(x))
	fingerprint := traceFingerprint(t, pre)
	plans := []tracePlanSample{
		{Name: "best-uniform-14", Rows: []int{14, 14, 14, 14, 14, 14, 14}},
		{Name: "best-uniform-15", Rows: []int{15, 15, 15, 15, 15, 15, 15}},
		{Name: "stage-dependent-same-work-as-uniform-15", Rows: []int{16, 16, 16, 15, 14, 14, 14}},
	}
	for i := range plans {
		sample := &plans[i]
		out := ckks.NewCiphertext(grouped, 1, pre.Level())
		*out.MetaData = *pre.MetaData
		for j := range pre.Value {
			q.MulScalarBigint(pre.Value[j], inverse, out.Value[j])
		}
		for j, rows := range sample.Rows {
			path := paths[rows-14]
			rot := path.applyStep(t, out, j)
			if !rot.MetaData.Equal(pre.MetaData) || rot.Level() != pre.Level() {
				t.Fatal("stage plan changed Trace metadata")
			}
			for k := range out.Value {
				q.Add(out.Value[k], rot.Value[k], out.Value[k])
			}
			sample.Transforms += path.exact.limbNTTs(exactTraceMode)
			sample.KeyBytes += int64(rows * 2 * grouped.N() * (grouped.QCount() + grouped.PCount()) * 8)
		}
		sample.Isolated = asymmetricPhaseError(one, out, main, reference)
		sample.WithRaise = asymmetricPhaseError(one, out, main, raisedReference)
		sample.Application, _ = runAsymmetricSuffix(one, eval, main, out, logSlots, app, x, clearApply(shape, x))
		if sample.Application.Error != "" {
			t.Fatalf("stage plan %s failed execution: %s", sample.Name, sample.Application.Error)
		}
		t.Logf("%s model work %d final coefficient residual %s sampled projection %.6g", sample.Name, sample.Transforms, sample.Isolated, sample.Application.ApplicationError)
	}
	if traceFingerprint(t, pre) != fingerprint {
		t.Fatal("pre-Trace ciphertext changed during evaluation")
	}
	data, err := json.MarshalIndent(map[string]any{
		"n": one.N(), "q": grouped.Q(), "p": grouped.P(), "slots": 1 << logSlots,
		"pre_trace_sha256": fingerprint, "layouts_from_14_rows": layouts,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "plans": plans,
	}, "", "  ")
	data = must(t, data, err)
	if err := os.WriteFile(file, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
