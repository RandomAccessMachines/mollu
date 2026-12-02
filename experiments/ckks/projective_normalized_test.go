package refresh

import (
	"math"
	"os"
	"runtime"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

// The first step has a public input, so use its affine expression.
func (f *rmsFixture) fusedRoot(s *rlwe.Ciphertext, y0 float64, iterations int) *rlwe.Ciphertext {
	slope := -y0 * y0 * y0 / 2
	var term *rlwe.Ciphertext
	if slope == math.Trunc(slope) {
		// Lattigo preserves the scale for an integral scalar.
		term = f.scalar(s, slope)
	} else {
		term = f.scalarRescale(s, slope)
	}
	y1 := f.add(term, 3*y0/2)
	return f.rootSteps(s, y1, iterations-1)
}

// Three reciprocal steps from y0 yield a degree-seven geometric sum in
// z=1-y0*d. The factorization avoids a sequential update for each step.
func (f *rmsFixture) reciprocalFactors(d *rlwe.Ciphertext, y0 float64) *rlwe.Ciphertext {
	z := f.add(f.scalarRescale(d, -y0), 1.0)
	z2 := f.mul(z, z)
	z4 := f.mul(z2, z2)
	first := f.add(f.scalarRescale(d, -y0*y0), 2*y0)
	return f.mul(f.mul(first, f.add(z2, 1.0)), f.add(z4, 1.0))
}

type normalizedRMSCase struct {
	Fixture string              `json:"fixture"`
	N1      []float64           `json:"n1"`
	N2      []float64           `json:"n2"`
	D1      float64             `json:"d1"`
	D2      float64             `json:"d2"`
	Ideal   []string            `json:"ideal"`
	Model   map[string][]string `json:"approximation"`
}

type normalizedRMSOracle struct {
	Hash   string `json:"oracle_sha256"`
	Oracle struct {
		Eps               float64             `json:"eps"`
		Alpha             float64             `json:"alpha"`
		NormalizedInitial float64             `json:"normalized_initial"`
		ExplicitInitial   float64             `json:"explicit_initial"`
		ReciprocalInitial float64             `json:"reciprocal_initial"`
		ProjectiveIters   int                 `json:"projective_iters"`
		ExplicitIters     int                 `json:"explicit_iters"`
		Fixtures          []normalizedRMSCase `json:"fixtures"`
	} `json:"oracle"`
}

type normalizedRMSResult struct {
	Fixture        string  `json:"fixture"`
	Schedule       string  `json:"schedule"`
	Levels         int     `json:"levels_before_matching"`
	CommonLevel    int     `json:"common_output_level"`
	OutputLogScale float64 `json:"output_log2_scale"`
	Work           rmsWork `json:"actual_work"`
	Approximation  float64 `json:"max_plaintext_approximation_error"`
	CKKS           float64 `json:"max_ckks_to_approximation_error"`
	Total          float64 `json:"max_total_complex_error"`
}

func TestNormalizedProjectiveRMSNorm(t *testing.T) {
	var input normalizedRMSOracle
	pipelineReadJSON(t, "../../benchmarks/batch-023-projective-normalized-oracle.json", &input)
	cfg := input.Oracle
	if !pipelineSHA(input.Hash) || cfg.ProjectiveIters != 5 || cfg.ExplicitIters != 5 || len(cfg.Fixtures) != 3 {
		t.Fatal("unexpected frozen normalized RMSNorm fixture")
	}
	f := newRMSFixture(t, 32)
	expand := func(values []string) []complex128 {
		if len(values) != rmsSlots {
			t.Fatal("unexpected plaintext oracle dimension")
		}
		head := make([]float64, rmsSlots)
		for i, s := range values {
			value, err := strconv.ParseFloat(s, 64)
			head[i] = must(t, value, err)
		}
		out := make([]complex128, f.params.MaxSlots())
		for i := range out {
			out[i] = complex(head[i%rmsSlots], 0)
		}
		return out
	}
	var report []normalizedRMSResult
	for _, fixture := range cfg.Fixtures {
		n1, n2 := f.encryptVec(fixture.N1), f.encryptVec(fixture.N2)
		d1, d2 := f.encryptScalar(fixture.D1), f.encryptScalar(fixture.D2)
		start := n1.Level()
		labels := []string{"explicit", "normalized", "folded"}
		outputs := make([]*rlwe.Ciphertext, len(labels))
		work := make([]rmsWork, len(labels))
		common := start
		for i, label := range labels {
			f.work = rmsWork{}
			if label == "explicit" {
				x := f.add(f.mul(n1, f.reciprocalFactors(d1, cfg.ReciprocalInitial)),
					f.mul(n2, f.reciprocalFactors(d2, cfg.ReciprocalInitial)))
				s := f.add(f.meanSquare(x), cfg.Eps)
				outputs[i] = f.mul(x, f.fusedRoot(s, cfg.ExplicitInitial, cfg.ExplicitIters))
			} else {
				n := f.add(f.mul(d2, n1), f.mul(d1, n2))
				d := f.mul(d1, d2)
				y0 := cfg.Alpha * cfg.NormalizedInitial
				if label == "normalized" {
					n, d = f.scalarRescale(n, cfg.Alpha), f.scalarRescale(d, cfg.Alpha)
					y0 = cfg.NormalizedInitial
				}
				s := f.add(f.meanSquare(n), f.scalarRescale(f.mul(d, d), cfg.Eps))
				outputs[i] = f.mul(n, f.fusedRoot(s, y0, cfg.ProjectiveIters))
			}
			work[i] = f.work
			common = min(common, outputs[i].Level())
		}
		if outputs[2].Level() < outputs[1].Level() || work[2].Rescale >= work[1].Rescale {
			t.Fatal("folded control did not preserve the expected normalization cost ordering")
		}
		ideal := expand(fixture.Ideal)
		for i, label := range labels {
			ct := outputs[i]
			depth := start - ct.Level()
			f.eval.DropLevel(ct, ct.Level()-common)
			logScale := math.Log2(ct.Scale.Float64())
			if ct.Degree() != 1 || !ct.IsNTT || !ct.IsBatched || ct.Level() != common ||
				!asymmetricFinite(logScale) || math.Abs(logScale-40) > 0.05 {
				t.Fatal("different output contract")
			}
			model := expand(fixture.Model[label])
			got := f.decodeComplex(ct)
			approx, err := prefixSlotErrors(model, ideal, 2e-5)
			approx = must(t, approx, err)
			ckks, err := prefixSlotErrors(got, model, 1e-4)
			if err != nil {
				t.Fatalf("%s %s encrypted evaluation versus oracle: %v", fixture.Fixture, label, err)
			}
			total, err := prefixSlotErrors(got, ideal, 1e-4)
			total = must(t, total, err)
			report = append(report, normalizedRMSResult{fixture.Fixture, label, depth, common, logScale,
				work[i], approx.Max, ckks.Max, total.Max})
			t.Logf("%s %s depth=%d common=%d error=%g approximation=%g CKKS=%g work=%+v",
				fixture.Fixture, label, depth, common, total.Max, approx.Max, ckks.Max, work[i])
		}
	}
	if path := os.Getenv("MOLLU_NORMALIZED_RMS_REPORT"); path != "" {
		pipelineWriteJSON(t, path, map[string]any{
			"oracle_sha256": input.Hash, "ring_degree": f.params.N(), "slots": f.params.MaxSlots(),
			"q": f.params.Q(), "p": f.params.P(), "secret": f.params.Xs(), "error_sampler": f.params.Xe(),
			"go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
			"scope":   "sampled complex correctness and counted work on a reduced-size CPU context",
			"results": report,
		})
	}
}
