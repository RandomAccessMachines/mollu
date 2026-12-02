package refresh

import (
	"io"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

type parityTimingArm struct {
	name       string
	run        func() *rlwe.Ciphertext
	check      func(*rlwe.Ciphertext)
	keyBytes   int
	inputBytes int
}

type parityTimingSample struct {
	Block       int    `json:"block"`
	Pair        int    `json:"pair"`
	Arm         string `json:"arm"`
	NS          int64  `json:"nanoseconds"`
	KeyBytes    int    `json:"key_bytes"`
	InputBytes  int    `json:"input_bytes"`
	OutputBytes int    `json:"output_bytes"`
	OutputLevel int    `json:"output_level"`
	Checked     bool   `json:"checked"`
}

func TestBatch033ParityCPUComparison(t *testing.T) {
	path := os.Getenv("MOLLU_PARITY_CPU_RECEIPT")
	if path == "" {
		t.Skip("set MOLLU_PARITY_CPU_RECEIPT to a fresh output path")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatalf("refusing to replace %s", path)
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("projection comparison requires GOMAXPROCS=1")
	}
	param := projectionCKKSParameters(t)
	var records []parityTimingSample
	var completed bool
	started := time.Now().UTC()
	defer func() {
		pipelineWriteJSON(t, path, map[string]any{
			"protocol": "batch-033", "go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "n": param.N(), "q": param.Q(), "p": param.P(),
			"outputs": projectionCount, "features": projectionWidth, "completed": completed,
			"started_at": started, "finished_at": time.Now().UTC(), "records": records,
		})
	}()
	for block := 0; block < 4; block++ {
		arms := [2]parityTimingArm{prepareCKKSParityTiming(t), prepareBGVParityTiming(t)}
		for _, arm := range arms {
			for warmup := 0; warmup < 2; warmup++ {
				arm.check(arm.run())
			}
		}
		for pair := 0; pair < 8; pair++ {
			first := (pair + pair/2 + block) % 2
			for _, i := range [2]int{first, 1 - first} {
				arm := arms[i]
				begin := time.Now()
				output := arm.run()
				elapsed := time.Since(begin)
				records = append(records, parityTimingSample{
					Block: block, Pair: pair, Arm: arm.name, NS: elapsed.Nanoseconds(),
					KeyBytes: arm.keyBytes, InputBytes: arm.inputBytes, OutputBytes: output.BinarySize(),
					OutputLevel: output.Level(),
				})
				arm.check(output)
				written, err := output.WriteTo(io.Discard)
				if must(t, written, err) != int64(output.BinarySize()) {
					t.Fatal("incorrect projection output wire size")
				}
				records[len(records)-1].Checked = true
			}
		}
	}
	completed = true
	t.Logf("wrote %d checked two-arm measurements", len(records))
}
