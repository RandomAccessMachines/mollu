package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const (
	b253Mode     = "classifier-cold-plan"
	b253JointSHA = "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6"
	b253Joint    = "../../benchmarks/batch-046-joint-output-basis.json"
)

var b253Orders = []string{"ABC", "BCA", "CAB", "ACB", "CBA", "BAC", "ABC", "BCA", "CAB", "ACB", "CBA", "BAC"}
var b253Stages = [...]string{"input_parameters", "joint_basis", "layers_transport", "reply_layout", "client_setup", "encode",
	"request_pack", "request_open", "first", "second", "combine", "reply_pack", "reply_open", "release"}

type b253Clock struct {
	start time.Time
	stops [len(b253Stages)]time.Time
	count int
	read  bool
}

func (m *b253Clock) mark(stage string) {
	if m != nil {
		if m.count >= len(m.stops) || b253Stages[m.count] != stage {
			panic("B253 stage out of frozen order: " + stage)
		}
		if m.read {
			m.stops[m.count] = time.Now()
		}
		m.count++
	}
}

// The one-site B251 switch and these plan markers are confined to the
// constructor overlay. Classifier transactions below always run serially.
var b253PublicClock *b253Clock
var b253CachedJoint []byte

func b253PublicStage(stage string) {
	b253PublicClock.mark(stage)
}

func b253ReadJointBasis() ([]byte, error) {
	if b253CachedJoint == nil {
		return os.ReadFile(b253Joint)
	}
	return b253CachedJoint, nil
}

func b253First(t *testing.T, model twoStageModel, profile columnProfile, arm byte, cases []twoStageCase,
	ordinal, inputNumber int, measure bool, seen map[[sha256.Size]byte]bool) map[string]any {
	t.Helper()
	clock := &b253Clock{read: measure}
	var before, after runtime.MemStats
	var cpu int64
	if measure {
		runtime.ReadMemStats(&before)
		cpu = coefficientDigitsProcessNS(t)
		clock.start = time.Now()
	}
	b253PublicClock, b251NarrowReply = clock, arm == 'C'
	w := b242PrepareWorker(t, model, profile)
	b253PublicClock, b251NarrowReply = nil, false
	var c *b242Client
	var skDigest [sha256.Size]byte
	var key *rlwe.SecretKey
	if arm == 'C' {
		p := w.input.base.p
		sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
		key = sk
		c, _ = b251Client(t, w, sk, true)
	} else {
		c, key = w.freshClient()
	}
	clock.mark("client_setup")
	columns := c.plan.encryptCases(t, cases)
	clock.mark("encode")
	request, err := c.request.pack(columns)
	checkSignedCKKSError(t, err)
	clock.mark("request_pack")
	w.mu.Lock()
	opened, err := w.request.open(request)
	checkSignedCKKSError(t, err)
	clock.mark("request_open")
	hidden, err := w.first.compute(opened)
	checkSignedCKKSError(t, err)
	clock.mark("first")
	out, err := w.second.compute(hidden)
	checkSignedCKKSError(t, err)
	clock.mark("second")
	replies := w.reply.pack(t, out)
	clock.mark("combine")
	packet, err := w.reply.packed.pack(replies)
	checkSignedCKKSError(t, err)
	w.mu.Unlock()
	clock.mark("reply_pack")
	reply, err := c.reply.packed.open(packet)
	checkSignedCKKSError(t, err)
	clock.mark("reply_open")
	decoded, _ := c.reply.decode(t, &c.plan, reply)
	released := b239Released(&c.plan, decoded, len(cases))
	clock.mark("release")
	if clock.count != len(clock.stops) {
		t.Fatal("B253 required plan marks missing from adapter overlay")
	}
	if measure {
		cpu = coefficientDigitsProcessNS(t) - cpu
		runtime.ReadMemStats(&after)
	}
	// Out-of-band checks stay below the complete transaction clock boundary.
	score := b236Scores(&c.plan, cases, decoded, c.reply.pair)
	for i, row := range cases {
		for j, expected := range row.Scores {
			if released[i][j] != expected {
				score.Passed = false
			}
		}
	}
	h := c.plan.decodeColumns(t, hidden, b236Queries, c.hiddenLevel, 2, c.hiddenScale)
	he, hiddenOK := b236Hidden(&c.plan, cases, h)
	digest := sha256.New()
	_, err = key.WriteTo(digest)
	checkSignedCKKSError(t, err)
	copy(skDigest[:], digest.Sum(nil))
	distinct := !seen[skDigest]
	seen[skDigest] = true
	p := w.input.base.p
	requestN, replyN := 6946848, 296992
	if arm != 'A' {
		requestN, replyN = 6553632, 256032
	}
	mat := w.digest(t)
	expected := "024305b2197d527acede0f6a22689a0c146e83fe5b8d7c2a2adbd3c68b26eab5"
	if arm != 'A' {
		expected = "6555ac79599f285020f8fc315bc0db1bd3af5884fd9630469e3f8345d7b1ec93"
	}
	shared := c.replyEncoder == c.inputEncoder
	contract := len(request) == requestN && len(packet) == replyN && mat == expected && shared == (arm == 'C')
	result := map[string]any{"client_ordinal": ordinal, "client_key_distinct": distinct,
		"input": fmt.Sprintf("confirmation%d", inputNumber), "query_count": len(cases), "public_plan_digest": mat,
		"profile": profile.name, "q": p.Q(), "p": []uint64{}, "secret": p.Xs(), "error": p.Xe(), "key_bytes": 0,
		"stage_boundaries": clock.count,
		"reply_degree":     w.reply.packed.degree, "reply_level": w.reply.packed.level, "reply_scale": w.second.finalScale.Value.Text('g', -1),
		"request_bytes": len(request), "reply_bytes": len(packet), "request_sha256": fmt.Sprintf("%x", sha256.Sum256(request)),
		"reply_sha256": fmt.Sprintf("%x", sha256.Sum256(packet)), "shared_private_encoder": shared,
		"score_gate": score, "hidden_error": he, "hidden_passed": hiddenOK, "contract_passed": contract,
		"passed": score.Passed && hiddenOK && distinct && contract}
	if measure {
		end := clock.stops[len(clock.stops)-1]
		result["started_wall_ns"], result["ended_wall_ns"] = clock.start.UnixNano(), end.UnixNano()
		result["complete_ns"], result["process_cpu_ns"] = end.Sub(clock.start).Nanoseconds(), cpu
		result["allocation_bytes"], result["gc"] = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
		last := clock.start
		for j, name := range b253Stages {
			result[name+"_ns"] = clock.stops[j].Sub(last).Nanoseconds()
			last = clock.stops[j]
		}
		result["public_setup_ns"] = clock.stops[3].Sub(clock.start).Nanoseconds()
	}
	return result
}

func TestBatch253ColdPlanFirstTransaction(t *testing.T) {
	pilot, mode := os.Getenv("MOLLU_B253_PILOT_RECEIPT"), os.Getenv("MOLLU_PIPELINE_MODE")
	measure := mode == b253Mode
	if !measure && pilot == "" {
		t.Skip("requires a bound classifier cold-plan campaign or an accuracy pilot")
	}
	if (measure && pilot != "") || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" {
		t.Fatal("B253 mode and frozen worker policy are required")
	}
	path, uid, manifest := os.Getenv("MOLLU_PIPELINE_REPORT"), os.Getenv("MOLLU_EXECUTION_UUID"), os.Getenv("MOLLU_EXECUTION_MANIFEST")
	orders := b253Orders
	source, overlaySHA, manifestSHA := "", "", ""
	var started int64
	if measure {
		started = time.Now().UnixNano()
		if path == "" || uid == "" || manifest == "" {
			t.Fatal("B253 requires the coordinated observer launch")
		}
		var launch struct {
			RunUUID        string `json:"run_uuid"`
			SourceRevision string `json:"source_revision"`
			Configuration  struct {
				Mode  string   `json:"mode"`
				Order []string `json:"arm_order"`
				Joint string   `json:"joint_basis_sha256"`
			} `json:"configuration"`
			Prepared struct {
				Overlay struct {
					ReplacementSHA256 string `json:"replacement_sha256"`
				} `json:"b253_overlay"`
			} `json:"prepared"`
		}
		data, err := os.ReadFile(manifest)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.Unmarshal(data, &launch))
		if launch.RunUUID != uid || launch.Configuration.Mode != b253Mode || launch.Configuration.Joint != b253JointSHA ||
			!slices.Equal(launch.Configuration.Order, orders) {
			t.Fatal("B253 execution configuration differs from the frozen contract")
		}
		source, overlaySHA, manifestSHA = launch.SourceRevision, launch.Prepared.Overlay.ReplacementSHA256, fmt.Sprintf("%x", sha256.Sum256(data))
	} else {
		path, orders = pilot, orders[:1]
		source = os.Getenv("MOLLU_B253_SOURCE")
		overlaySHA = complexPanelFileHash(t, os.Getenv("MOLLU_B253_OVERLAY_SOURCE"))
	}
	if len(source) != 40 || len(overlaySHA) != 64 {
		t.Fatal("B253 source and compiled overlay binding required")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	binarySHA := complexPanelFileHash(t, exe)
	model, modelHash := loadTwoStageModel(t)
	_, confirmation, fixtureHash := loadColumnFixture(t, model)
	b253CachedJoint, err = os.ReadFile(b253Joint)
	checkSignedCKKSError(t, err)
	jointSHA := fmt.Sprintf("%x", sha256.Sum256(b253CachedJoint))
	if jointSHA != b253JointSHA {
		t.Fatal("B253 cached BGV basis differs")
	}
	t.Cleanup(func() { b253CachedJoint, b253PublicClock, b251NarrowReply = nil, nil, false })
	profiles := b242Profiles(t)
	blocks, seen := make([]map[string]any, 0, len(orders)), make(map[[sha256.Size]byte]bool)
	ordinal, accepted := 0, true
	for draw, order := range orders {
		arms := make([]map[string]any, 0, len(order))
		for _, a := range []byte(order) {
			profile := profiles[0]
			if a != 'A' {
				profile = profiles[1]
			}
			var samples [2]map[string]any
			for i := range samples {
				samples[i] = b253First(t, model, profile, a, confirmation[i*b236Queries:(i+1)*b236Queries], ordinal, i, measure, seen)
				ordinal++
				accepted = accepted && samples[i]["passed"].(bool)
			}
			arms = append(arms, map[string]any{"arm": string(a), "samples": samples})
		}
		blocks = append(blocks, map[string]any{"draw": draw, "order": order, "arms": arms})
	}
	if fmt.Sprintf("%x", sha256.Sum256(b253CachedJoint)) != jointSHA {
		t.Fatal("B253 shared public checkpoint was mutated")
	}
	numerical := "pass"
	if !accepted {
		numerical = "fail"
	}
	report := map[string]any{"schema": "mollu/batch-253/classifier-cold-plan/v1", "mode": b253Mode, "execution_complete": true,
		"numerical_status": numerical, "accepted": accepted, "timing_class": "accuracy_only", "blocks": blocks,
		"compiled_source_revision": source, "overlay_sha256": overlaySHA, "model_sha256": fmt.Sprintf("%x", modelHash),
		"fixture_sha256": fixtureHash, "joint_basis_sha256": jointSHA, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gomemlimit": os.Getenv("GOMEMLIMIT"), "gogc": os.Getenv("GOGC"), "go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"public_plan_count": ordinal, "client_context_count": ordinal}
	if measure {
		report["timing_class"] = "observer_required"
		report["execution"] = map[string]any{"run_uuid": uid, "expected_manifest_sha256": manifestSHA, "executable_sha256": binarySHA,
			"runner_pid": os.Getpid(), "runner_ppid": os.Getppid(), "started_wall_ns": started, "ended_wall_ns": time.Now().UnixNano()}
	} else {
		report["binary_sha256"] = binarySHA
	}
	coefficientDigitsReceipt(t, path, report)
	if !accepted {
		t.Error("B253 classifier gate failed; raw campaign retained")
	}
}
