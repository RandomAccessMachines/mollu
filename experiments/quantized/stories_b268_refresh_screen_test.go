package quantized

import (
	"encoding/json"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

type b268Polynomials struct {
	NominalDegree int `json:"nominal_degree"`
	Angles        int `json:"double_angles"`
	Inverse       int `json:"inverse_degree"`
}

type b268Geometry struct {
	Name   string  `json:"name"`
	Output int     `json:"retained_q_level"`
	LogF   int     `json:"evalmod_scale_power"`
	CtS    [][]int `json:"cts_factorization"`
	StC    [][]int `json:"stc_factorization"`
	KeepP  bool    `json:"reuse_original_p0_value"`
}

type b268Phase struct {
	Layout      string  `json:"layout"`
	Reference   string  `json:"reference"`
	ActiveSlots int     `json:"ideal_periodic_slots"`
	Words       []int64 `json:"strict_centered_coefficient_words"`
}

type b268Target struct {
	word     int64
	count    int
	periodic int
	index    int
}

type b268Witness struct {
	Index   int     `json:"coefficient"`
	Word    int64   `json:"centered_word"`
	Carry   int     `json:"carry"`
	End     int     `json:"perturbation_sign"`
	Error   float64 `json:"error_before_stc_amplitude"`
	Decoded float64 `json:"error_after_stc_amplitude"`
}

type b268Score struct {
	Layout      string      `json:"layout"`
	Reference   string      `json:"reference"`
	Original    float64     `json:"whole_sampled_center_sum"`
	Full        float64     `json:"whole_sampled_endpoint_sum"`
	Sparse      float64     `json:"ideal_periodic_sampled_endpoint_sum"`
	Radius      float64     `json:"sampled_principal_radius"`
	Worst       b268Witness `json:"peak_sector_witness"`
	Zero        b268Witness `json:"zero_coefficient_sector_witness"`
	ImaginaryDC b268Witness `json:"imaginary_mean_sector_witness"`
}

type b268Screen struct {
	Literal      b268Polynomials `json:"literal"`
	LiteralDepth int             `json:"reserved_evalmod_depth"`
	PolyDepth    int             `json:"actual_polynomial_depth"`
	InverseDepth int             `json:"actual_inverse_depth"`
	QDiff        float64         `json:"qdiff"`
	Sqrt2Pi      float64         `json:"sqrt_2pi"`
	K            float64         `json:"k"`
	Interval     [2]string       `json:"chebyshev_interval"`
	Cos          []string        `json:"cos_exact_dyadic"`
	Inv          []string        `json:"inverse_exact_dyadic"`
	Scores       []b268Score     `json:"screens"`
	Worst        float64         `json:"maximum_full_endpoint_sum"`
	Pass         bool            `json:"passes_finite_sampled_screen"`
}

func b268Suffix(t *testing.T, q0, q1, p0 uint64) []uint64 {
	t.Helper()
	q := []uint64{q0, q1}
	gen := ring.NewNTTFriendlyPrimesGenerator(40, 32768)
	for len(q) != 8 {
		x, err := gen.NextAlternatingPrime()
		checkSignedCKKSError(t, err)
		if x != p0 && !slices.Contains(q, x) {
			q = append(q, x)
		}
	}
	return q
}

func b268Encode(t *testing.T, p ckks.Parameters, energy [2][]float64) []b268Phase {
	t.Helper()
	codec, rq := ckks.NewEncoder(p), p.RingQ().AtLevel(0)
	q := p.Q()[0]
	scale := p.NewScale(1 << 51)
	scale = scale.Mul(scale).Div(p.NewScale(p.Q()[1])).Mul(p.NewScale(7))
	var phases []b268Phase
	for _, layout := range []string{"shards", "duet"} {
		period := 32
		if layout == "duet" {
			period = 16
		}
		for j, name := range []string{"prepared", "model"} {
			values := make([]complex128, p.MaxSlots())
			for i := range values {
				query := i % period
				values[i] = complex(energy[j][query], 0)
				if period == 16 {
					values[i] += complex(0, energy[j][query+16])
				}
			}
			pt := ckks.NewPlaintext(p, 0)
			pt.Scale = scale
			checkSignedCKKSError(t, codec.Encode(values, pt))
			if !pt.IsNTT || pt.IsMontgomery || pt.Level() != 0 {
				t.Fatal("B268 unexpected public encoder representation")
			}
			coeff := rq.NewPoly()
			rq.INTT(pt.Value, coeff)
			words := make([]int64, p.N())
			for i, w := range coeff.Coeffs[0] {
				w = 2 * w % q
				words[i] = int64(w)
				if w > q/2 {
					words[i] -= int64(q)
				}
			}
			phases = append(phases, b268Phase{layout, name, period, words})
		}
	}
	return phases
}

func b268Targets(phase b268Phase) (retained []*b268Target) {
	positions := make(map[int64]*b268Target)
	stride := len(phase.Words) / (2 * phase.ActiveSlots)
	for i, word := range phase.Words {
		v := positions[word]
		if v == nil {
			v = &b268Target{word: word, index: i}
			retained = append(retained, v)
			positions[word] = v
		}
		v.count++
		if i%stride == 0 {
			v.periodic++
		}
	}
	return
}

func b268Local(t *testing.T, q uint64, m mod1.Parameters, cos, inv []float64, word int64, index int,
	perturbance, amplitude float64) (center float64, witness b268Witness) {
	t.Helper()
	x := float64(word) / float64(q)
	witness = b268Witness{Index: index, Word: word}
	for carry := -17; carry <= 17; carry++ {
		for d := -1; d <= 1; d++ {
			phase := x + float64(d)*perturbance
			y := rmsRefreshPolyValue(float64(carry)+phase, m, cos, inv)
			e := math.Abs(y - m.QDiff*phase)
			if math.IsNaN(e) || math.IsInf(e, 0) {
				t.Fatal("nonfinite stock polynomial approximation")
			}
			if d == 0 {
				center = max(center, e)
			}
			if e > witness.Error {
				witness.Carry, witness.End, witness.Error, witness.Decoded = carry, d, e, e*amplitude
			}
		}
	}
	return
}

func b268PolyScreen(t *testing.T, p ckks.Parameters, literal b268Polynomials, phases []b268Phase, targets [][]*b268Target,
	perturbance, amplitude float64) b268Screen {
	t.Helper()
	lit := mod1.ParametersLiteral{LogScale: 44, Mod1Type: mod1.CosDiscrete, LogMessageRatio: 3, K: 18,
		Mod1Degree: literal.NominalDegree, DoubleAngle: literal.Angles, Mod1InvDegree: literal.Inverse}
	m, err := mod1.NewParametersFromLiteral(p, lit)
	checkSignedCKKSError(t, err)
	if m.DoubleAngle != literal.Angles || m.MessageRatio() != 8 || m.K != 18 || m.Mod1Poly.Basis != bignum.Chebyshev {
		t.Fatal("B268 backend polynomial changed its actual basis and policy")
	}
	cos, exactCos := rmsRefreshCoefficients(m.Mod1Poly)
	inv, exactInv, invDepth := []float64{0, 1}, []string{"0", "1"}, 0
	if m.Mod1InvPoly != nil {
		inv, exactInv = rmsRefreshCoefficients(*m.Mod1InvPoly)
		invDepth = m.Mod1InvPoly.Depth()
	}
	intervalA, _ := m.Mod1Poly.A.Rat(nil)
	intervalB, _ := m.Mod1Poly.B.Rat(nil)
	out := b268Screen{Literal: literal, LiteralDepth: lit.Depth(), PolyDepth: m.Mod1Poly.Depth(), InverseDepth: invDepth,
		QDiff: m.QDiff, Sqrt2Pi: m.Sqrt2Pi, K: m.K, Interval: [2]string{intervalA.RatString(), intervalB.RatString()},
		Cos: exactCos, Inv: exactInv}
	q := p.Q()[0]
	for j, phase := range phases {
		row := b268Score{Layout: phase.Layout, Reference: phase.Reference}
		for _, x := range targets[j] {
			center, local := b268Local(t, q, m, cos, inv, x.word, x.index, perturbance, amplitude)
			row.Original += float64(x.count) * center * amplitude
			row.Full += float64(x.count) * local.Decoded
			row.Sparse += float64(x.periodic) * local.Decoded
			row.Radius = max(row.Radius, math.Abs(float64(x.word)/float64(q))+perturbance)
			if local.Error > row.Worst.Error {
				row.Worst = local
			}
			if x.word == 0 {
				row.Zero = local
			}
		}
		dc := len(phase.Words) / 2
		_, row.ImaginaryDC = b268Local(t, q, m, cos, inv, phase.Words[dc], dc, perturbance, amplitude)
		out.Scores = append(out.Scores, row)
		out.Worst = max(out.Worst, row.Full)
	}
	out.Pass = out.Worst <= b247Gate
	return out
}

func b268DFTCounts(d dft.MatrixLiteral, logN int) (counts []int) {
	factors := d.Depth(false)
	var merge []int
	for rest := d.LogSlots; len(merge) < factors; {
		parts := factors - len(merge)
		k := (rest + parts - 1) / parts
		merge = append(merge, k)
		rest -= k
	}
	if d.Type == dft.HomomorphicDecode {
		slices.Reverse(merge)
	}
	level, slots := d.LogSlots, 1<<d.LogSlots
	for i, k := range merge {
		period, values := slots, map[int]bool{0: true}
		if i == 0 && d.Type == dft.HomomorphicDecode && d.LogSlots < logN-1 && d.Format == dft.RepackImagAsReal {
			period, values[slots] = 2*slots, true
		}
		for range k {
			shift := 1 << (d.LogSlots - level)
			if d.Type == dft.HomomorphicEncode {
				shift = 1 << (level - 1)
			}
			next := make(map[int]bool)
			for key := range values {
				next[key], next[(key+shift)&(period-1)], next[(key-shift)&(period-1)] = true, true, true
			}
			values, level = next, level-1
		}
		counts = append(counts, len(values))
	}
	return
}

func b268Price(shape b268Geometry, poly b268Polynomials, suffix []uint64, p0 uint64) map[string]any {
	row := map[string]any{"geometry": shape, "polynomial": poly, "admissible_constructor": false}
	res, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: suffix[:shape.Output+1], P: []uint64{p0}, LogDefaultScale: 40})
	if err != nil {
		row["error"] = err.Error()
		return row
	}
	logP := 30
	if shape.KeepP {
		logP = 53
	}
	config, err := bootstrapping.NewParametersFromLiteral(res, bootstrapping.ParametersLiteral{
		LogN: utils.Pointy(14), LogSlots: utils.Pointy(12), LogP: []int{logP}, Xs: res.Xs(), Xe: res.Xe(),
		CoeffsToSlotsFactorizationDepthAndLogScales: shape.CtS, SlotsToCoeffsFactorizationDepthAndLogScales: shape.StC,
		EvalModLogScale: utils.Pointy(shape.LogF), K: utils.Pointy(18), Mod1Degree: utils.Pointy(poly.NominalDegree),
		DoubleAngle: utils.Pointy(poly.Angles), Mod1InvDegree: utils.Pointy(poly.Inverse), EphemeralSecretWeight: utils.Pointy(32),
		LogMessageRatio: utils.Pointy(3), Mod1Type: mod1.CosDiscrete,
	})
	if err != nil {
		row["error"] = err.Error()
		return row
	}
	if shape.KeepP {
		config.BootstrappingParameters, err = ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: config.BootstrappingParameters.Q(),
			P: []uint64{p0}, LogDefaultScale: 40, Xs: res.Xs(), Xe: res.Xe()})
		if err != nil {
			row["error"] = err.Error()
			return row
		}
	}
	p := config.BootstrappingParameters
	if !slices.Equal(p.Q()[:shape.Output+1], res.Q()) || len(p.P()) != 1 {
		panic("B268 changed the ordered residual prefix or native one-P shape")
	}
	row["admissible_constructor"] = true
	caps := rmsRefreshCaps(config)
	for k, v := range rmsRefreshPrice(config, caps) {
		row[k] = v
	}
	qp, ok := new(big.Int).SetString(row["qp_product"].(string), 10)
	if !ok {
		panic("B268 could not recover exact QP")
	}
	row["within_classical_ternary_guide_430"] = qp.Cmp(new(big.Int).Lsh(big.NewInt(1), 430)) <= 0
	row["ring_up_q_cap"], row["ring_down_q_cap"] = 0, 1
	bridge := rmsRefreshKeyBytes(p.N(), 0) + rmsRefreshKeyBytes(p.N(), 1)
	row["ring_switch_projection_coefficients"] = bridge
	row["capped_refresh_including_ring_switch_coefficients"] = row["coefficient_key_bytes"].(int64) + bridge
	row["output_q_level"] = shape.Output
	for name, d := range map[string]dft.MatrixLiteral{"cts": config.CoeffsToSlotsParameters, "stc": config.SlotsToCoeffsParameters} {
		counts, total := b268DFTCounts(d, p.LogN()), 0
		for _, count := range counts {
			total += count
		}
		row[name+"_diagonal_counts"] = counts
		row[name+"_prepared_coefficients_bytes"] = int64(8 * p.N() * (d.LevelQ + 2) * total)
	}
	return row
}

func TestBatch268RefreshScreen(t *testing.T) {
	path := os.Getenv("MOLLU_B268_SCREEN")
	if path == "" {
		t.Skip("requires a fresh B268 screen receipt")
	}
	source, spec := os.Getenv("MOLLU_B268_SOURCE"), os.Getenv("MOLLU_B268_SPEC")
	if len(source) != 40 || spec == "" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B268 needs pinned source, specification and one-CPU policy")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b268/stock-refresh-screen/v1", "status": "incomplete", "source": source,
		"spec_sha256": complexPanelFileHash(t, spec), "binary_sha256": complexPanelFileHash(t, bin),
		"driver_sha256": complexPanelFileHash(t, "stories_b268_refresh_screen_test.go"),
		"arch":          runtime.GOARCH, "os": runtime.GOOS, "go_version": runtime.Version()}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var f b219Fixture
	var norms b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B268_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, os.Getenv("MOLLU_B268_B170"), &norms) != successorSHA || len(norms.Pairs) != 32 {
		t.Fatal("B268 missing pinned public fixture")
	}
	q := b268Suffix(t, b249Q0, b249Q1, b249P)
	producer, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q[:2], P: []uint64{b249P}, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	public := b247Pack(t, f.Rows)
	_, energies := b254References(t, public, f, norms)
	phases := b268Encode(t, producer, energies)
	targets := make([][]*b268Target, len(phases))
	for i, phase := range phases {
		targets[i] = b268Targets(phase)
	}
	delta := math.Ldexp(7.0, 102) / float64(b249Q1)
	perturbance, amplitude := 2*delta*b247Gate/float64(b249Q0), math.Ldexp(1, 55)/(2*delta)
	report["polynomial_coefficient_model"], report["fixture_sha256"], report["b170_sha256"] = phases, b219FixtureSHA, successorSHA
	report["residual_chain_q7"], report["original_p0"] = q, b249P
	report["incoming_gate"], report["principal_endpoint_perturbation"], report["after_stc_amplitude"] = b247Gate, perturbance, amplitude
	var screens []b268Screen
	for _, degree := range []int{36, 48, 64} {
		for angles := range 4 {
			for _, inv := range []int{0, 3, 5, 7} {
				screens = append(screens, b268PolyScreen(t, producer, b268Polynomials{degree, angles, inv}, phases, targets, perturbance, amplitude))
			}
		}
	}
	best, shallow, baseline := 0, -1, b268Polynomials{48, 3, 5}
	for i, d := range screens {
		b := screens[best]
		if d.Worst < b.Worst || (d.Worst == b.Worst && d.LiteralDepth < b.LiteralDepth) {
			best = i
		}
		if d.Literal.Inverse > 0 && (shallow < 0 || d.LiteralDepth < screens[shallow].LiteralDepth) {
			shallow = i
		}
	}
	report["profiles"], report["selected_index"], report["lowest_depth_inverse_index"] = screens, best, shallow
	t.Logf("B268 selected %+v worst endpoint sum %.10g, finite gate %t", screens[best].Literal, screens[best].Worst, screens[best].Pass)
	var geometry []map[string]any
	seen := map[b268Polynomials]bool{}
	for _, degree := range []b268Polynomials{screens[best].Literal, screens[shallow].Literal, baseline} {
		if seen[degree] {
			continue
		}
		seen[degree] = true
		for _, scale := range []int{44, 48} {
			geometry = append(geometry,
				b268Price(b268Geometry{"q7_one_group", 7, scale, [][]int{{20, 20, 20}}, [][]int{{20, 20, 20}}, true}, degree, q, b249P),
				b268Price(b268Geometry{"q7_two_groups", 7, scale, [][]int{{25, 25}, {25, 25}}, [][]int{{25, 25}, {25, 25}}, true}, degree, q, b249P))
		}
		for _, scale := range []int{20, 22, 24, 28} {
			geometry = append(geometry, b268Price(b268Geometry{"q1_short_cost_screen", 1, scale, [][]int{{18, 18, 18}}, [][]int{{15, 15, 15}}, false}, degree, q, b249P))
		}
	}
	report["geometry"], report["status"] = geometry, "complete"
}
