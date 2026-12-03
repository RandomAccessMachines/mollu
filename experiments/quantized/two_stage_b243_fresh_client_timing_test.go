package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

type b243ServerResult struct {
	packet                              []byte
	hidden                              []*rlwe.Ciphertext
	opened, first, second, packed, sent time.Time
}

func b243Serve(t *testing.T, worker *b242Worker, request []byte) b243ServerResult {
	t.Helper()
	worker.mu.Lock()
	defer worker.mu.Unlock()
	columns, err := worker.request.open(request)
	checkSignedCKKSError(t, err)
	opened := time.Now()
	hidden, err := worker.first.compute(columns)
	checkSignedCKKSError(t, err)
	first := time.Now()
	reply, err := worker.second.compute(hidden)
	checkSignedCKKSError(t, err)
	second := time.Now()
	reply = worker.reply.pack(t, reply)
	packed := time.Now()
	packet, err := worker.reply.packed.pack(reply)
	checkSignedCKKSError(t, err)
	return b243ServerResult{packet, hidden, opened, first, second, packed, time.Now()}
}

func b243FirstRequest(t *testing.T, worker *b242Worker, inputs []twoStageCase, label string, ordinal int,
	seen map[[sha256.Size]byte]struct{},
) map[string]any {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	start := time.Now()
	client, sk := worker.freshClient()
	issued := time.Now()
	columns := client.plan.encryptCases(t, inputs)
	encoded := time.Now()
	request, err := client.request.pack(columns)
	checkSignedCKKSError(t, err)
	sent := time.Now()
	server := b243Serve(t, worker, request)
	replies, err := client.reply.packed.open(server.packet)
	checkSignedCKKSError(t, err)
	opened := time.Now()
	decoded, _ := client.reply.decode(t, &client.plan, replies)
	released := b239Released(&client.plan, decoded, len(inputs))
	end := time.Now()
	cpuElapsed := coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)

	// Keep the hidden diagnostic and fresh-key identity check on the
	// trusted test side. The application reply is only server.packet.
	scores := b236Scores(&client.plan, inputs, decoded, client.reply.pair)
	for i, point := range inputs {
		for j, value := range point.Scores {
			if released[i][j] != value {
				scores.Passed = false
			}
		}
	}
	hidden := client.plan.decodeColumns(t, server.hidden, b236Queries, client.hiddenLevel, 2, client.hiddenScale)
	hiddenError, hiddenOK := b236Hidden(&client.plan, inputs, hidden)
	hash := sha256.New()
	_, err = sk.WriteTo(hash)
	checkSignedCKKSError(t, err)
	keyID := [sha256.Size]byte(hash.Sum(nil))
	_, duplicate := seen[keyID]
	seen[keyID] = struct{}{}

	return map[string]any{
		"input": label, "query_count": len(inputs), "client_ordinal": ordinal, "client_key_distinct": !duplicate,
		"passed": scores.Passed && hiddenOK && !duplicate, "score_gate": scores, "hidden_error": hiddenError, "hidden_passed": hiddenOK,
		"request_bytes": len(request), "reply_bytes": len(server.packet), "request_sha256": fmt.Sprintf("%x", sha256.Sum256(request)),
		"reply_sha256":    fmt.Sprintf("%x", sha256.Sum256(server.packet)),
		"started_wall_ns": start.UnixNano(), "ended_wall_ns": end.UnixNano(),
		"complete_ns": end.Sub(start).Nanoseconds(), "process_cpu_ns": cpuElapsed,
		"allocation_bytes": after.TotalAlloc - before.TotalAlloc, "gc": after.NumGC - before.NumGC,
		"client_setup_ns": issued.Sub(start).Nanoseconds(), "encode_ns": encoded.Sub(issued).Nanoseconds(),
		"request_pack_ns": sent.Sub(encoded).Nanoseconds(), "request_open_ns": server.opened.Sub(sent).Nanoseconds(),
		"first_ns": server.first.Sub(server.opened).Nanoseconds(), "second_ns": server.second.Sub(server.first).Nanoseconds(),
		"combine_ns": server.packed.Sub(server.second).Nanoseconds(), "reply_pack_ns": server.sent.Sub(server.packed).Nanoseconds(),
		"reply_open_ns": opened.Sub(server.sent).Nanoseconds(), "release_ns": end.Sub(opened).Nanoseconds(),
	}
}

func TestBatch243FreshClientTransaction(t *testing.T) {
	const mode = "classifier-fresh-client"
	path := os.Getenv("MOLLU_PIPELINE_REPORT")
	if os.Getenv("MOLLU_PIPELINE_MODE") != mode || path == "" {
		t.Skip("requires a bound classifier fresh-client campaign")
	}
	started := time.Now().UnixNano()
	expected := os.Getenv("MOLLU_EXECUTION_MANIFEST")
	uid := os.Getenv("MOLLU_EXECUTION_UUID")
	if expected == "" || uid == "" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2200MiB" {
		t.Fatal("classifier manifest and frozen worker environment required")
	}
	var launch struct {
		RunUUID        string `json:"run_uuid"`
		SourceRevision string `json:"source_revision"`
	}
	bindings, err := os.ReadFile(expected)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, json.Unmarshal(bindings, &launch))
	if launch.RunUUID != uid || len(launch.SourceRevision) != 40 {
		t.Fatal("classifier launch identity mismatch")
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	exeHash, expectedHash := complexPanelFileHash(t, executable), complexPanelFileHash(t, expected)
	model, modelHash := loadTwoStageModel(t)
	_, confirmation, fixtureHash := loadColumnFixture(t, model)

	var workers [2]*b242Worker
	var seen [2]map[[sha256.Size]byte]struct{}
	plans := make(map[string]map[string]any, len(workers))
	for j, profile := range b242Profiles(t) {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		prep := time.Now()
		workers[j] = b242PrepareWorker(t, model, profile)
		elapsed := time.Since(prep).Nanoseconds()
		runtime.ReadMemStats(&after)
		plans[string('B'+byte(j))] = map[string]any{"prepare_ns": elapsed, "allocation_bytes": after.TotalAlloc - before.TotalAlloc,
			"material_sha256_before": workers[j].digest(t), "server_workspace_count": 1}
		seen[j] = make(map[[sha256.Size]byte]struct{}, 36)
	}

	blocks := make([]map[string]any, 0, 12)
	ordinal, accepted := 0, true
	for block := range 12 {
		order := [2]string{"BC", "CB"}[block%2]
		warm := make([]twoStageCase, b236Queries)
		for i := range warm {
			warm[i] = model.Fixture.Extrema[(i+block)%len(model.Fixture.Extrema)]
		}
		arms := make([]map[string]any, 0, len(order))
		for i := range len(order) {
			arm := order[i]
			w := workers[arm-'B']
			samples := make([]map[string]any, 3)
			for j, inputs := range [][]twoStageCase{warm, confirmation[:b236Queries], confirmation[b236Queries:]} {
				label := [3]string{"extrema", "confirmation0", "confirmation1"}[j]
				samples[j] = b243FirstRequest(t, w, inputs, label, ordinal, seen[arm-'B'])
				ordinal++
				accepted = accepted && samples[j]["passed"].(bool)
			}
			p := w.input.base.p
			arms = append(arms, map[string]any{"arm": string(arm), "profile": w.profile.name,
				"q": p.Q(), "p": p.P(), "key_bytes": 0, "secret": p.Xs(), "error": p.Xe(),
				"warmup": samples[0], "samples": samples[1:]})
		}
		blocks = append(blocks, map[string]any{"draw": block, "order": order, "arms": arms})
	}
	for j, worker := range workers {
		row := plans[string('B'+byte(j))]
		row["material_sha256_after"] = worker.digest(t)
		accepted = accepted && row["material_sha256_before"] == row["material_sha256_after"]
	}
	numerical := "pass"
	if !accepted {
		numerical = "fail"
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-243/classifier-fresh-client/v1", "mode": mode,
		"compiled_source_revision": launch.SourceRevision, "fixture_sha256": fixtureHash,
		"model_sha256": fmt.Sprintf("%x", modelHash), "go": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"public_plans": plans, "client_context_count": ordinal, "blocks": blocks,
		"execution_complete": true, "accepted": accepted, "numerical_status": numerical,
		"execution": map[string]any{"run_uuid": uid, "expected_manifest_sha256": expectedHash,
			"executable_sha256": exeHash, "runner_pid": os.Getpid(), "runner_ppid": os.Getppid(),
			"started_wall_ns": started, "ended_wall_ns": time.Now().UnixNano()},
	})
	if !accepted {
		t.Error("classifier fresh-client gate failed; raw campaign retained")
	}
}
