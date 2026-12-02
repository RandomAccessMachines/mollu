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

func TestBatch072StoriesOddStride(t *testing.T) {
	path, destination := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_ODD_STRIDE_FFN_RECEIPT")
	if path == "" || destination == "" {
		t.Skip("requires the pinned fixture and a fresh receipt location")
	}
	mode := os.Getenv("MOLLU_ODD_STRIDE_FFN_MODE")
	if mode != "qualification" && mode != "timing" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("specify qualification or timing with one Go worker and GOGC=100")
	}
	f, fixtureSHA := storiesReadFixture(t, path)
	if fixtureSHA != storiesCIFixture {
		t.Fatal("FFN fixture changed")
	}
	identity, revision, sourceSHA := os.Getenv("MOLLU_B072_EXECUTION_ID"),
		os.Getenv("MOLLU_B072_SOURCE_REVISION"), os.Getenv("MOLLU_B072_SOURCE_SHA256")
	qualificationSHA := os.Getenv("MOLLU_B072_QUALIFICATION_SHA256")
	if _, err := hex.DecodeString(sourceSHA); err != nil || len(sourceSHA) != 64 || identity == "" || revision == "" {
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
			"schema": "mollu/batch-072/stories260k-odd-stride/v1", "mode": mode,
			"completed": completed && !t.Failed(), "fixture_sha256": fixtureSHA,
			"execution_id": identity, "source_revision": revision, "source_sha256": sourceSHA,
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
	baseline := newInheritedDiagonal(t, &f, params)
	candidate := newOddStrideFFN(t, &f, baseline)
	if candidate.width != 16 || candidate.anchor != 33 || len(candidate.babies) != 16 || len(candidate.groups) != 8 {
		t.Fatal("odd-stride geometry differs from the frozen public selection")
	}
	manifests[baseline.name] = inheritedFFNPlanManifest(baseline)
	geometry := inheritedFFNPlanManifest(candidate.inheritedFFNPlan)
	geometry["output_stride"], geometry["logical_slots"] = 1, 1<<candidate.release.Cols
	geometry["anchor_stride"], geometry["bs_width"] = candidate.anchor, candidate.width
	geometry["baby_steps"], geometry["folds"] = candidate.babies, candidate.core.collapse
	giants := make([]int, len(candidate.groups))
	for i, g := range candidate.groups {
		giants[i] = g.giant
	}
	geometry["giant_steps"] = giants
	manifests[candidate.name] = geometry
	cal, held := singleQuerySplit(&f, "calibration"), singleQuerySplit(&f, "held_out")
	if len(cal) < 26 || len(held) < 36 {
		t.Fatal("the frozen rows are missing")
	}
	plans := [2]*inheritedFFNPlan{baseline, candidate.inheritedFFNPlan}
	prepare := func(block *inheritedFFNBlock, inspect bool) func(int) []inheritedFFNSample {
		sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
		qp := params.RingQP().AtLevel(1, 0)
		pool := rlwe.NewPool(&qp)
		var e [2]*storiesFFNEvaluator
		for i := range e {
			j := (i + block.Block) % 2
			e[j] = newStoriesFFNEvaluator(t, plans[j].core, sk)
			block.Order = append(block.Order, plans[j].name)
			block.Setup[plans[j].name] = map[string]int64{"keygen_ns": e[j].keyNS, "key_bytes": e[j].keyBytes, "context_ns": e[j].contextNS}
		}
		return func(row int) []inheritedFFNSample {
			in, size, digest := inheritedFFNInput(t, &f, row, e[0])
			var both []inheritedFFNSample
			for i := range e {
				j := (i + block.Block) % 2
				var m inheritedFFNMeasurement
				if j == 0 {
					m = baseline.run(t, e[j], &f, in, row, size, digest, inspect)
				} else {
					m = candidate.run(t, e[j], pool, &f, in, row, size, digest, inspect)
				}
				inheritedFFNVerifyInput(t, in, size, digest)
				both = append(both, inheritedFFNSample{plans[j].name, m})
			}
			return both
		}
	}
	validate := func(samples []inheritedFFNSample, cohort string) {
		metrics := map[string][]storiesFFNMeasurement{}
		for _, s := range samples {
			metrics[s.Arm] = append(metrics[s.Arm], s.storiesFFNMeasurement)
		}
		for _, p := range plans {
			singleQueryAggregate(t, metrics[p.name], p.name, cohort)
		}
	}
	if mode == "qualification" {
		block := &inheritedFFNBlock{Setup: map[string]map[string]int64{}}
		pair := prepare(block, true)
		qualification["key_bytes"] = map[string]int64{baseline.name: block.Setup[baseline.name]["key_bytes"],
			candidate.name: block.Setup[candidate.name]["key_bytes"]}
		for i, rows := range [][]int{cal[:16], held[:16]} {
			cohort := []string{"calibration", "held_out"}[i]
			var observations []inheritedFFNSample
			for _, row := range rows {
				observations = append(observations, pair(row)...)
			}
			qualification[cohort] = observations
			validate(observations, cohort)
		}
	} else {
		var measured []inheritedFFNSample
		for i := 0; i < 10; i++ {
			runtime.GC()
			block := &inheritedFFNBlock{Block: i, Setup: map[string]map[string]int64{}}
			blocks = append(blocks, block)
			pair := prepare(block, false)
			block.Warmup = pair(cal[16+i])
			validate(block.Warmup, "warmup")
			for _, row := range held[16+2*i : 18+2*i] {
				block.Samples = append(block.Samples, pair(row)...)
			}
			measured = append(measured, block.Samples...)
		}
		validate(measured, "timed held out")
	}
	completed = true
}
