package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const featurePanelOffset = attentionOutputQ

type featurePanelPlan struct {
	Name     string `json:"name"`
	LogN     int    `json:"log_n"`
	Kind     string `json:"ring"`
	Lanes    int    `json:"lanes"`
	Features int    `json:"features_per_panel"`
}

var featurePanelPlans = [4]featurePanelPlan{
	{"standard", 15, "standard", 32, 64},
	{"split_queries", 14, "standard", 16, 64},
	{"split_features", 14, "standard", 32, 32},
	{"native_real", 14, "conjugate_invariant", 32, 64},
}

type featurePanelInput struct {
	firstFeature     int
	difference, mean *rlwe.Ciphertext
}

type featureQueryInput struct {
	firstQuery int
	gap        *rlwe.Ciphertext
	panels     []featurePanelInput
}

type featurePanelResult struct {
	FirstQuery   int                   `json:"first_query"`
	FirstFeature int                   `json:"first_feature"`
	Wire         terminalAttentionWire `json:"wire"`
	Level        int                   `json:"level"`
	Degree       int                   `json:"degree"`
	LogScale     float64               `json:"log2_scale"`
	Slots        int                   `json:"slots_checked"`
	MaxError     float64               `json:"max_complex_error"`
	Worst        attentionSlotWitness  `json:"worst_slot"`
}

type featurePacketResult struct {
	Prepared []terminalAttentionWire `json:"request"`
	Outputs  []featurePanelResult    `json:"reply"`
	PrepCPU  int64                   `json:"preparation_process_cpu_ns"`
	PrepWall int64                   `json:"preparation_wall_ns"`
	CPU      int64                   `json:"online_process_cpu_ns"`
	Wall     int64                   `json:"online_wall_ns"`
	Alloc    uint64                  `json:"online_allocated_bytes"`
	GC       uint32                  `json:"online_gc_cycles"`
	Ops      []oddGapEvent           `json:"operations"`
	Pass     bool                    `json:"output_gate"`
	Failure  string                  `json:"failure,omitempty"`
}

type featurePanelArmResult struct {
	Plan    featurePanelPlan      `json:"plan"`
	Galois  []uint64              `json:"galois_elements"`
	Keys    terminalAttentionWire `json:"key_bank"`
	KeyCPU  int64                 `json:"key_generation_process_cpu_ns"`
	KeyWall int64                 `json:"key_generation_wall_ns"`
	Warmup  featurePacketResult   `json:"warmup"`
	Packet  featurePacketResult   `json:"packet"`
}

func featurePanelFold(trace *oddGapTrace, gate *rlwe.Ciphertext, input featurePanelInput, stride int) (*rlwe.Ciphertext, error) {
	out, err := trace.MulRelinNew(gate, input.difference)
	if err != nil {
		return nil, err
	}
	if err := trace.Rescale(out, out); err != nil {
		return nil, err
	}
	if err := trace.Add(out, input.mean, out); err != nil {
		return nil, err
	}
	for shift := 1; shift < oddGapHeads; shift *= 2 {
		event := oddGapStart("rotate", out, nil)
		rotated, err := trace.RotateNew(out, shift*stride)
		if err = trace.end(event, rotated, err); err != nil {
			return nil, err
		}
		if err := trace.Add(out, rotated, out); err != nil {
			return nil, err
		}
	}
	return out, nil
}

func featurePanelPrepare(t *testing.T, plan featurePanelPlan, p ckks.Parameters, encoder *ckks.Encoder,
	encryptor *rlwe.Encryptor, archive oddGapArchive, rows []terminalAttentionPair,
) []featureQueryInput {
	t.Helper()
	level := oddGapOutputLevel - featurePanelOffset
	gateScale := oddGapTunedInput(archive.Moduli.Q)
	differenceScale := rlwe.NewScale(p.Q()[level])
	ready := func(values []float64, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	stride := plan.Lanes * plan.Features
	inputs := make([]featureQueryInput, 0, terminalAttentionLanes/plan.Lanes)
	for q := 0; q < terminalAttentionLanes; q += plan.Lanes {
		input := featureQueryInput{firstQuery: q}
		values := make([]float64, p.MaxSlots())
		for i := range values {
			h := i / stride
			row := rows[(q+i%plan.Lanes)%len(rows)]
			values[i] = math.Ldexp(float64(row.GapWords[h]), -40) / float64(archive.Selected.Radii[h])
		}
		input.gap = ready(values, p.MaxLevel(), gateScale)
		for f := 0; f < attentionFeatures; f += plan.Features {
			difference, mean := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
			for i := range difference {
				h := i / stride
				feature := f + i/plan.Lanes%plan.Features
				row := &rows[(q+i%plan.Lanes)%len(rows)]
				u, v := row.U[h][feature], row.V[h][feature]
				difference[i] = math.Ldexp(float64(u-v), -13)
				mean[i] = math.Ldexp(float64(u+v), -14)
			}
			input.panels = append(input.panels, featurePanelInput{
				f, ready(difference, level, differenceScale), ready(mean, 0, p.DefaultScale()),
			})
		}
		inputs = append(inputs, input)
	}
	return inputs
}

func featurePanelCheck(t *testing.T, plan featurePanelPlan, p ckks.Parameters, encoder *ckks.Encoder,
	decryptor *rlwe.Decryptor, rows []terminalAttentionPair, out *rlwe.Ciphertext, query, feature int, gate float64,
) (featurePanelResult, error) {
	t.Helper()
	r := featurePanelResult{FirstQuery: query, FirstFeature: feature,
		Wire: terminalAttentionWireRecord(t, "panel", out), Level: out.Level(), Degree: out.Degree(), LogScale: out.Scale.Log2()}
	if out.Level() != 0 || out.Degree() != 1 || !out.Scale.InDelta(p.DefaultScale(), 100) ||
		!out.IsNTT || out.IsMontgomery || !out.IsBatched || out.LogDimensions != p.LogMaxDimensions() {
		return r, fmt.Errorf("invalid metadata for panel (%d,%d)", query, feature)
	}
	decoded := make([]complex128, p.MaxSlots())
	if err := encoder.Decode(decryptor.DecryptNew(out), decoded); err != nil {
		return r, err
	}
	for i, value := range decoded {
		want := rows[(query+i%plan.Lanes)%len(rows)].Target[feature+i/plan.Lanes%plan.Features]
		residual := cmplx.Abs(value - complex(want, 0))
		if math.IsNaN(residual) || math.IsInf(residual, 0) {
			return r, fmt.Errorf("nonfinite value in panel (%d,%d), slot %d", query, feature, i)
		}
		if i == 0 || residual > r.MaxError {
			r.MaxError = residual
			r.Worst = attentionSlotWitness{i, [2]float64{real(value), imag(value)}, residual}
		}
		r.Slots++
	}
	if r.MaxError > gate {
		return r, fmt.Errorf("feature gate %.8g > %.8g in panel (%d,%d)", r.MaxError, gate, query, feature)
	}
	return r, nil
}

func featurePanelPacket(t *testing.T, plan featurePanelPlan, p ckks.Parameters, archive oddGapArchive,
	rows []terminalAttentionPair, encoder *ckks.Encoder, encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor,
	trace *oddGapTrace, eval *polynomial.Evaluator, vector polynomial.PolynomialVector,
) featurePacketResult {
	t.Helper()
	r := featurePacketResult{Pass: true}
	prepCPU, prepStart := mvbCPU(t), time.Now()
	inputs := featurePanelPrepare(t, plan, p, encoder, encryptor, archive, rows)
	r.PrepWall, r.PrepCPU = time.Since(prepStart).Nanoseconds(), mvbCPU(t)-prepCPU
	trace.events = nil
	outputs := make([]*rlwe.Ciphertext, 0, terminalAttentionLanes/plan.Lanes*attentionFeatures/plan.Features)
	evaluate := func() error {
		for _, input := range inputs {
			gate, err := eval.Evaluate(input.gap, vector, p.DefaultScale())
			if err != nil {
				return fmt.Errorf("gate for query group %d: %w", input.firstQuery, err)
			}
			if gate.Level() != 1 || gate.Degree() != 1 || !gate.Scale.InDelta(p.DefaultScale(), 100) {
				return fmt.Errorf("invalid evaluated gate metadata")
			}
			for _, panel := range input.panels {
				out, err := featurePanelFold(trace, gate, panel, plan.Lanes*plan.Features)
				if err != nil {
					return fmt.Errorf("value panel %d/%d: %w", input.firstQuery, panel.firstFeature, err)
				}
				outputs = append(outputs, out)
			}
		}
		return nil
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, start := mvbCPU(t), time.Now()
	err := evaluate()
	r.Wall, r.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	r.Alloc, r.GC, r.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
	for _, input := range inputs {
		r.Prepared = append(r.Prepared, terminalAttentionWireRecord(t, "gap", input.gap))
		for _, panel := range input.panels {
			r.Prepared = append(r.Prepared,
				terminalAttentionWireRecord(t, "difference", panel.difference),
				terminalAttentionWireRecord(t, "mean", panel.mean))
		}
	}
	if err != nil {
		r.Pass, r.Failure = false, err.Error()
		return r
	}
	index := 0
	for _, input := range inputs {
		for _, panel := range input.panels {
			result, err := featurePanelCheck(t, plan, p, encoder, decryptor, rows, outputs[index], input.firstQuery, panel.firstFeature, archive.Gate)
			index++
			r.Outputs = append(r.Outputs, result)
			if err != nil && r.Pass {
				r.Pass, r.Failure = false, err.Error()
			}
		}
	}
	return r
}

func featurePanelRunArm(t *testing.T, plan featurePanelPlan, archive oddGapArchive, fixture terminalAttentionFixture) featurePanelArmResult {
	t.Helper()
	kind := ring.Standard
	if plan.Kind == "conjugate_invariant" {
		kind = ring.ConjugateInvariant
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: plan.LogN, RingType: kind, Q: archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1],
		P: []uint64{archive.Moduli.P}, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	stride := plan.Lanes * plan.Features
	if p.MaxSlots() != stride*oddGapHeads || p.MaxLevel() != 7 || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("wrong compact geometry or modulus contract")
	}
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < p.MaxSlots(); i++ {
		h := i / stride
		vector.Mapping[h] = append(vector.Mapping[h], i)
	}
	result := featurePanelArmResult{Plan: plan, Galois: p.GaloisElements([]int{stride, 2 * stride, 4 * stride})}
	keygen := rlwe.NewKeyGenerator(p)
	keyCPU, keyStart := mvbCPU(t), time.Now()
	secret := keygen.GenSecretKeyNew()
	qRelin, qGal := p.MaxLevel(), 0
	relin := keygen.GenRelinearizationKeyNew(secret, rlwe.EvaluationKeyParameters{LevelQ: &qRelin})
	rotations := keygen.GenGaloisKeysNew(result.Galois, secret, rlwe.EvaluationKeyParameters{LevelQ: &qGal})
	result.KeyWall, result.KeyCPU = time.Since(keyStart).Nanoseconds(), mvbCPU(t)-keyCPU
	if relin.LevelQ() != qRelin || relin.LevelP() != 0 || len(rotations) != 3 {
		t.Fatal("wrong key bank dimensions")
	}
	for _, rotation := range rotations {
		if rotation.LevelQ() != qGal || rotation.LevelP() != 0 {
			t.Fatal("wrong rotation key cap")
		}
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, rotations...)
	result.Keys = terminalAttentionWireRecord(t, "relin_and_three_galois", bank)
	trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	eval := polynomial.NewEvaluator(p, trace.Evaluator)
	eval.Evaluator.Evaluator = trace
	encoder := ckks.NewEncoder(p)
	encryptor, decryptor := rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
	result.Warmup = featurePanelPacket(t, plan, p, archive, []terminalAttentionPair{fixture.Warmup}, encoder, encryptor, decryptor, trace, eval, vector)
	result.Packet = featurePanelPacket(t, plan, p, archive, fixture.Population, encoder, encryptor, decryptor, trace, eval, vector)
	return result
}

func TestBatch135FeaturePanels(t *testing.T) {
	archivePath, fixturePath, receiptPath := os.Getenv("MOLLU_B135_B089"), os.Getenv("MOLLU_B135_FIXTURE"), os.Getenv("MOLLU_B135_RECEIPT")
	if archivePath == "" && fixturePath == "" && receiptPath == "" {
		t.Skip("requires B089 archive, B132 fixture and a fresh receipt path")
	}
	if archivePath == "" || fixturePath == "" || receiptPath == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete campaign environment")
	}
	var archive oddGapArchive
	archiveHash := oddGapLoad(t, archivePath, &archive)
	var fixture terminalAttentionFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if archive.Schema != "mollu/batch-089/two-token-lut/v1" || archive.Gate != 1.0/2000 ||
		archive.Selected.Arm != "per_head_radius" || archive.Selected.Degree != oddGapDegree ||
		len(archive.Moduli.Q) != 21 || len(archive.Selected.Coefficients) != oddGapHeads || len(archive.Selected.Radii) != oddGapHeads ||
		fixture.Schema != "mollu/batch-132/terminal-packed-attention-fixture/v1" || fixture.B089SHA != archiveHash ||
		fixture.GapBits != 40 || fixture.ValueBits != 13 || len(fixture.Population) != terminalAttentionLanes || fixture.Warmup.Tokens != terminalAttentionWarmup {
		t.Fatal("changed gate or fixture contract")
	}
	for lane, row := range fixture.Population {
		k := lane - len(terminalAttentionSingles)
		want := [2]int{(17 + 73*k) % 512, (53 + 109*k) % 512}
		if k < 0 {
			want = terminalAttentionSingles[lane]
		}
		if row.Tokens != want {
			t.Fatal("changed frozen query roster")
		}
	}
	orders := [4][4]int{{0, 1, 3, 2}, {1, 2, 0, 3}, {2, 3, 1, 0}, {3, 0, 2, 1}}
	var blocks [4][]featurePanelArmResult
	pass := true
	for draw, order := range orders {
		for _, arm := range order {
			runtime.GC()
			result := featurePanelRunArm(t, featurePanelPlans[arm], archive, fixture)
			pass = pass && result.Warmup.Pass && result.Packet.Pass
			blocks[draw] = append(blocks[draw], result)
			peak := 0.0
			for _, panel := range result.Packet.Outputs {
				peak = max(peak, panel.MaxError)
			}
			t.Logf("draw %d %s CPU %.3f ms, max error %.6g, failed=%q", draw, result.Plan.Name, float64(result.Packet.CPU)/1e6, peak, result.Packet.Failure)
		}
	}
	digest := func(path string) string {
		data, err := os.ReadFile(path)
		checkSignedCKKSError(t, err)
		hash := sha256.Sum256(data)
		return hex.EncodeToString(hash[:])
	}
	sources := make(map[string]string)
	for _, src := range []string{"go.mod", "go.sum", "stories_feature_panels_test.go", "stories_terminal_packed_attention_test.go",
		"stories_packed_attention_test.go", "stories_odd_gap_gate_test.go", "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go"} {
		sources[src] = digest(src)
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	out, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-135/feature-panels/v1", "archive_sha256": archiveHash, "fixture_sha256": fixtureHash,
		"source_sha256": sources, "binary_sha256": digest(exe), "q": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "p": []uint64{archive.Moduli.P},
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
		"gomemlimit": os.Getenv("GOMEMLIMIT"), "order_indices": orders, "draws": blocks, "output_gate": pass,
	}))
	checkSignedCKKSError(t, out.Close())
	if !pass {
		t.Error("an arm failed the frozen warmup or 32-query feature accuracy contract")
	}
}
