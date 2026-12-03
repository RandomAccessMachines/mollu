//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

type b206Sample struct {
	b203Packet
	Timed       bool   `json:"timed"`
	Wall        int64  `json:"wall_ns"`
	CPU         int64  `json:"cpu_ns"`
	StartWall   int64  `json:"start_wall_ns"`
	EndWall     int64  `json:"end_wall_ns"`
	StartOffset int64  `json:"start_offset_ns"`
	EndOffset   int64  `json:"end_offset_ns"`
	Allocated   uint64 `json:"allocation_bytes"`
	GC          uint32 `json:"gc_cycles"`
}

type b206Arm struct {
	b203Arm
	Samples []b206Sample `json:"samples"`
}

func b206Secret(t *testing.T, full, compact ckks.Parameters, secret *rlwe.SecretKey) *rlwe.SecretKey {
	t.Helper()
	coefficients, _ := phaseSecret(t, full.RingQ().AtLevel(0), secret)
	result := packedRaiseKey(compact, coefficients)
	for i, q := range compact.Q() {
		original := slices.Index(full.Q(), q)
		if original < 0 || !slices.Equal(result.Value.Q.Coeffs[i], secret.Value.Q.Coeffs[original]) {
			t.Fatal("B206 incompatible Q secret limb")
		}
	}
	for i, p := range compact.P() {
		if p != full.P()[i] || !slices.Equal(result.Value.P.Coeffs[i], secret.Value.P.Coeffs[i]) {
			t.Fatal("B206 incompatible P secret limb")
		}
	}
	return result
}

func b206RunArm(t *testing.T, origin time.Time, arm *b206Arm, p ckks.Parameters, sk *rlwe.SecretKey,
	low map[uint64]*rlwe.GaloisKey, fixture b203Fixture, layer pairLayerFixture, rms successorFixture,
	archive oddGapArchive, weights pairLayerWeights, compact bool,
) bool {
	t.Helper()
	runtime.GC()
	enc, encryptor, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	plan := b203Prepare(t, p, enc, rms.Gamma, fixture.Factors, compact)
	mlp := makePairLayerMLP(t, p, weights, layer)
	kg := rlwe.NewKeyGenerator(p)
	caps := maps.Clone(mlp.core.keyLevels)
	base := plan.residualLevel - successorLevel
	for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
		cap, id := successorRotationAt(p, shift, base)
		caps[id] = max(caps[id], cap)
	}
	arm.Q, arm.Caps = p.Q(), caps
	arm.Prepared = plan.preparationBytes + mlp.core.preparedCoeffBytes
	arm.GammaLogScale, arm.GammaBounds = plan.gamma[0].Scale.Log2(), plan.gammaBounds
	relin := kg.GenRelinearizationKeyNew(sk)
	arm.Keys = []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}
	ids := slices.Sorted(maps.Keys(caps))
	keys := make([]*rlwe.GaloisKey, len(ids))
	for j, id := range ids {
		cap := caps[id]
		key := low[id]
		if key == nil || key.LevelQ() != cap {
			key = kg.GenGaloisKeyNew(id, sk, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		}
		if cap <= 6 {
			low[id] = key
		}
		if key.LevelQ() != cap || key.LevelP() != 0 || key.GaloisElement != id {
			t.Fatal("B206 incorrect issued cap")
		}
		keys[j] = key
		arm.Keys = append(arm.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", id), key))
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	arm.Bank = terminalAttentionWireRecord(t, "layer_bank", bank)
	ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	eval := polynomial.NewEvaluator(p, ev.Evaluator)
	eval.Evaluator.Evaluator = ev
	gate := oddGapPolynomial(t, archive, p.MaxSlots())
	gate.Mapping = make(map[int][]int)
	for i := range p.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	inverse := bignum.NewPolynomial(bignum.Chebyshev, rms.Chebyshev, [2]float64{-1, 1})
	gapScale := projectionIngressScale(p.Q()[plan.residualLevel:], rlwe.NewScale(2*p.Q()[plan.residualLevel+1]))
	for j, rows := range [][]b183Row{{fixture.Warmup}, fixture.Packets["holdout_b"], fixture.Packets["fresh"]} {
		sample := b206Sample{b203Packet: b203Packet{Name: []string{"warmup", "holdout_b", "fresh"}[j],
			Failure: "incomplete native packet"}, Timed: j != 0}
		arm.Samples = append(arm.Samples, sample)
		result := &arm.Samples[len(arm.Samples)-1]
		ingress, norm := make([]projectionIngressRow, len(rows)), make([]successorRow, len(rows))
		for k, row := range rows {
			ingress[k], norm[k] = row.Ingress, row.Norm
		}
		in := successorInputsAt(t, p, enc, encryptor, ingress, norm, archive.Selected.Radii, gapScale, false, nil, base)
		for k, ct := range in {
			result.Inputs = append(result.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", k), ct))
		}
		ev.events = nil
		var before, after runtime.MemStats
		var start time.Time
		var cpu int64
		if result.Timed {
			runtime.ReadMemStats(&before)
			cpu = mvbCPU(t)
			start = time.Now()
		}
		state := b203Prefix(t, p, ev, eval, plan, gate, inverse, in)
		out := b203MLP(t, p, ev, mlp, plan.residualLevel, state["normalized"], state["residual"])
		if result.Timed {
			end := time.Now()
			result.CPU = mvbCPU(t) - cpu
			runtime.ReadMemStats(&after)
			result.Wall = end.Sub(start).Nanoseconds()
			result.StartWall, result.EndWall = start.UnixNano(), end.UnixNano()
			result.StartOffset, result.EndOffset = start.Sub(origin).Nanoseconds(), end.Sub(origin).Nanoseconds()
			result.Allocated, result.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
		}
		state["model_norm"], state["affine_gate"], state["ffn"], state["layer"] = state["normalized"], out.affine, out.delta, out.final
		ok := b203Checks(t, p, plan, enc, dec, &result.b203Packet, state, rows, archive.Selected.Radii, gapScale)
		result.Output = terminalAttentionWireRecord(t, "layer", out.final)
		for k, ct := range in {
			if result.Inputs[k] != terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", k), ct) {
				result.Failure = "mutated input"
			}
		}
		if !ok || result.Failure != "" {
			return false
		}
	}
	return true
}

func TestBatch206PairedConsumerRMS(t *testing.T) {
	origin := time.Now()
	path := os.Getenv("MOLLU_B206_RECEIPT")
	if path == "" {
		t.Skip("requires the bound B206 campaign")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B206 receipt must have a fresh path")
	}
	runID, expected := os.Getenv("MOLLU_EXECUTION_UUID"), os.Getenv("MOLLU_EXECUTION_MANIFEST")
	if runID == "" || expected == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B206 execution prerequisites")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	exeHash, expectedHash := complexPanelFileHash(t, exe), complexPanelFileHash(t, expected)
	sources := complexPanelSourceHashes(t)
	var fixture b203Fixture
	var rms successorFixture
	var layer pairLayerFixture
	var archive oddGapArchive
	bindings := map[string]string{
		"fixture":   oddGapLoad(t, os.Getenv("MOLLU_B203_FIXTURE"), &fixture),
		"rms":       oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &rms),
		"layer":     oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &layer),
		"attention": oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
	}
	if bindings["fixture"] != b203FixtureSHA || fixture.Fit != b203FitSHA ||
		bindings["attention"] != complexPanelArchiveSHA || bindings["rms"] != successorSHA ||
		bindings["layer"] != pairLayerFitSHA || fixture.Checkpoint != pairLayerModelSHA ||
		fixture.Weights != layer.Weights {
		t.Fatal("B206 fixture or model lineage")
	}
	seen := make(map[[2]int]bool)
	for j, packet := range [][]b183Row{{fixture.Warmup}, fixture.Packets["holdout_b"], fixture.Packets["fresh"]} {
		if j != 0 && len(packet) != 32 {
			t.Fatal("B206 wrong occupied packet width")
		}
		for i := range packet {
			row := &packet[i]
			tokens := row.Ingress.Tokens
			if seen[tokens] || row.Norm.Tokens != tokens || row.Layer.Tokens != tokens {
				t.Fatal("B206 ambiguous public input")
			}
			seen[tokens] = true
			projectionIngressBind(t, &row.Ingress, row.Terminal, archive.Selected.Radii)
		}
		if j == 0 {
			fixture.Warmup = packet[0]
		}
	}
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), layer.Weights)
	old := archive.Moduli.Q
	q := append([]uint64{old[featurePanelOffset]}, old[6:12]...)
	q = append(q, old[1:6]...)
	q = append(q, successorSquareQ)
	q = append(q, old[featurePanelOffset+1:oddGapInputLevel+2]...)
	if len(q) != 21 || q[11] != 17181442049 {
		t.Fatal("B206 changed ordered basis")
	}
	parameters := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
			LogN: 15, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34,
		})
		checkSignedCKKSError(t, err)
		return p
	}
	profiles := [2]ckks.Parameters{parameters(q), parameters(append(slices.Clone(q[:11]), q[12:]...))}
	var blocks [][]b206Arm
	status := "incomplete"
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		end := time.Now()
		checkSignedCKKSError(t, json.NewEncoder(f).Encode(map[string]any{
			"schema": "mollu/batch-206/paired-consumer-rms/v1", "status": status, "blocks": blocks,
			"bindings": bindings, "sources": sources, "P": profiles[0].P(), "log_n": profiles[0].LogN(),
			"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"execution": map[string]any{"run_uuid": runID, "expected_sha256": expectedHash, "binary_sha256": exeHash,
				"pid": os.Getpid(), "ppid": os.Getppid(), "started_wall_ns": origin.UnixNano(),
				"ended_wall_ns": end.UnixNano(), "runner_monotonic_ns": end.Sub(origin).Nanoseconds()},
		}))
		checkSignedCKKSError(t, f.Close())
	})
	for i := range 4 {
		secret := rlwe.NewKeyGenerator(profiles[0]).GenSecretKeyNew()
		sk := [2]*rlwe.SecretKey{secret, b206Secret(t, profiles[0], profiles[1], secret)}
		low := make(map[uint64]*rlwe.GaloisKey)
		blocks = append(blocks, nil)
		for _, j := range []int{i % 2, (i + 1) % 2} {
			blocks[i] = append(blocks[i], b206Arm{b203Arm: b203Arm{Name: []string{"composed_p15", "compact_p8"}[j]}})
			arm := &blocks[i][len(blocks[i])-1]
			if !b206RunArm(t, origin, arm, profiles[j], sk[j], low, fixture, layer, rms, archive, weights, j == 1) {
				status = "failed_numerical_or_metadata"
				t.Fatalf("B206 failed block %d %s; inspect the archived samples", i+1, arm.Name)
			}
		}
	}
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("B206 executing source changed")
	}
	status = "complete"
}
