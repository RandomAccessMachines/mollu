package refresh

import (
	"math"
	"os"
	"path/filepath"
	"reflect"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
)

func TestEvalModDegree32Export(t *testing.T) {
	path := os.Getenv("MOLLU_EVALMOD_DEGREE_RECEIPT")
	if path == "" {
		t.Skip("set MOLLU_EVALMOD_DEGREE_RECEIPT to a fresh output path")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatalf("refusing to replace %s", path)
	}

	literal := precisionLiteral()
	literal.Mod1Degree = utils.Pointy(32)
	params, err := precisionParameters(literal)
	params = must(t, params, err)
	residual := params.ResidualParameters
	sk := rlwe.NewKeyGenerator(residual).GenSecretKeyNew()
	keys, dense, err := params.GenEvaluationKeys(sk)
	keys = must(t, keys, err)
	eval, err := bootstrapping.NewEvaluator(params, keys)
	eval = must(t, eval, err)
	decryptor := rlwe.NewDecryptor(params.BootstrappingParameters, dense)
	encoder, encryptor := ckks.NewEncoder(residual), rlwe.NewEncryptor(residual, sk)
	logSlots := params.CoeffsToSlotsParameters.LogSlots
	slots := 1 << logSlots
	if eval.Mod1Parameters.Mod1Poly.Degree() != 32 {
		t.Fatal("backend did not realize the requested polynomial degree")
	}

	var stages precisionStages
	var raiseScalar uint64
	var samples []precisionStageMetrics
	for _, name := range []string{"constant", "unit_complex_domain_extreme", "waveform"} {
		clear := make([]complex128, slots)
		for i := range clear {
			switch name {
			case "constant":
				clear[i] = complex(0.25, -0.5)
			case "unit_complex_domain_extreme":
				clear[i] = [4]complex128{1, 1i, -1, -1i}[i%4]
			case "waveform":
				clear[i] = complex(math.Sin(2*math.Pi*float64(i)/float64(slots)+0.3), 0)
				if i == 0 {
					clear[i] = 1
				} else if i == 1 {
					clear[i] = -1
				}
			}
		}
		pt := ckks.NewPlaintext(residual, 0)
		pt.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
		if err := encoder.Encode(clear, pt); err != nil {
			t.Fatal(err)
		}
		input, err := encryptor.EncryptNew(pt)
		input = must(t, input, err)
		sample, observedStages, observedScalar := precisionRunFixture(t, eval, input, clear, decryptor, name, true)
		if stages == nil {
			stages, raiseScalar = observedStages, observedScalar
		} else if !reflect.DeepEqual(stages, observedStages) || raiseScalar != observedScalar {
			t.Fatal("fixtures disagree on degree-32 operator stages")
		}
		samples = append(samples, sample)
		t.Logf("%s: output error %.9g, EvalMod residual %.9g", name, sample.Output, sample.EvalMod)
	}

	source, err := os.ReadFile("evalmod_degree_test.go")
	source = must(t, source, err)
	protocol, err := os.ReadFile(filepath.Join("..", "..", "research", "batches", "024-evalmod-degree.md"))
	protocol = must(t, protocol, err)
	profile := precisionProfile(t, eval, keys, stages, raiseScalar)
	pipelineWriteJSON(t, path, struct {
		Profile      precisionProfileEnvelope `json:"profile"`
		StageReceipt precisionStageReceipt    `json:"stage_receipt"`
		SourceSHA    string                   `json:"source_sha256"`
		ProtocolSHA  string                   `json:"protocol_sha256"`
	}{
		Profile: profile,
		StageReceipt: precisionStageReceipt{
			"mollu-ckks-precision-stages/v1", profile.BodySHA256, runtime.Version(), runtime.GOOS, runtime.GOARCH,
			stages, samples, "sampled stage correspondence without a uniform complex guarantee",
		},
		SourceSHA: precisionHash(source), ProtocolSHA: precisionHash(protocol),
	})
}
