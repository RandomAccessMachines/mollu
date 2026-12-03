package quantized

import (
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
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	successorLevel   = 6
	successorLow     = 1.0 / 32
	successorHigh    = 1.0 / 4
	successorCenter  = (successorLow + successorHigh) / 2
	successorRadius  = (successorHigh - successorLow) / 2
	successorEpsilon = 1e-5
	successorSquareQ = 120259674113
	successorSHA     = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
)

type successorRow struct {
	Tokens   [2]int                     `json:"tokens"`
	Skip     [attentionFeatures]float64 `json:"skip"`
	Energy   [oddGapHeads]float64       `json:"fitted_paired_energies"`
	Inverse  [oddGapHeads]float64       `json:"fitted_paired_inverses"`
	Residual [attentionFeatures]float64 `json:"fitted_residual"`
	Fit      [attentionFeatures]float64 `json:"fitted_norm"`
	Model    [attentionFeatures]float64 `json:"model_norm"`
}

type successorFixture struct {
	Schema    string                     `json:"schema"`
	Archive   string                     `json:"b089_sha256"`
	Roster    string                     `json:"b132_sha256"`
	Ingress   string                     `json:"b154_sha256"`
	Domain    [2]float64                 `json:"domain"`
	Epsilon   float64                    `json:"epsilon"`
	Chebyshev []float64                  `json:"chebyshev"`
	Gamma     [attentionFeatures]float64 `json:"gamma"`
	Warmup    successorRow               `json:"warmup"`
	Pairs     []successorRow             `json:"pairs"`
}

type successorStage struct {
	Level        int     `json:"level"`
	LogScale     float64 `json:"log_scale"`
	Checked      int     `json:"checked_complex_slots"`
	MaxComplex   float64 `json:"max_complex_error"`
	MaxComponent float64 `json:"max_component_error"`
	MaxGuard     float64 `json:"max_unused_slot_magnitude"`
	MinReal      float64 `json:"min_real"`
	MaxReal      float64 `json:"max_real"`
	MaxImag      float64 `json:"max_absolute_imaginary"`
}

type successorPacket struct {
	Inputs         []terminalAttentionWire   `json:"inputs"`
	Output         terminalAttentionWire     `json:"output"`
	Checks         map[string]successorStage `json:"checks"`
	Ops            []oddGapEvent             `json:"operations"`
	CPU            int64                     `json:"online_cpu_ns"`
	PrefixCPU      int64                     `json:"projection_cpu_ns"`
	SuffixCPU      int64                     `json:"residual_rms_cpu_ns"`
	Wall           int64                     `json:"online_wall_ns"`
	Alloc          uint64                    `json:"online_allocated_bytes"`
	GC             uint32                    `json:"online_gc_count"`
	InputUnchanged bool                      `json:"inputs_unchanged"`
	Pass           bool                      `json:"pass"`
	Failure        string                    `json:"failure,omitempty"`
}

type successorRun struct {
	Bank   terminalAttentionWire   `json:"key_bank"`
	Keys   []terminalAttentionWire `json:"key_material"`
	Caps   map[int]int             `json:"rotation_caps"`
	KeyCPU int64                   `json:"key_issuance_cpu_ns"`
	Setup  int64                   `json:"public_prepare_cpu_ns"`
	Warmup successorPacket         `json:"warmup"`
	Packet successorPacket         `json:"packet"`
}

func successorPack(v [attentionFeatures]float64, f int) complex128 {
	return complex(v[f], v[f+complexPanelWidth])
}

func successorInputs(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, enc *rlwe.Encryptor,
	rows []projectionIngressRow, fixture []successorRow, radii []int, gapScale rlwe.Scale,
) []*rlwe.Ciphertext {
	t.Helper()
	query, k0, k1 := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
	u, v, skip := make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
	for i := range query {
		lane := i % terminalAttentionLanes % len(rows)
		h, f := i/terminalAttentionLanes%oddGapHeads, i/projectionStride
		row := &rows[lane]
		query[i] = math.Ldexp(float64(row.Query[h][f%8]), -20) / float64(radii[h])
		k0[i] = math.Ldexp(float64(row.Previous[h][f%8]), -20)
		k1[i] = math.Ldexp(float64(row.Current[h][f%8]), -20)
		encode := func(m [attentionFeatures]int64) complex128 {
			return complex(math.Ldexp(float64(m[f]), -13), math.Ldexp(float64(m[f+complexPanelWidth]), -13))
		}
		u[i], v[i], skip[i] = encode(row.terminal.U[h]), encode(row.terminal.V[h]), successorPack(fixture[lane].Skip, f)
	}
	ready := func(values any, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	ks, vs := rlwe.NewScale(p.Q()[p.MaxLevel()]), rlwe.NewScale(1<<33)
	return []*rlwe.Ciphertext{ready(query, p.MaxLevel(), gapScale), ready(k0, p.MaxLevel(), ks),
		ready(k1, p.MaxLevel(), ks), ready(u, successorLevel+1, vs), ready(v, successorLevel+1, vs),
		ready(skip, successorLevel, p.DefaultScale())}
}

func successorEvaluate(t *testing.T, p ckks.Parameters, trace *oddGapTrace, eval *polynomial.Evaluator,
	gate polynomial.PolynomialVector, inverse bignum.Polynomial, weights [2]*rlwe.Plaintext, in []*rlwe.Ciphertext,
) (output map[string]*rlwe.Ciphertext, prefixCPU int64, err error) {
	t.Helper()
	start := mvbCPU(t)
	output = make(map[string]*rlwe.Ciphertext)
	gap, err := projectionIngressDot(trace, in[0], in[1], in[2])
	if err != nil {
		return output, 0, fmt.Errorf("gap: %w", err)
	}
	output["gap"] = gap
	values, err := projectionIngressValues(trace, in[3], in[4])
	if err != nil {
		return output, 0, fmt.Errorf("value difference: %w", err)
	}
	weight, err := eval.Evaluate(gap, gate, rlwe.NewScale(2*p.Q()[successorLevel+1]))
	if err != nil {
		return output, 0, fmt.Errorf("P47: %w", err)
	}
	projected, err := trace.MulRelinNew(weight, values.difference)
	if err != nil {
		return output, 0, fmt.Errorf("weighted value: %w", err)
	}
	if err := trace.Rescale(projected, projected); err != nil {
		return output, 0, fmt.Errorf("projection rescale: %w", err)
	}
	if err := trace.Add(projected, values.mean, projected); err != nil {
		return output, 0, fmt.Errorf("projection mean: %w", err)
	}
	if err := projectionIngressFold(trace, projected, []int{32, 64, 128}); err != nil {
		return output, 0, fmt.Errorf("head fold: %w", err)
	}
	output["projected"] = projected
	prefixCPU = mvbCPU(t) - start
	residual, err := trace.AddNew(projected, in[5])
	if err != nil {
		return output, prefixCPU, fmt.Errorf("residual: %w", err)
	}
	output["residual"] = residual
	conjugate, err := trace.ConjugateNew(residual)
	if err = trace.end(oddGapStart("conjugate", residual, nil), conjugate, err); err != nil {
		return output, prefixCPU, fmt.Errorf("residual conjugate: %w", err)
	}
	z, err := trace.MulRelinNew(residual, conjugate)
	if err != nil {
		return output, prefixCPU, fmt.Errorf("paired energy: %w", err)
	}
	if err := trace.Rescale(z, z); err != nil {
		return output, prefixCPU, fmt.Errorf("energy rescale: %w", err)
	}
	if err := projectionIngressFold(trace, z, []int{256, 512, 1024, 2048, 4096}); err != nil {
		return output, prefixCPU, fmt.Errorf("energy reduction: %w", err)
	}
	z.Scale = z.Scale.Mul(rlwe.NewScale(64 * successorRadius))
	if err := trace.Add(z, (successorEpsilon-successorCenter)/successorRadius, z); err != nil {
		return output, prefixCPU, fmt.Errorf("energy coordinate: %w", err)
	}
	output["energy_coordinate"] = z
	r, err := eval.Evaluate(z, inverse, rlwe.NewScale(p.Q()[1]))
	if err != nil {
		return output, prefixCPU, fmt.Errorf("inverse polynomial: %w", err)
	}
	output["inverse"] = r
	left, err := trace.MulNew(residual, weights[0])
	if err != nil {
		return output, prefixCPU, fmt.Errorf("gamma positive: %w", err)
	}
	right, err := trace.MulNew(conjugate, weights[1])
	if err != nil {
		return output, prefixCPU, fmt.Errorf("gamma negative: %w", err)
	}
	if err := trace.Add(left, right, left); err != nil {
		return output, prefixCPU, fmt.Errorf("gamma join: %w", err)
	}
	if err := trace.Rescale(left, left); err != nil {
		return output, prefixCPU, fmt.Errorf("gamma rescale: %w", err)
	}
	normalized, err := trace.MulRelinNew(left, r)
	if err != nil {
		return output, prefixCPU, fmt.Errorf("weighted normalization: %w", err)
	}
	if err := trace.Rescale(normalized, normalized); err != nil {
		return output, prefixCPU, fmt.Errorf("normalization rescale: %w", err)
	}
	output["normalized"] = normalized
	return output, prefixCPU, nil
}

func successorCheck(p ckks.Parameters, encoder *ckks.Encoder, dec *rlwe.Decryptor,
	ct *rlwe.Ciphertext, wantLevel int, wantScale rlwe.Scale, expected func(int) (complex128, bool),
) (m successorStage, err error) {
	m.Level, m.LogScale = ct.Level(), ct.Scale.Log2()
	if err := projectionIngressMeta(p, ct, wantLevel, wantScale); err != nil {
		return m, err
	}
	slots := make([]complex128, p.MaxSlots())
	if err := encoder.Decode(dec.DecryptNew(ct), slots); err != nil {
		return m, err
	}
	m.MinReal, m.MaxReal = real(slots[0]), real(slots[0])
	for i, value := range slots {
		if !storiesFinite(real(value)) || !storiesFinite(imag(value)) {
			return successorStage{Level: ct.Level(), LogScale: ct.Scale.Log2()}, fmt.Errorf("nonfinite slot %d", i)
		}
		m.MinReal, m.MaxReal = min(m.MinReal, real(value)), max(m.MaxReal, real(value))
		m.MaxImag = max(m.MaxImag, math.Abs(imag(value)))
		if want, occupied := expected(i); occupied {
			dist := want - value
			m.MaxComplex = max(m.MaxComplex, cmplx.Abs(dist))
			m.MaxComponent = max(m.MaxComponent, math.Abs(real(dist)), math.Abs(imag(dist)))
			m.Checked++
		} else {
			m.MaxGuard = max(m.MaxGuard, cmplx.Abs(value))
		}
	}
	return m, nil
}

func TestBatch170ProjectedResidualRMS(t *testing.T) {
	archivePath, rosterPath, ingressPath := os.Getenv("MOLLU_B154_B089"), os.Getenv("MOLLU_B154_B132"), os.Getenv("MOLLU_B154_FIXTURE")
	fixturePath, mode, receipt := os.Getenv("MOLLU_B170_FIXTURE"), os.Getenv("MOLLU_B170_MODE"), os.Getenv("MOLLU_B170_RECEIPT")
	if fixturePath == "" && mode == "" && receipt == "" {
		t.Skip("requires the B170 public residual and normalization fixture")
	}
	if archivePath == "" || rosterPath == "" || ingressPath == "" || fixturePath == "" || receipt == "" ||
		(mode != "pilot" && mode != "profile") || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("invalid B170 configuration")
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var ingress projectionIngressFixture
	var fixture successorFixture
	a, r, ing := oddGapLoad(t, archivePath, &archive), oddGapLoad(t, rosterPath, &roster), oddGapLoad(t, ingressPath, &ingress)
	if oddGapLoad(t, fixturePath, &fixture) != successorSHA || a != complexPanelArchiveSHA || r != complexPanelFixtureSHA ||
		ing != projectionFixtureSHA || fixture.Archive != a || fixture.Roster != r || fixture.Ingress != ing ||
		fixture.Schema != "mollu/batch-170/projected-residual-rms-fixture/v1" || fixture.Domain != [2]float64{successorLow, successorHigh} ||
		fixture.Epsilon != successorEpsilon || len(fixture.Chebyshev) != 16 || len(fixture.Pairs) != terminalAttentionLanes ||
		len(ingress.Pairs) != terminalAttentionLanes || len(roster.Population) != terminalAttentionLanes || fixture.Warmup.Tokens != ingress.Warmup.Tokens {
		t.Fatal("changed B170 inputs or workload contract")
	}
	projectionIngressBind(t, &ingress.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range fixture.Pairs {
		projectionIngressBind(t, &ingress.Pairs[i], roster.Population[i], archive.Selected.Radii)
		if fixture.Pairs[i].Tokens != ingress.Pairs[i].Tokens {
			t.Fatal("residual token does not match the projection")
		}
	}
	q := []uint64{archive.Moduli.Q[featurePanelOffset]}
	q = append(q, archive.Moduli.Q[1:successorLevel]...)
	q = append(q, successorSquareQ)
	q = append(q, archive.Moduli.Q[featurePanelOffset+1:oddGapInputLevel+2]...)
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	if p.MaxLevel() != successorLevel+8 || p.MaxSlots() != projectionStride*complexPanelWidth || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("wrong native successor shape")
	}
	gate := oddGapPolynomial(t, archive, p.MaxSlots())
	gate.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < p.MaxSlots(); i++ {
		h := i / terminalAttentionLanes % oddGapHeads
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	gapScale := projectionIngressScale(p.Q()[successorLevel:], rlwe.NewScale(2*p.Q()[successorLevel+1]))
	squareScale := p.DefaultScale().Mul(p.DefaultScale()).Div(rlwe.NewScale(p.Q()[successorLevel]))
	inverse := bignum.NewPolynomial(bignum.Chebyshev, fixture.Chebyshev, [2]float64{-1, 1})
	var runs []successorRun
	keyDraws := 3
	if mode == "pilot" {
		keyDraws = 1
	}
	for draw := 0; draw < keyDraws; draw++ {
		var run successorRun
		start := mvbCPU(t)
		keygen := rlwe.NewKeyGenerator(p)
		secret := keygen.GenSecretKeyNew()
		relin := keygen.GenRelinearizationKeyNew(secret)
		if relin.LevelQ() != p.MaxLevel() || relin.LevelP() != 0 {
			t.Fatal("wrong successor relinearization basis")
		}
		var keys []*rlwe.GaloisKey
		run.Caps = make(map[int]int)
		for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
			cap := successorLevel
			gal := p.GaloisElement(shift)
			switch shift {
			case 256, 512, 1024:
				cap = successorLevel + 7
			case 2048, 4096:
				cap = successorLevel - 1
			case -1:
				gal = p.GaloisElementForComplexConjugation()
			}
			key := keygen.GenGaloisKeyNew(gal, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
			if key.LevelQ() != cap || key.LevelP() != 0 || key.GaloisElement != gal {
				t.Fatal("wrong successor Galois basis or identity")
			}
			run.Caps[shift] = cap
			keys = append(keys, key)
		}
		run.KeyCPU = mvbCPU(t) - start
		bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
		run.Bank = terminalAttentionWireRecord(t, "successor_bank", bank)
		run.Keys = []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}
		for i, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
			run.Keys = append(run.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("rotation_%d", shift), keys[i]))
		}
		encoder, enc, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
		trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
		evaluator := polynomial.NewEvaluator(p, trace.Evaluator)
		evaluator.Evaluator.Evaluator = trace
		start = mvbCPU(t)
		var weights [2]*rlwe.Plaintext
		for branch := range weights {
			coeff := make([]float64, p.MaxSlots())
			for slot := range coeff {
				if slot/terminalAttentionLanes%oddGapHeads == 0 {
					f := slot / projectionStride
					sign := float64(1 - 2*branch)
					coeff[slot] = (fixture.Gamma[f] + sign*fixture.Gamma[f+complexPanelWidth]) / 2
				}
			}
			weights[branch] = ckks.NewPlaintext(p, successorLevel)
			weights[branch].Scale = rlwe.NewScale(p.Q()[successorLevel])
			checkSignedCKKSError(t, encoder.Encode(coeff, weights[branch]))
		}
		run.Setup = mvbCPU(t) - start
		packet := func(in []projectionIngressRow, reference []successorRow) (out successorPacket) {
			inputs := successorInputs(t, p, encoder, enc, in, reference, archive.Selected.Radii, gapScale)
			for i, name := range []string{"query", "previous_key", "current_key", "previous_value", "current_value", "skip"} {
				out.Inputs = append(out.Inputs, terminalAttentionWireRecord(t, name, inputs[i]))
			}
			var before, after runtime.MemStats
			trace.events = nil
			runtime.ReadMemStats(&before)
			startCPU, startWall := mvbCPU(t), time.Now()
			stages, prefix, err := successorEvaluate(t, p, trace, evaluator, gate, inverse, weights, inputs)
			out.CPU, out.Wall = mvbCPU(t)-startCPU, time.Since(startWall).Nanoseconds()
			out.PrefixCPU, out.SuffixCPU = prefix, out.CPU-prefix
			runtime.ReadMemStats(&after)
			out.Alloc, out.GC, out.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
			out.InputUnchanged = true
			for i := range inputs {
				out.InputUnchanged = out.InputUnchanged && out.Inputs[i] == terminalAttentionWireRecord(t, out.Inputs[i].Operation, inputs[i])
			}
			if err != nil {
				out.Failure = err.Error()
				return out
			}
			out.Output = terminalAttentionWireRecord(t, "normalized", stages["normalized"])
			out.Checks = make(map[string]successorStage)
			for _, stage := range []struct {
				name  string
				level int
				scale rlwe.Scale
			}{
				{"gap", successorLevel + 7, gapScale}, {"projected", successorLevel, p.DefaultScale()},
				{"residual", successorLevel, p.DefaultScale()}, {"energy_coordinate", successorLevel - 1, squareScale.Mul(rlwe.NewScale(64 * successorRadius))},
				{"inverse", 1, rlwe.NewScale(p.Q()[1])}, {"normalized", 0, p.DefaultScale()}, {"model", 0, p.DefaultScale()},
			} {
				source := stages[stage.name]
				if stage.name == "model" {
					source = stages["normalized"]
				}
				m, err := successorCheck(p, encoder, dec, source, stage.level, stage.scale, func(i int) (complex128, bool) {
					lane, h, f := i%terminalAttentionLanes%len(reference), i/terminalAttentionLanes%oddGapHeads, i/projectionStride
					row := &reference[lane]
					switch stage.name {
					case "gap":
						return complex(math.Ldexp(float64(in[lane].Gap[h]), -40)/float64(archive.Selected.Radii[h]), 0), true
					case "projected":
						return successorPack(in[lane].terminal.Target, f), h == 0
					case "residual":
						return successorPack(row.Residual, f), h == 0
					case "energy_coordinate":
						return complex((row.Energy[h]-successorCenter)/successorRadius, 0), true
					case "inverse":
						return complex(row.Inverse[h], 0), true
					case "normalized":
						return successorPack(row.Fit, f), h == 0
					default:
						return successorPack(row.Model, f), h == 0
					}
				})
				out.Checks[stage.name] = m
				if out.Failure == "" && err != nil {
					out.Failure = stage.name + ": " + err.Error()
				}
			}
			energy, norm := out.Checks["energy_coordinate"], out.Checks["normalized"]
			for _, check := range []struct {
				name string
				ok   bool
			}{
				{"gap", out.Checks["gap"].Checked == p.MaxSlots() && out.Checks["gap"].MaxComplex <= 1e-5},
				{"projected", out.Checks["projected"].MaxComponent <= 5e-4},
				{"residual", out.Checks["residual"].MaxComplex <= 5e-4},
				{"energy_coordinate", energy.Checked == p.MaxSlots() && energy.MinReal > -1 && energy.MaxReal < 1 && energy.MaxComplex <= 5e-4},
				{"inverse", out.Checks["inverse"].MaxComplex <= 5e-4},
				{"normalized", norm.Checked == p.MaxSlots()/oddGapHeads && norm.MaxComplex <= 5e-4 && norm.MaxGuard <= 5e-4},
				{"model", out.Checks["model"].MaxComponent <= 2e-3}, {"input immutability", out.InputUnchanged},
			} {
				if out.Failure == "" && !check.ok {
					out.Failure = check.name + " gate failed"
				}
			}
			out.Pass = out.Failure == ""
			return out
		}
		run.Warmup = packet([]projectionIngressRow{ingress.Warmup}, []successorRow{fixture.Warmup})
		run.Packet = packet(ingress.Pairs, fixture.Pairs)
		runs = append(runs, run)
		t.Logf("draw %d projection %.1f ms successor %.1f ms, gate warmup=%q packet=%q", draw+1, float64(run.Packet.PrefixCPU)/1e6,
			float64(run.Packet.SuffixCPU)/1e6, run.Warmup.Failure, run.Packet.Failure)
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	sources := complexPanelSourceHashes(t)
	for _, name := range []string{"stories_attention_successor_test.go", "stories_projection_ingress_test.go"} {
		sources[name] = complexPanelFileHash(t, name)
	}
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	w := json.NewEncoder(out)
	w.SetIndent("", "  ")
	checkSignedCKKSError(t, w.Encode(map[string]any{"schema": "mollu/batch-170/projected-residual-rms/v1", "mode": mode,
		"timing_eligibility": "diagnostic", "q": p.Q(), "p": p.P(), "log_n": p.LogN(), "slots": p.MaxSlots(), "runs": runs,
		"fixture_sha256": successorSHA, "source_sha256": sources, "binary_sha256": complexPanelFileHash(t, exe),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}))
	checkSignedCKKSError(t, out.Close())
	for _, run := range runs {
		if !run.Warmup.Pass || !run.Packet.Pass {
			t.Error("the B170 composed path failed its gate")
		}
	}
}
