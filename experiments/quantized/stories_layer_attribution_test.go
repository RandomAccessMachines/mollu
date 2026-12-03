//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func storiesPhysicalGate(f *storiesFFNFixture, input []complex128, orbit int) []complex128 {
	result := make([]complex128, len(input))
	width := len(f.W2)
	for start := 0; start < len(input); start += orbit {
		for j := range f.W1 {
			dest := start + j
			for i := range f.W1[j] {
				offset := (i - j) & (width - 1)
				source := (dest + offset) % len(input)
				result[dest] += input[source] * singleQueryColumn(f, j, i, 0, false)
			}
		}
	}
	return result
}

func storiesPhysicalQuotient(f *storiesFFNFixture, input []complex128, orbit int) []float64 {
	partials := make([]float64, len(input))
	width := len(f.W2)
	for feature, row := range f.W2 {
		for source, weight := range row {
			shift := (source - feature) & (width - 1)
			dest := (source - shift) & (orbit - 1)
			for slot := dest; slot < len(input); slot += orbit {
				partials[slot] += weight * imag(input[(slot+shift)%len(input)])
			}
		}
	}
	result := make([]float64, len(input))
	for slot := range result {
		for offset := 0; offset < orbit; offset += width {
			result[slot] += partials[(slot+offset)%len(input)]
		}
		result[slot] /= f.ComplexStep
	}
	return result
}

type storiesAttributionMagnitude struct {
	Name      string  `json:"name"`
	Maximum   float64 `json:"maximum"`
	RMS       float64 `json:"rms"`
	AtMaximum float64 `json:"signed_at_output_maximum"`
}

type storiesAttributionSample struct {
	Draw                    int                           `json:"draw"`
	Token                   int                           `json:"token"`
	InputHash               string                        `json:"input_sha256"`
	Slots                   int                           `json:"physical_slots"`
	WorstSlot               int                           `json:"worst_slot"`
	OracleDelta             float64                       `json:"oracle_delta"`
	TelescopingResidual     float64                       `json:"telescoping_residual"`
	Output                  storiesAttributionMagnitude   `json:"output"`
	WithoutImaginaryHandoff storiesAttributionMagnitude   `json:"without_imaginary_handoff_model"`
	Errors                  []storiesAttributionMagnitude `json:"errors"`
}

func storiesAttributeLayers(t *testing.T, f *storiesLayerFixture, e *storiesFFNEvaluator, program storiesBasisArm,
	in *rlwe.Ciphertext, draw, token int, digest string) storiesAttributionSample {
	t.Helper()
	norm, _ := program.prefix.evaluate(t, e, in, nil)
	decodedNorm := inheritedDecode(t, e, norm, true)
	gate, _ := e.project(t, norm)
	decodedGate := inheritedDecode(t, e, gate, true)
	activated := e.activate(t, gate, nil)
	decodedActivation := inheritedDecode(t, e, activated, true)
	output, _ := e.finish(t, activated, f.FFN.ComplexStep)
	decodedOutput := inheritedDecode(t, e, output, true)
	orbit := program.core.shape.slots
	decode := func(g []complex128) []float64 {
		h := make([]complex128, len(g))
		for i, word := range g {
			h[i] = storiesChebyshev(f.FFN.Antiderivative, word)
		}
		return storiesPhysicalQuotient(&f.FFN, h, orbit)
	}
	exactNorm, realNorm := make([]complex128, len(decodedNorm)), make([]complex128, len(decodedNorm))
	for i, x := range decodedNorm {
		exactNorm[i] = complex(f.FFN.Inputs[token][i%64], 0)
		decodedNorm[i] = x / 64
		realNorm[i] = complex(real(x)/64, 0)
	}
	result := storiesAttributionSample{Draw: draw, Token: token, InputHash: digest, Slots: len(decodedOutput)}
	stages := []struct {
		name  string
		value []float64
	}{
		{"fitted", decode(storiesPhysicalGate(&f.FFN, exactNorm, orbit))},
		{"normalized_real", decode(storiesPhysicalGate(&f.FFN, realNorm, orbit))},
		{"normalized_imaginary", decode(storiesPhysicalGate(&f.FFN, decodedNorm, orbit))},
		{"gate_backend", decode(decodedGate)},
		{"antiderivative_backend", storiesPhysicalQuotient(&f.FFN, decodedActivation, orbit)},
		{"down_backend", make([]float64, len(decodedOutput))},
	}
	for i, word := range decodedOutput {
		if !storiesFinite(real(word)) || !storiesFinite(imag(word)) {
			t.Fatal("nonfinite down output")
		}
		stages[len(stages)-1].value[i] = real(word)
		reference := f.FittedFFN[token][i%64]
		result.OracleDelta = max(result.OracleDelta, math.Abs(stages[0].value[i]-reference))
		if cm := math.Hypot(real(word)-reference, imag(word)); cm > result.Output.Maximum {
			result.Output.Maximum, result.WorstSlot = cm, i
		}
	}
	if result.OracleDelta > 1e-10 {
		t.Fatalf("physical-slot oracle diverges from fitted fixture by %g", result.OracleDelta)
	}
	result.Output.Name = "complex_output_error"
	result.WithoutImaginaryHandoff.Name = "remove_inherited_imaginary_term"
	for _, v := range stages[1:] {
		result.Errors = append(result.Errors, storiesAttributionMagnitude{Name: v.name})
	}
	for i, word := range decodedOutput {
		realDelta := real(word) - f.FittedFFN[token][i%64]
		result.Output.RMS += realDelta*realDelta + imag(word)*imag(word)
		var sum, inheritedImaginary float64
		for j := range result.Errors {
			delta := stages[j+1].value[i] - stages[j].value[i]
			if !storiesFinite(delta) {
				t.Fatalf("nonfinite %s at slot %d", stages[j+1].name, i)
			}
			sum += delta
			term := &result.Errors[j]
			term.Maximum = max(term.Maximum, math.Abs(delta))
			term.RMS += delta * delta
			if i == result.WorstSlot {
				term.AtMaximum = delta
			}
			if term.Name == "normalized_imaginary" {
				inheritedImaginary = delta
			}
		}
		result.TelescopingResidual = max(result.TelescopingResidual, math.Abs(realDelta-sum))
		counterfactual := math.Hypot(realDelta-inheritedImaginary, imag(word))
		result.WithoutImaginaryHandoff.Maximum = max(result.WithoutImaginaryHandoff.Maximum, counterfactual)
		result.WithoutImaginaryHandoff.RMS += counterfactual * counterfactual
		if i == result.WorstSlot {
			result.Output.AtMaximum = realDelta
			result.WithoutImaginaryHandoff.AtMaximum = realDelta - inheritedImaginary
		}
	}
	if result.TelescopingResidual > 1e-10 {
		t.Fatal("physical-slot decomposition does not reconstruct the actual error")
	}
	for _, m := range []*storiesAttributionMagnitude{&result.Output, &result.WithoutImaginaryHandoff} {
		m.RMS = math.Sqrt(m.RMS / float64(result.Slots))
	}
	for i := range result.Errors {
		result.Errors[i].RMS = math.Sqrt(result.Errors[i].RMS / float64(result.Slots))
	}
	return result
}

func TestBatch085LayerAttribution(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 085 receipt path")
	}
	if os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE") != "qualification" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("use the one-worker untimed diagnostic")
	}
	start := time.Now().UTC()
	f := readStoriesBasisFixture(t, fixture)
	path, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(binary)
	file, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	q := slices.Clone(storiesLayerModuli)
	q[19], q[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	var rows []storiesAttributionSample
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-085/layer-attribution/v1", "mode": "qualification", "completed": !t.Failed() && len(rows) == 8,
			"execution_id": os.Getenv("MOLLU_B085_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B085_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B085_SOURCE_SHA256"), "fixture_sha256": storiesLayerFixtureDigest,
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "ring_degree": 32768,
			"q": q, "p": storiesCIP, "default_log_scale": 34, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "samples": rows,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: q, P: storiesCIP, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	program := newStoriesBasisArm(t, params, f, "one_p", nil)
	for draw := 0; draw < 2; draw++ {
		runtime.GC()
		sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
		e, _, _ := storiesBasisEvaluator(t, program.core, sk)
		for _, token := range []int{128, 304, 340, 0} {
			input, size, digest := storiesBasisInput(t, e, f.Raw[token])
			rows = append(rows, storiesAttributeLayers(t, f, e, program, input, draw, token, digest))
			inheritedFFNVerifyInput(t, input, size, digest)
		}
	}
}
