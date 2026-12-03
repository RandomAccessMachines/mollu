package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

var b239Orders = [...]string{"ABC", "BCA", "CAB", "ACB", "CBA", "BAC"}

type b239Arm struct {
	plan           *columnPlan
	request, reply *columnFrame
	combine        func([]*rlwe.Ciphertext) []*rlwe.Ciphertext
	decode         func([]*rlwe.Ciphertext) [][]complex128
	paired         bool
}

func newB239Arm(t *testing.T, m twoStageModel, arm byte) b239Arm {
	t.Helper()
	profile := transportProfile(t, transportProfiles[arm-'A'])
	plan := newColumnPlan(t, m, profile, 12, b236Queries)
	transport := newColumnTransport(t, plan, b236Queries, columnWireTight, m.sourceHash)
	a := b239Arm{plan: plan, request: transport.request, reply: transport.reply}
	switch arm {
	case 'A':
		a.combine = func(columns []*rlwe.Ciphertext) []*rlwe.Ciphertext { return columns }
		a.decode = func(objects []*rlwe.Ciphertext) [][]complex128 {
			return plan.decodeColumns(t, objects, b236Queries, 0, 4, plan.second.finalScale)
		}
	case 'B':
		reply := newB236Reply(t, plan, a.reply, m.sourceHash)
		b236CheckImaginary(t, reply)
		a.reply, a.paired = reply.packed, true
		a.combine = func(columns []*rlwe.Ciphertext) []*rlwe.Ciphertext { return reply.pack(t, columns) }
		a.decode = func(objects []*rlwe.Ciphertext) [][]complex128 {
			values, _ := reply.decode(t, plan, objects)
			return values
		}
	case 'C':
		reply := newB238Reply(t, plan, a.reply, m.sourceHash)
		a.reply = reply.packed
		a.combine = func(columns []*rlwe.Ciphertext) []*rlwe.Ciphertext { return reply.pack(t, columns) }
		a.decode = func(objects []*rlwe.Ciphertext) [][]complex128 {
			// Ordinary release uses only the three packed ciphertexts. The
			// independently checked original columns in B238 are diagnostics.
			decoded := make([][]complex128, b236Classes)
			r := reply.packed.p.RingQ().AtLevel(0)
			for j, packed := range objects {
				phase := plan.decryptor.DecryptNew(packed)
				r.INTT(phase.Value, phase.Value)
				first := j * b238Group
				for lane := range min(b238Group, len(decoded)-first) {
					pt := reply.small.newPlain(0)
					pt.Scale, pt.IsNTT = phase.Scale, false
					copy(pt.Value.Coeffs[0], b238Project(phase.Value.Coeffs[0], lane))
					values := make([]complex128, b236Queries)
					checkSignedCKKSError(t, reply.small.decode(pt, values))
					decoded[first+lane] = values
				}
			}
			return decoded
		}
	}
	return a
}

func b239Released(p *columnPlan, decoded [][]complex128, width int) [][b236Classes]int64 {
	result := make([][b236Classes]int64, width)
	for i := range result {
		var known int64
		for j := range result[i] {
			value := int64(math.Round(real(decoded[j][i]))) + p.centers[j]
			if p.profile.exact && j == b236Classes-1 {
				value -= known
			}
			known += value
			result[i][j] = value
		}
	}
	return result
}

func (a b239Arm) transaction(t *testing.T, input []twoStageCase, label string) map[string]any {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	start := time.Now()
	request := a.plan.encryptCases(t, input)
	encoded := time.Now()
	request, requestBytes, requestSent, requestOpened := a.request.transfer(t, request)
	hidden, err := a.plan.first.compute(request)
	checkSignedCKKSError(t, err)
	first := time.Now()
	output, err := a.plan.second.compute(hidden)
	checkSignedCKKSError(t, err)
	second := time.Now()
	output = a.combine(output)
	combined := time.Now()
	output, replyBytes, replySent, replyOpened := a.reply.transfer(t, output)
	decoded := a.decode(output)
	released := b239Released(a.plan, decoded, len(input))
	end := time.Now()
	cpuElapsed := coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)

	scores := b236Scores(a.plan, input, decoded, a.paired)
	for i, expected := range input {
		for j, value := range expected.Scores {
			if released[i][j] != value {
				scores.Passed = false
			}
		}
	}
	hiddenValues := a.plan.decodeColumns(t, hidden, b236Queries, a.plan.first.ringQ.Level()-a.plan.first.drop,
		2, a.plan.first.finalScale)
	hiddenError, hiddenOK := b236Hidden(a.plan, input, hiddenValues)
	return map[string]any{
		"input": label, "query_count": len(input), "passed": scores.Passed && hiddenOK,
		"score_gate": scores, "hidden_error": hiddenError, "hidden_passed": hiddenOK,
		"request_bytes": requestBytes, "reply_bytes": replyBytes,
		"started_wall_ns": start.UnixNano(), "ended_wall_ns": end.UnixNano(),
		"complete_ns": end.Sub(start).Nanoseconds(), "process_cpu_ns": cpuElapsed,
		"allocation_bytes": after.TotalAlloc - before.TotalAlloc, "gc": after.NumGC - before.NumGC,
		"encode_ns": encoded.Sub(start).Nanoseconds(), "request_pack_ns": requestSent.Sub(encoded).Nanoseconds(),
		"request_open_ns": requestOpened.Sub(requestSent).Nanoseconds(),
		"first_ns":        first.Sub(requestOpened).Nanoseconds(), "second_ns": second.Sub(first).Nanoseconds(),
		"combine_ns": combined.Sub(second).Nanoseconds(), "reply_pack_ns": replySent.Sub(combined).Nanoseconds(),
		"reply_open_ns": replyOpened.Sub(replySent).Nanoseconds(), "release_ns": end.Sub(replyOpened).Nanoseconds(),
	}
}

func runClassifierTransaction(t *testing.T, mode, schema string, newArm func(*testing.T, twoStageModel, byte) b239Arm) {
	t.Helper()
	path := os.Getenv("MOLLU_PIPELINE_REPORT")
	if os.Getenv("MOLLU_PIPELINE_MODE") != mode || path == "" {
		t.Skip("requires a bound classifier campaign")
	}
	start := time.Now().UnixNano()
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
	m, modelHash := loadTwoStageModel(t)
	_, confirmation, fixtureHash := loadColumnFixture(t, m)
	blocks := make([]map[string]any, 0, 12)
	accepted := true
	for block := range 12 {
		order := b239Orders[block%len(b239Orders)]
		warm := make([]twoStageCase, b236Queries)
		for i := range warm {
			warm[i] = m.Fixture.Extrema[(i+block)%len(m.Fixture.Extrema)]
		}
		arms := make([]map[string]any, 0, 3)
		for i := range len(order) {
			arm := order[i]
			setup := time.Now()
			plan := newArm(t, m, arm)
			setupNS := time.Since(setup).Nanoseconds()
			warmup := plan.transaction(t, warm, "extrema")
			first := plan.transaction(t, confirmation[:b236Queries], "confirmation0")
			second := plan.transaction(t, confirmation[b236Queries:], "confirmation1")
			accepted = accepted && warmup["passed"].(bool) && first["passed"].(bool) && second["passed"].(bool)
			arms = append(arms, map[string]any{
				"arm": string(arm), "profile": plan.plan.profile.name, "setup_ns": setupNS,
				"q": plan.plan.codec.p.Q(), "p": plan.plan.codec.p.P(), "key_bytes": 0,
				"secret": plan.plan.codec.p.Xs(), "error": plan.plan.codec.p.Xe(),
				"warmup": warmup, "samples": []map[string]any{first, second},
			})
		}
		blocks = append(blocks, map[string]any{"draw": block, "order": order, "arms": arms})
	}
	numerical := "pass"
	if !accepted {
		numerical = "fail"
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": schema, "mode": mode,
		"compiled_source_revision": launch.SourceRevision, "fixture_sha256": fixtureHash,
		"model_sha256": fmt.Sprintf("%x", modelHash), "go": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"blocks": blocks, "execution_complete": true, "accepted": accepted, "numerical_status": numerical,
		"execution": map[string]any{"run_uuid": uid, "expected_manifest_sha256": expectedHash,
			"executable_sha256": exeHash, "runner_pid": os.Getpid(), "runner_ppid": os.Getppid(),
			"started_wall_ns": start, "ended_wall_ns": time.Now().UnixNano()},
	})
	if !accepted {
		t.Error("classifier accuracy gate failed; raw campaign retained")
	}
}

func TestBatch239ClassifierTransaction(t *testing.T) {
	runClassifierTransaction(t, "classifier-transaction", "mollu/batch-239/classifier-transaction/v1", newB239Arm)
}

func TestBatch241ClassifierTransaction(t *testing.T) {
	runClassifierTransaction(t, "classifier-early-bgv", "mollu/batch-241/classifier-early-bgv/v1", func(t *testing.T, m twoStageModel, arm byte) b239Arm {
		if arm != 'C' {
			return newB239Arm(t, m, arm)
		}
		profile := columnProfile{name: "bgv-100-early-packed", exact: true, sparse: true,
			q: []uint64{1125899906826241, 33538049, 33292289}, hiddenDrop: 1, lastDrop: 1}
		plan := newColumnPlan(t, m, profile, 12, b236Queries)
		transport := newColumnTransport(t, plan, b236Queries, columnWireTight, m.sourceHash)
		reply := newB236Reply(t, plan, transport.reply, m.sourceHash)
		return b239Arm{plan: plan, request: transport.request, reply: reply.packed,
			combine: func(columns []*rlwe.Ciphertext) []*rlwe.Ciphertext { return reply.pack(t, columns) },
			decode: func(objects []*rlwe.Ciphertext) [][]complex128 {
				values, _ := reply.decode(t, plan, objects)
				return values
			},
		}
	})
}
