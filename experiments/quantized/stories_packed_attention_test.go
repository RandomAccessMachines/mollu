package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	attentionLanes      = 8
	attentionFeatures   = 64
	attentionHeadStride = attentionLanes * attentionFeatures
	attentionOutputQ    = oddGapOutputLevel - 1
)

type attentionPair struct {
	Tokens [2]int                                `json:"tokens"`
	U      [oddGapHeads][attentionFeatures]int64 `json:"u"`
	V      [oddGapHeads][attentionFeatures]int64 `json:"v"`
	Target [attentionFeatures]float64            `json:"real_target"`
}

type attentionInputs struct {
	gap        *rlwe.Ciphertext
	difference *rlwe.Ciphertext
	mean       *rlwe.Ciphertext
}

func encryptAttentionInputs(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, encryptor *rlwe.Encryptor,
	gap, delta, mean []float64, tuned rlwe.Scale) attentionInputs {
	t.Helper()
	ready := func(values []float64, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, enc.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	return attentionInputs{
		gap:        ready(gap, oddGapInputLevel, tuned),
		difference: ready(delta, oddGapOutputLevel, rlwe.NewScale(p.Q()[oddGapOutputLevel])),
		mean:       ready(mean, attentionOutputQ, p.DefaultScale()),
	}
}

func evaluatePackedAttention(t *testing.T, eval *polynomial.Evaluator, trace *oddGapTrace,
	vector polynomial.PolynomialVector, scale rlwe.Scale, in attentionInputs) *rlwe.Ciphertext {
	t.Helper()
	gate, err := eval.Evaluate(in.gap, vector, scale)
	checkSignedCKKSError(t, err)
	out, err := trace.MulRelinNew(gate, in.difference)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, trace.Rescale(out, out))
	checkSignedCKKSError(t, trace.Add(out, in.mean, out))
	for width := 1; width < oddGapHeads; width *= 2 {
		rotated, err := trace.RotateNew(out, width*attentionHeadStride)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, trace.Add(out, rotated, out))
	}
	return out
}

type attentionSlotWitness struct {
	Slot    int        `json:"slot"`
	Decoded [2]float64 `json:"decoded"`
	Error   float64    `json:"complex_error"`
}

func checkPackedAttention(t *testing.T, output []complex128, pairs []attentionPair, indices [attentionLanes]int) []attentionSlotWitness {
	t.Helper()
	worst := make([]attentionSlotWitness, attentionLanes)
	for lane := range worst {
		worst[lane].Error = -1
	}
	for i, value := range output {
		if math.IsNaN(real(value)) || math.IsNaN(imag(value)) || math.IsInf(real(value), 0) || math.IsInf(imag(value), 0) {
			t.Fatalf("nonfinite packed attention output at %d", i)
		}
		lane, feature := i%attentionLanes, (i/attentionLanes)%attentionFeatures
		expected := pairs[indices[lane]].Target[feature]
		if e := cmplx.Abs(value - complex(expected, 0)); e > worst[lane].Error {
			worst[lane] = attentionSlotWitness{i, [2]float64{real(value), imag(value)}, e}
		}
	}
	return worst
}

func TestBatch110PackedAttention(t *testing.T) {
	archivePath, lookupPath := os.Getenv("MOLLU_B110_B089"), os.Getenv("MOLLU_B110_B102")
	valuePath, receiptPath := os.Getenv("MOLLU_B110_B109"), os.Getenv("MOLLU_B110_RECEIPT")
	parentPath := os.Getenv("MOLLU_B110_B097")
	if archivePath == "" || lookupPath == "" || valuePath == "" || parentPath == "" || receiptPath == "" {
		t.Skip("requires B089, B097, B102, B109 public inputs and a new receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("requires the frozen process configuration")
	}
	var archive oddGapArchive
	archiveHash := oddGapLoad(t, archivePath, &archive)
	if archive.Schema != "mollu/batch-089/two-token-lut/v1" || archive.Gate != 5e-4 || archive.Selected.Degree != oddGapDegree ||
		archive.Selected.Arm != "per_head_radius" || len(archive.Moduli.Q) != 21 || len(archive.Selected.Coefficients) != oddGapHeads ||
		len(archive.Selected.Radii) != oddGapHeads {
		t.Fatal("incompatible stock CKKS gap archive")
	}
	var parent struct {
		ArchiveSHA string `json:"b089_sha256"`
	}
	parentHash := oddGapLoad(t, parentPath, &parent)
	var lookup struct {
		ParentSHA string       `json:"b097_fixture_sha256"`
		Pairs     []oddGapPair `json:"model_pairs"`
		Probes    []mvbProbe   `json:"probes"`
	}
	lookupHash := oddGapLoad(t, lookupPath, &lookup)
	var value struct {
		Schema   string            `json:"schema"`
		InputSHA string            `json:"b102_sha256"`
		Fraction int               `json:"value_frac"`
		Cases    [][]attentionPair `json:"cases"`
	}
	valueHash := oddGapLoad(t, valuePath, &value)
	if parent.ArchiveSHA != archiveHash || lookup.ParentSHA != parentHash || value.Schema != "mollu/b109/modular-value-fixture/v1" || value.InputSHA != lookupHash ||
		value.Fraction != 13 || len(value.Cases) != 2 || len(value.Cases[0]) != 9 || !slices.Equal(value.Cases[0], value.Cases[1]) || len(lookup.Pairs) != 9 {
		t.Fatal("detached projected unary fixture")
	}
	pairs := value.Cases[0]
	words := make(map[string]int64)
	for _, probe := range lookup.Probes {
		words[probe.Label] = probe.GapWord
	}
	gapByPair := make([][oddGapHeads]float64, len(pairs))
	for i, pair := range lookup.Pairs {
		if pair.Tokens != pairs[i].Tokens {
			t.Fatal("pair order changed")
		}
		for h, label := range pair.Probes {
			word, available := words[label]
			g := math.Ldexp(float64(word), -40) / float64(archive.Selected.Radii[h])
			if !available || !(math.Abs(g) <= 1) {
				t.Fatal("normalized gap outside the frozen domain")
			}
			gapByPair[i][h] = g
		}
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15,
		Q: archive.Moduli.Q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < p.MaxSlots(); i++ {
		h := (i / attentionHeadStride) % oddGapHeads
		vector.Mapping[h] = append(vector.Mapping[h], i)
	}
	shifts := []int{attentionHeadStride, 2 * attentionHeadStride, 4 * attentionHeadStride}
	galEls := p.GaloisElements(shifts)
	tuned := oddGapTunedInput(p.Q())
	encoder := ckks.NewEncoder(p)
	var observations []map[string]any
	for draw := 0; draw < 2; draw++ {
		keygen := rlwe.NewKeyGenerator(p)
		key := keygen.GenSecretKeyNew()
		qRelin, qGal := oddGapInputLevel, attentionOutputQ
		relin := keygen.GenRelinearizationKeyNew(key, rlwe.EvaluationKeyParameters{LevelQ: &qRelin})
		galois := keygen.GenGaloisKeysNew(galEls, key, rlwe.EvaluationKeyParameters{LevelQ: &qGal})
		bank := rlwe.NewMemEvaluationKeySet(relin, galois...)
		hash := sha256.New()
		bytes, err := bank.WriteTo(hash)
		checkSignedCKKSError(t, err)
		if int(bytes) != bank.BinarySize() || relin.LevelQ() != oddGapInputLevel {
			t.Fatal("key serialization or relinearization cap mismatch")
		}
		for _, rotation := range galois {
			if rotation.LevelQ() != attentionOutputQ {
				t.Fatal("rotation key prefix mismatch")
			}
		}
		keyHash := hex.EncodeToString(hash.Sum(nil))
		trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
		eval := polynomial.NewEvaluator(p, trace.Evaluator)
		eval.Evaluator.Evaluator = trace
		encryptor, decryptor := rlwe.NewEncryptor(p, key), rlwe.NewDecryptor(p, key)
		gap, delta, mean := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
		for i := range gap {
			gap[i], delta[i], mean[i] = float64(i%11)/16, 0.125, -0.0625
		}
		warmup := encryptAttentionInputs(t, p, encoder, encryptor, gap, delta, mean, tuned)
		_ = evaluatePackedAttention(t, eval, trace, vector, p.DefaultScale(), warmup)
		for position := 0; position < 2; position++ {
			packet := (draw + position) % 2
			indices := [attentionLanes]int{0, 1, 2, 3, 4, 5, 6, 7}
			if packet > 0 {
				indices = [attentionLanes]int{8, 8, 8, 8, 8, 8, 8, 8}
			}
			for i := range gap {
				lane, f, h := i%attentionLanes, (i/attentionLanes)%attentionFeatures, (i/attentionHeadStride)%oddGapHeads
				j := indices[lane]
				prev, cur := pairs[j].U[h][f], pairs[j].V[h][f]
				gap[i] = gapByPair[j][h]
				delta[i] = math.Ldexp(float64(prev-cur), -value.Fraction)
				mean[i] = math.Ldexp(float64(prev+cur), -value.Fraction-1)
			}
			in := encryptAttentionInputs(t, p, encoder, encryptor, gap, delta, mean, tuned)
			trace.events = nil
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			start := time.Now()
			out := evaluatePackedAttention(t, eval, trace, vector, p.DefaultScale(), in)
			wall, cpuTime := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&after)
			if out.Level() != attentionOutputQ || out.Degree() != 1 || !out.Scale.InDelta(p.DefaultScale(), 100) ||
				!out.IsBatched || !out.IsNTT || out.IsMontgomery || out.LogDimensions != p.LogMaxDimensions() {
				t.Fatalf("invalid packed output at Q%d scale %g", out.Level(), out.Scale.Log2())
			}
			decoded := make([]complex128, p.MaxSlots())
			checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(out), decoded))
			witnesses := checkPackedAttention(t, decoded, pairs, indices)
			peak := 0.0
			for _, item := range witnesses {
				peak = max(peak, item.Error)
			}
			observations = append(observations, map[string]any{
				"draw": draw, "packet": packet, "online_wall_ns": wall, "online_process_cpu_ns": cpuTime,
				"online_allocated_bytes": after.TotalAlloc - before.TotalAlloc, "online_gc_cycles": after.NumGC - before.NumGC,
				"checked_slots": len(decoded), "level": out.Level(), "scale": out.Scale.Log2(), "degree": out.Degree(),
				"per_lane_worst": witnesses, "complex_max_abs_error": peak, "output_gate": peak <= archive.Gate,
				"output_wire_bytes": out.BinarySize(), "key_sha256": keyHash, "serialized_bank_bytes": bytes,
				"operations": trace.events,
			})
			t.Logf("draw %d packet %d Q%d error %.8g CPU %.4f s", draw, packet, out.Level(), peak, float64(cpuTime)/1e9)
		}
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	sourceHash := func(path string) string {
		content, err := os.ReadFile(path)
		checkSignedCKKSError(t, err)
		word := sha256.Sum256(content)
		return hex.EncodeToString(word[:])
	}
	sources := make(map[string]string)
	for _, name := range []string{"go.sum", "stories_packed_attention_test.go", "stories_odd_gap_gate_test.go", "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go"} {
		sources[name] = sourceHash(name)
	}
	file, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	receipt := json.NewEncoder(file)
	receipt.SetIndent("", "  ")
	checkSignedCKKSError(t, receipt.Encode(map[string]any{
		"schema": "mollu/batch-110/packed-attention/v1", "b089_sha256": archiveHash, "b097_sha256": parentHash, "b102_sha256": lookupHash, "b109_sha256": valueHash,
		"binary_sha256": sourceHash(executable), "sources_sha256": sources, "observations": observations,
		"params_q": p.Q(), "params_p": p.P(), "ring_degree": p.N(), "slots": p.MaxSlots(), "rotations": shifts, "galois_elements": galEls,
		"relin_cap": oddGapInputLevel, "rotation_cap": attentionOutputQ, "target_log2_scale": p.LogDefaultScale(),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gogc": os.Getenv("GOGC"),
		"gomemlimit": os.Getenv("GOMEMLIMIT"), "gomaxprocs": runtime.GOMAXPROCS(0),
	}))
	checkSignedCKKSError(t, file.Close())
}
