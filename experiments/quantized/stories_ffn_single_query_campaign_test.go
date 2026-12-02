//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

type singleQuerySample struct {
	Arm string `json:"arm"`
	storiesFFNMeasurement
}

type singleQueryBlock struct {
	Block   int                         `json:"block"`
	Order   []string                    `json:"order"`
	Inputs  []int                       `json:"inputs"`
	Setup   map[string]map[string]int64 `json:"setup"`
	Warmup  []singleQuerySample         `json:"warmup"`
	Samples []singleQuerySample         `json:"samples"`
}

func singleQueryOrder(block int) []int {
	rotation := block / 2
	order := make([]int, len(singleQueryLayouts))
	for i := range order {
		order[i] = (i + rotation) % len(order)
	}
	if block%2 == 1 {
		slices.Reverse(order)
	}
	return order
}

func singleQuerySplit(f *storiesFFNFixture, split string) []int {
	var rows []int
	for i, tag := range f.Splits {
		if tag == split {
			rows = append(rows, i)
		}
	}
	return rows
}

func singleQueryManifest(p *singleQueryPlan) map[string]any {
	// The pinned P has one limb and each RNS digit keeps both key components.
	bytesForLevel := func(level int) int64 {
		return int64(16 * p.shared.params.N() * (level + 1) * (level + 2))
	}
	relinLevel := p.shared.params.MaxLevel() - 1
	modeledKeyBytes := bytesForLevel(relinLevel)
	for _, level := range p.shared.keyLevels {
		modeledKeyBytes += bytesForLevel(level)
	}
	return map[string]any{
		"coefficient_input": p.layout.coefficient, "paired_features": p.layout.compact,
		"logical_gate_slots": p.shared.shape.slots, "projection_weights": len(p.operands),
		"activation_shards": max(len(p.down), 1), "galois_key_levels": p.shared.keyLevels,
		"relinearization_level": relinLevel, "modeled_key_coefficient_bytes": modeledKeyBytes,
		"prepared_coefficient_bytes": p.shared.preparedCoeffBytes, "preparation_ns": p.shared.preparationNS,
	}
}

func singleQueryAggregate(t *testing.T, rows []storiesFFNMeasurement, arm, cohort string) map[string]float64 {
	t.Helper()
	var squared, energy, worst, maxError float64
	for _, row := range rows {
		squared += row.SquaredResidual
		energy += row.ExpectedEnergy
		worst = max(worst, row.WorstRowError)
		maxError = max(maxError, row.MaxBackendError)
	}
	aggregate := math.Sqrt(squared / energy)
	if len(rows) == 0 || !storiesFinite(aggregate) || !storiesFinite(worst) ||
		aggregate > 0.05 || worst > 0.15 || maxError > 5e-4 {
		t.Errorf("%s fails %s original-model gate: aggregate %.9g worst row %.9g", arm, cohort, aggregate, worst)
	}
	return map[string]float64{"aggregate_error": aggregate, "worst_row_error": worst, "max_backend_error": maxError}
}

func singleQueryTimingBlock(t *testing.T, f *storiesFFNFixture, plans []*singleQueryPlan, block *singleQueryBlock, warmup int) {
	t.Helper()
	params := plans[0].shared.params
	sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
	evals := make([]*storiesFFNEvaluator, len(plans))
	order := singleQueryOrder(block.Block)
	for _, i := range order {
		name := plans[i].layout.name
		e := newStoriesFFNEvaluator(t, plans[i].shared, sk)
		evals[i] = e
		block.Order = append(block.Order, name)
		block.Setup[name] = map[string]int64{"keygen_ns": e.keyNS, "key_bytes": e.keyBytes, "context_ns": e.contextNS}
	}
	for _, i := range order {
		m, _ := plans[i].run(t, evals[i], f, warmup, false)
		name := plans[i].layout.name
		block.Warmup = append(block.Warmup, singleQuerySample{name, m})
		if m.WorstRowError > 0.15 {
			t.Errorf("%s failed warmup output gate: %.9g", name, m.WorstRowError)
		}
	}
	for _, row := range block.Inputs {
		for _, i := range order {
			m, _ := plans[i].run(t, evals[i], f, row, false)
			block.Samples = append(block.Samples, singleQuerySample{plans[i].layout.name, m})
		}
	}
}

func TestBatch067StoriesSingleQuery(t *testing.T) {
	fixture, path := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_SINGLE_QUERY_RECEIPT")
	if fixture == "" || path == "" {
		t.Skip("requires the frozen model fixture and fresh receipt path")
	}
	mode := os.Getenv("MOLLU_SINGLE_QUERY_MODE")
	if mode != "qualification" && mode != "timing" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("specify qualification or timing with one worker and GOGC=100")
	}
	foldOrder := os.Getenv("MOLLU_SINGLE_QUERY_FOLD_ORDER")
	if foldOrder == "" {
		foldOrder = "rescale-then-fold"
	}
	if foldOrder != "rescale-then-fold" && foldOrder != "fold-then-rescale" {
		t.Fatal("unsupported fold and rescale order")
	}
	schema := "mollu/batch-067/stories260k-single-query/v1"
	late := foldOrder == "fold-then-rescale"
	if late {
		schema = "mollu/batch-069/stories260k-single-query/v1"
	}
	f, fixtureSHA := storiesReadFixture(t, fixture)
	if fixtureSHA != storiesCIFixture {
		t.Fatal("model or fixture changed")
	}
	executionID, revision, sourceSHA := os.Getenv("MOLLU_B067_EXECUTION_ID"),
		os.Getenv("MOLLU_B067_SOURCE_REVISION"), os.Getenv("MOLLU_B067_SOURCE_SHA256")
	if _, err := hex.DecodeString(sourceSHA); err != nil || len(sourceSHA) != 64 || executionID == "" || revision == "" {
		t.Fatal("supply the executable source digest, execution ID and source base")
	}
	qualSHA := os.Getenv("MOLLU_B067_QUALIFICATION_SHA256")
	if mode == "timing" {
		if _, err := hex.DecodeString(qualSHA); err != nil || len(qualSHA) != 64 {
			t.Fatal("timing requires the prior qualification digest")
		}
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	codeSHA := sha256.Sum256(binary)
	started := time.Now().UTC()
	fout, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	manifests := map[string]any{}
	qualification := map[string]any{}
	var timings []*singleQueryBlock
	p := storiesCIParameters(t, 14, ring.Standard)
	completed := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		receipt := map[string]any{
			"schema": schema, "mode": mode, "fold_schedule": foldOrder,
			"completed": completed && !t.Failed(), "fixture_sha256": fixtureSHA,
			"execution_id": executionID, "source_revision": revision, "source_sha256": sourceSHA,
			"binary_sha256": hex.EncodeToString(codeSHA[:]), "qualification_sha256": qualSHA,
			"started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"platform": runtime.GOOS + "/" + runtime.GOARCH, "go_version": runtime.Version(), "lattigo": "v6.2.0",
			"ring_degree": p.N(), "q": p.Q(), "p": p.P(), "default_log_scale": p.LogDefaultScale(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
			"plans": manifests, "qualification": qualification, "blocks": timings,
			"process_peak_rss_bytes": peak,
		}
		enc := json.NewEncoder(fout)
		enc.SetIndent("", "  ")
		errWrite, errClose := enc.Encode(receipt), fout.Close()
		checkSignedCKKSError(t, errWrite)
		checkSignedCKKSError(t, errClose)
	}()
	plans := make([]*singleQueryPlan, len(singleQueryLayouts))
	for i, layout := range singleQueryLayouts {
		layout.foldBeforeRescale = late && layout.name != "diagonal"
		plan := newSingleQueryPlan(t, &f, p, layout)
		plans[i] = plan
		manifests[layout.name] = singleQueryManifest(plan)
	}
	held := singleQuerySplit(&f, "held_out")
	cal := singleQuerySplit(&f, "calibration")
	if len(cal) < 16 || len(held) < 36 {
		t.Fatal("qualification, timing or warmup identities are unavailable")
	}
	var warmups []int
	for _, row := range f.WarmupIndices {
		if !slices.Contains(cal[:16], row) && !slices.Contains(held[:36], row) {
			warmups = append(warmups, row)
		}
	}
	if len(warmups) < 10 {
		t.Fatal("the ten disjoint warmup inputs are unavailable")
	}
	if mode == "qualification" {
		sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
		for _, plan := range plans {
			name := plan.layout.name
			e := newStoriesFFNEvaluator(t, plan.shared, sk)
			arms := map[string]any{"key_bytes": e.keyBytes}
			qualification[name] = arms
			for index, cohort := range [][]int{cal[:16], held[:16]} {
				tag := []string{"calibration", "held_out"}[index]
				var samples []storiesFFNMeasurement
				var maxProjection float64
				for _, row := range cohort {
					m, projectionError := plan.run(t, e, &f, row, true)
					maxProjection = max(maxProjection, projectionError)
					samples = append(samples, m)
				}
				arms[tag] = map[string]any{"rows": cohort, "max_projection_error": maxProjection,
					"quality": singleQueryAggregate(t, samples, name, tag)}
			}
		}
	} else {
		metrics := make(map[string][]storiesFFNMeasurement)
		for block := 0; block < 10; block++ {
			// Release the prior setup outside the next block's measured request.
			runtime.GC()
			b := &singleQueryBlock{Block: block, Inputs: slices.Clone(held[16+2*block : 18+2*block]),
				Setup: map[string]map[string]int64{}}
			timings = append(timings, b)
			singleQueryTimingBlock(t, &f, plans, b, warmups[block])
			for _, sample := range b.Samples {
				metrics[sample.Arm] = append(metrics[sample.Arm], sample.storiesFFNMeasurement)
			}
		}
		for _, layout := range singleQueryLayouts {
			singleQueryAggregate(t, metrics[layout.name], layout.name, "timed held-out")
		}
	}
	completed = true
}
