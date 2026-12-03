package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"strings"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	complexPanelArchiveSHA = "ee141d28af6e5ed90ccf189c2a3fdeb7988f32cfaa1b3eb0babe30bda4068ece"
	complexPanelFixtureSHA = "6d3cffbfef6cea3190abcba244dcad0209bbedea63f1421478da85e3c3dd2f22"
	complexPanelWidth      = attentionFeatures / 2
)

var complexPanelPlan = featurePanelPlan{"paired_complex", 14, "standard", terminalAttentionLanes, complexPanelWidth}

type complexPanelComponent struct {
	FeatureOffset int     `json:"feature_offset"`
	MaxError      float64 `json:"max_absolute_error"`
	WorstSlot     int     `json:"worst_slot"`
	WorstFeature  int     `json:"worst_feature"`
	Expected      float64 `json:"expected"`
	Decoded       float64 `json:"decoded"`
}

type complexPanelAccuracy struct {
	Real          complexPanelComponent `json:"real"`
	Imaginary     complexPanelComponent `json:"imaginary"`
	Scalars       int                   `json:"checked_scalars"`
	MaxError      float64               `json:"max_component_error"`
	MaxJointError float64               `json:"max_joint_complex_error"`
}

type complexPanelArmResult struct {
	featurePanelArmResult
	WarmupComponents *complexPanelAccuracy `json:"warmup_components,omitempty"`
	PacketComponents *complexPanelAccuracy `json:"packet_components,omitempty"`
}

func complexPanelPrepare(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, encryptor *rlwe.Encryptor,
	archive oddGapArchive, rows []terminalAttentionPair,
) (*rlwe.Ciphertext, featurePanelInput) {
	t.Helper()
	stride := terminalAttentionLanes * complexPanelWidth
	gap := make([]float64, p.MaxSlots())
	for slot := range gap {
		head := slot / stride
		row := &rows[(slot%terminalAttentionLanes)%len(rows)]
		gap[slot] = math.Ldexp(float64(row.GapWords[head]), -40) / float64(archive.Selected.Radii[head])
	}
	ready := func(values any, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	gapCT := ready(gap, p.MaxLevel(), oddGapTunedInput(archive.Moduli.Q))
	difference := make([]complex128, p.MaxSlots())
	mean := make([]complex128, p.MaxSlots())
	for slot := range difference {
		head := slot / stride
		first := slot / terminalAttentionLanes % complexPanelWidth
		second := first + complexPanelWidth
		row := &rows[(slot%terminalAttentionLanes)%len(rows)]
		u, v := &row.U[head], &row.V[head]
		difference[slot] = complex(math.Ldexp(float64(u[first]-v[first]), -13), math.Ldexp(float64(u[second]-v[second]), -13))
		mean[slot] = complex(math.Ldexp(float64(u[first]+v[first]), -14), math.Ldexp(float64(u[second]+v[second]), -14))
	}
	level := oddGapOutputLevel - featurePanelOffset
	return gapCT, featurePanelInput{
		difference: ready(difference, level, rlwe.NewScale(p.Q()[level])),
		mean:       ready(mean, 0, p.DefaultScale()),
	}
}

func complexPanelCheck(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, decryptor *rlwe.Decryptor,
	rows []terminalAttentionPair, out *rlwe.Ciphertext, tolerance float64,
) (featurePanelResult, complexPanelAccuracy, error) {
	t.Helper()
	r := featurePanelResult{Wire: terminalAttentionWireRecord(t, "paired_panel", out), Level: out.Level(), Degree: out.Degree(), LogScale: out.Scale.Log2()}
	a := complexPanelAccuracy{Imaginary: complexPanelComponent{FeatureOffset: complexPanelWidth}}
	if out.Level() != 0 || out.Degree() != 1 || !out.Scale.InDelta(p.DefaultScale(), 100) ||
		!out.IsNTT || out.IsMontgomery || !out.IsBatched || out.LogDimensions != p.LogMaxDimensions() {
		return r, a, fmt.Errorf("invalid paired feature output metadata")
	}
	values := make([]complex128, p.MaxSlots())
	if err := encoder.Decode(decryptor.DecryptNew(out), values); err != nil {
		return r, a, err
	}
	for slot, value := range values {
		feature := slot / terminalAttentionLanes % complexPanelWidth
		row := &rows[(slot%terminalAttentionLanes)%len(rows)]
		expected := complex(row.Target[feature], row.Target[feature+complexPanelWidth])
		joint := cmplx.Abs(value - expected)
		if math.IsNaN(joint) || math.IsInf(joint, 0) {
			return r, a, fmt.Errorf("nonfinite paired feature output at slot %d", slot)
		}
		if slot == 0 || joint > r.MaxError {
			r.MaxError = joint
			r.Worst = attentionSlotWitness{slot, [2]float64{real(value), imag(value)}, joint}
		}
		check := func(component *complexPanelComponent, actual, target float64) {
			residual := math.Abs(actual - target)
			if slot == 0 || residual > component.MaxError {
				component.MaxError = residual
				component.WorstSlot = slot
				component.WorstFeature = feature + component.FeatureOffset
				component.Expected = target
				component.Decoded = actual
			}
		}
		check(&a.Real, real(value), real(expected))
		check(&a.Imaginary, imag(value), imag(expected))
		r.Slots++
		a.Scalars += 2
	}
	a.MaxError = max(a.Real.MaxError, a.Imaginary.MaxError)
	a.MaxJointError = r.MaxError
	if a.MaxError > tolerance {
		return r, a, fmt.Errorf("paired feature component error %.8g > %.8g", a.MaxError, tolerance)
	}
	return r, a, nil
}

func complexPanelEvaluate(eval *polynomial.Evaluator, trace *oddGapTrace, vector polynomial.PolynomialVector,
	scale rlwe.Scale, encryptedGap *rlwe.Ciphertext, input featurePanelInput,
) (*rlwe.Ciphertext, error) {
	gate, err := eval.Evaluate(encryptedGap, vector, scale)
	if err != nil {
		return nil, fmt.Errorf("paired feature gate: %w", err)
	}
	if gate.Level() != 1 || gate.Degree() != 1 || !gate.Scale.InDelta(scale, 100) {
		return nil, fmt.Errorf("invalid paired feature gate metadata")
	}
	return featurePanelFold(trace, gate, input, terminalAttentionLanes*complexPanelWidth)
}

func complexPanelPacket(t *testing.T, p ckks.Parameters, archive oddGapArchive, rows []terminalAttentionPair,
	encoder *ckks.Encoder, encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor,
	trace *oddGapTrace, eval *polynomial.Evaluator, vector polynomial.PolynomialVector,
) (featurePacketResult, *complexPanelAccuracy) {
	t.Helper()
	var r featurePacketResult
	prepCPU, prepStart := mvbCPU(t), time.Now()
	gap, input := complexPanelPrepare(t, p, encoder, encryptor, archive, rows)
	r.PrepWall, r.PrepCPU = time.Since(prepStart).Nanoseconds(), mvbCPU(t)-prepCPU
	trace.events = nil
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, start := mvbCPU(t), time.Now()
	out, err := complexPanelEvaluate(eval, trace, vector, p.DefaultScale(), gap, input)
	r.Wall, r.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	r.Alloc, r.GC, r.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
	r.Prepared = []terminalAttentionWire{
		terminalAttentionWireRecord(t, "gap", gap),
		terminalAttentionWireRecord(t, "difference", input.difference),
		terminalAttentionWireRecord(t, "mean", input.mean),
	}
	if err != nil {
		r.Failure = err.Error()
		return r, nil
	}
	result, accuracy, err := complexPanelCheck(t, p, encoder, decryptor, rows, out, archive.Gate)
	r.Outputs = []featurePanelResult{result}
	if err != nil {
		r.Failure = err.Error()
	} else {
		r.Pass = true
	}
	return r, &accuracy
}

func complexPanelRunArm(t *testing.T, archive oddGapArchive, fixture terminalAttentionFixture) complexPanelArmResult {
	t.Helper()
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: complexPanelPlan.LogN, RingType: ring.Standard, Q: archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1],
		P: []uint64{archive.Moduli.P}, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	stride := terminalAttentionLanes * complexPanelWidth
	if p.MaxSlots() != stride*oddGapHeads || p.MaxLevel() != 7 || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("wrong paired feature geometry or modulus contract")
	}
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for slot := 0; slot < p.MaxSlots(); slot++ {
		head := slot / stride
		vector.Mapping[head] = append(vector.Mapping[head], slot)
	}
	result := complexPanelArmResult{featurePanelArmResult: featurePanelArmResult{
		Plan: complexPanelPlan, Galois: p.GaloisElements([]int{stride, 2 * stride, 4 * stride}),
	}}
	keygen := rlwe.NewKeyGenerator(p)
	keyCPU, keyStart := mvbCPU(t), time.Now()
	secret := keygen.GenSecretKeyNew()
	qRelin, qGal := p.MaxLevel(), 0
	relin := keygen.GenRelinearizationKeyNew(secret, rlwe.EvaluationKeyParameters{LevelQ: &qRelin})
	rotations := keygen.GenGaloisKeysNew(result.Galois, secret, rlwe.EvaluationKeyParameters{LevelQ: &qGal})
	result.KeyWall, result.KeyCPU = time.Since(keyStart).Nanoseconds(), mvbCPU(t)-keyCPU
	if relin.LevelQ() != qRelin || relin.LevelP() != 0 || len(rotations) != 3 {
		t.Fatal("wrong paired feature key bank dimensions")
	}
	for _, rotation := range rotations {
		if rotation.LevelQ() != qGal || rotation.LevelP() != 0 {
			t.Fatal("wrong paired feature rotation key cap")
		}
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, rotations...)
	result.Keys = terminalAttentionWireRecord(t, "relin_and_three_galois", bank)
	trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	eval := polynomial.NewEvaluator(p, trace.Evaluator)
	eval.Evaluator.Evaluator = trace
	encoder := ckks.NewEncoder(p)
	encryptor, decryptor := rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
	result.Warmup, result.WarmupComponents = complexPanelPacket(t, p, archive, []terminalAttentionPair{fixture.Warmup}, encoder, encryptor, decryptor, trace, eval, vector)
	result.Packet, result.PacketComponents = complexPanelPacket(t, p, archive, fixture.Population, encoder, encryptor, decryptor, trace, eval, vector)
	return result
}

func complexPanelFileHash(t *testing.T, path string) string {
	t.Helper()
	file, err := os.Open(path)
	checkSignedCKKSError(t, err)
	hash := sha256.New()
	_, err = io.Copy(hash, file)
	closeErr := file.Close()
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, closeErr)
	return hex.EncodeToString(hash.Sum(nil))
}

func complexPanelSourceHashes(t *testing.T) map[string]string {
	t.Helper()
	files, err := os.ReadDir(".")
	checkSignedCKKSError(t, err)
	hashes := map[string]string{"go.mod": complexPanelFileHash(t, "go.mod"), "go.sum": complexPanelFileHash(t, "go.sum")}
	for _, file := range files {
		if !file.IsDir() && strings.HasSuffix(file.Name(), ".go") {
			hashes[file.Name()] = complexPanelFileHash(t, file.Name())
		}
	}
	return hashes
}

func TestBatch137ComplexPanelControl(t *testing.T) {
	archivePath, fixturePath, receiptPath := os.Getenv("MOLLU_B137_B089"), os.Getenv("MOLLU_B137_FIXTURE"), os.Getenv("MOLLU_B137_RECEIPT")
	if archivePath == "" && fixturePath == "" && receiptPath == "" {
		t.Skip("requires the frozen B089 archive, B132 roster and fresh B137 receipt path")
	}
	if archivePath == "" || fixturePath == "" || receiptPath == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B137 campaign environment")
	}
	var archive oddGapArchive
	archiveHash := oddGapLoad(t, archivePath, &archive)
	var fixture terminalAttentionFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if archiveHash != complexPanelArchiveSHA || fixtureHash != complexPanelFixtureSHA || fixture.B089SHA != archiveHash ||
		archive.Gate != 1.0/2000 || len(fixture.Population) != terminalAttentionLanes || fixture.Warmup.Tokens != terminalAttentionWarmup {
		t.Fatal("B137 requires the original B089 and B132 artifacts")
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	compiledHash := complexPanelFileHash(t, exe)
	orders := [4][2]string{{"native_real", "paired_complex"}, {"paired_complex", "native_real"}, {"native_real", "paired_complex"}, {"paired_complex", "native_real"}}
	var draws [4][]complexPanelArmResult
	pass := true
	for draw, order := range orders {
		for _, arm := range order {
			runtime.GC()
			var result complexPanelArmResult
			if arm == "paired_complex" {
				result = complexPanelRunArm(t, archive, fixture)
			} else {
				result.featurePanelArmResult = featurePanelRunArm(t, featurePanelPlans[3], archive, fixture)
			}
			draws[draw] = append(draws[draw], result)
			pass = pass && result.Warmup.Pass && result.Packet.Pass
			peak := 0.0
			if result.PacketComponents != nil {
				peak = result.PacketComponents.MaxError
			} else if len(result.Packet.Outputs) == 1 {
				peak = result.Packet.Outputs[0].MaxError
			}
			t.Logf("draw %d %s CPU %.3f ms, max feature error %.6g, failed=%q", draw, arm, float64(result.Packet.CPU)/1e6, peak, result.Packet.Failure)
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && compiledHash == complexPanelFileHash(t, exe)
	out, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-137/complex-panel-control/v1", "archive_sha256": archiveHash, "fixture_sha256": fixtureHash,
		"package_source_sha256": sources, "binary_sha256": compiledHash, "unchanged_during_execution": unchanged,
		"q": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "p": []uint64{archive.Moduli.P}, "feature_offsets": [2]int{0, complexPanelWidth},
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "order": orders, "draws": draws, "output_gate": pass,
	}))
	checkSignedCKKSError(t, out.Close())
	if !unchanged {
		t.Error("package sources or binary changed during the B137 campaign")
	}
	if !pass {
		t.Error("an arm failed the frozen warmup or 32-query feature accuracy contract")
	}
}
