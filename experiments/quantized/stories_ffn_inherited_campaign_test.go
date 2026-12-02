//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

type inheritedFFNSample struct {
	Arm string `json:"arm"`
	inheritedFFNMeasurement
}

type inheritedFFNBlock struct {
	Block   int                         `json:"block"`
	Order   []string                    `json:"order"`
	Setup   map[string]map[string]int64 `json:"setup"`
	Warmup  []inheritedFFNSample        `json:"warmup"`
	Samples []inheritedFFNSample        `json:"samples"`
}

func inheritedFFNInput(t *testing.T, f *storiesFFNFixture, row int, evaluator *storiesFFNEvaluator) (*rlwe.Ciphertext, int, string) {
	t.Helper()
	plain := evaluator.input(t, f, []int{row})
	in, err := evaluator.encryptor.EncryptNew(plain)
	checkSignedCKKSError(t, err)
	raw, err := in.MarshalBinary()
	checkSignedCKKSError(t, err)
	hash := sha256.Sum256(raw)
	return in, len(raw), hex.EncodeToString(hash[:])
}

func inheritedFFNVerifyInput(t *testing.T, in *rlwe.Ciphertext, size int, digest string) {
	t.Helper()
	raw, err := in.MarshalBinary()
	checkSignedCKKSError(t, err)
	hash := sha256.Sum256(raw)
	if len(raw) != size || hex.EncodeToString(hash[:]) != digest {
		t.Fatal("an arm mutated the common encrypted input")
	}
}

func inheritedFFNPlanManifest(p *inheritedFFNPlan) map[string]any {
	n, level := p.core.params.N(), p.core.params.MaxLevel()-1
	bytesAt := func(l int) int64 { return int64(16 * n * (l + 1) * (l + 2)) }
	total := bytesAt(level)
	for _, cap := range p.core.keyLevels {
		total += bytesAt(cap)
	}
	return map[string]any{
		"output_stride": p.stride, "logical_slots": p.core.shape.slots,
		"galois_key_levels": p.core.keyLevels, "relinearization_level": level,
		"modeled_key_coefficient_bytes": total, "prepared_coefficient_bytes": p.core.preparedCoeffBytes,
		"preparation_ns": p.core.preparationNS,
	}
}

func inheritedFFNBlockRun(t *testing.T, f *storiesFFNFixture, plans []*inheritedFFNPlan, block *inheritedFFNBlock,
	warmup int, rows []int) {
	t.Helper()
	params := plans[0].core.params
	sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
	e := make([]*storiesFFNEvaluator, len(plans))
	for i := range plans {
		j := (i + block.Block) % 2
		e[j] = newStoriesFFNEvaluator(t, plans[j].core, sk)
		block.Order = append(block.Order, plans[j].name)
		block.Setup[plans[j].name] = map[string]int64{"keygen_ns": e[j].keyNS, "key_bytes": e[j].keyBytes, "context_ns": e[j].contextNS}
	}
	runBoth := func(row int) []inheritedFFNSample {
		in, size, digest := inheritedFFNInput(t, f, row, e[0])
		var samples []inheritedFFNSample
		for i := 0; i < len(plans); i++ {
			j := (i + block.Block) % 2
			m := plans[j].run(t, e[j], f, in, row, size, digest, false)
			if m.WorstRowError > 0.15 {
				t.Errorf("%s row %d fails relative error gate %.8g", plans[j].name, row, m.WorstRowError)
			}
			inheritedFFNVerifyInput(t, in, size, digest)
			samples = append(samples, inheritedFFNSample{plans[j].name, m})
		}
		return samples
	}
	block.Warmup = runBoth(warmup)
	for _, row := range rows {
		block.Samples = append(block.Samples, runBoth(row)...)
	}
}

func TestBatch070StoriesInherited(t *testing.T) {
	path, destination := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_INHERITED_FFN_RECEIPT")
	if path == "" || destination == "" {
		t.Skip("requires a pinned FFN fixture and a fresh receipt location")
	}
	mode := os.Getenv("MOLLU_INHERITED_FFN_MODE")
	if mode != "qualification" && mode != "timing" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("specify qualification or timing with one Go worker and GOGC=100")
	}
	f, fixtureSHA := storiesReadFixture(t, path)
	if fixtureSHA != storiesCIFixture {
		t.Fatal("FFN fixture changed")
	}
	executionID, revision, sourceSHA := os.Getenv("MOLLU_B070_EXECUTION_ID"),
		os.Getenv("MOLLU_B070_SOURCE_REVISION"), os.Getenv("MOLLU_B070_SOURCE_SHA256")
	qualificationSHA := os.Getenv("MOLLU_B070_QUALIFICATION_SHA256")
	if _, err := hex.DecodeString(sourceSHA); err != nil || len(sourceSHA) != 64 || executionID == "" || revision == "" {
		t.Fatal("supply the execution identity and source digest")
	}
	if mode == "timing" {
		if _, err := hex.DecodeString(qualificationSHA); err != nil || len(qualificationSHA) != 64 {
			t.Fatal("timing requires the completed qualification digest")
		}
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	codeSHA := sha256.Sum256(binary)
	started := time.Now().UTC()
	file, err := os.OpenFile(destination, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	manifests := map[string]any{}
	qualification := map[string]any{}
	var blocks []*inheritedFFNBlock
	params := storiesCIParameters(t, 14, ring.Standard)
	completed := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		receipt := map[string]any{
			"schema": "mollu/batch-070/stories260k-inherited/v1", "mode": mode,
			"completed": completed && !t.Failed(), "fixture_sha256": fixtureSHA,
			"execution_id": executionID, "source_revision": revision, "source_sha256": sourceSHA,
			"binary_sha256": hex.EncodeToString(codeSHA[:]), "qualification_sha256": qualificationSHA,
			"started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"platform": runtime.GOOS + "/" + runtime.GOARCH, "go_version": runtime.Version(), "lattigo": "v6.2.0",
			"ring_degree": params.N(), "q": params.Q(), "p": params.P(), "default_log_scale": params.LogDefaultScale(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
			"plans": manifests, "qualification": qualification, "blocks": blocks, "process_peak_rss_bytes": peak,
		}
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		errWrite, errClose := enc.Encode(receipt), file.Close()
		checkSignedCKKSError(t, errWrite)
		checkSignedCKKSError(t, errClose)
	}()
	plans := []*inheritedFFNPlan{newInheritedDiagonal(t, &f, params), newInheritedStriped(t, &f, params)}
	for _, plan := range plans {
		manifests[plan.name] = inheritedFFNPlanManifest(plan)
	}
	cal, held := singleQuerySplit(&f, "calibration"), singleQuerySplit(&f, "held_out")
	if len(cal) < 26 || len(held) < 36 {
		t.Fatal("the frozen row sets are unavailable")
	}
	if mode == "qualification" {
		sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
		e := []*storiesFFNEvaluator{newStoriesFFNEvaluator(t, plans[0].core, sk), newStoriesFFNEvaluator(t, plans[1].core, sk)}
		qualification["key_bytes"] = map[string]int64{plans[0].name: e[0].keyBytes, plans[1].name: e[1].keyBytes}
		for k, rows := range [][]int{cal[:16], held[:16]} {
			cohort := []string{"calibration", "held_out"}[k]
			measurements := map[string][]storiesFFNMeasurement{}
			var observations []inheritedFFNSample
			for _, row := range rows {
				in, size, digest := inheritedFFNInput(t, &f, row, e[0])
				for j, plan := range plans {
					m := plan.run(t, e[j], &f, in, row, size, digest, true)
					inheritedFFNVerifyInput(t, in, size, digest)
					measurements[plan.name] = append(measurements[plan.name], m.storiesFFNMeasurement)
					observations = append(observations, inheritedFFNSample{plan.name, m})
				}
			}
			for _, plan := range plans {
				singleQueryAggregate(t, measurements[plan.name], plan.name, cohort)
			}
			qualification[cohort] = observations
		}
	} else {
		metrics := map[string][]storiesFFNMeasurement{}
		for i := 0; i < 10; i++ {
			runtime.GC()
			block := &inheritedFFNBlock{Block: i, Setup: map[string]map[string]int64{}}
			blocks = append(blocks, block)
			inheritedFFNBlockRun(t, &f, plans, block, cal[16+i], held[16+2*i:18+2*i])
			for _, sample := range block.Samples {
				metrics[sample.Arm] = append(metrics[sample.Arm], sample.storiesFFNMeasurement)
			}
		}
		for _, plan := range plans {
			singleQueryAggregate(t, metrics[plan.name], plan.name, "timed held-out")
		}
	}
	completed = true
}
