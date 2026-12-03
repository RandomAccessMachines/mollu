//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	pairLayerBase     = 6
	pairLayerHidden   = 172
	pairLayerModelSHA = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
	pairLayerFitSHA   = "c51dd11653e50e1d40f4f0ff40ce25e292dbe7edab4d639e33edbb4f8d04e137"
)

type pairLayerRow struct {
	Tokens      [2]int                     `json:"tokens"`
	Gate        [pairLayerHidden]float64   `json:"gate"`
	Up          [pairLayerHidden]float64   `json:"up"`
	FittedFFN   [attentionFeatures]float64 `json:"fitted_ffn"`
	ModelFFN    [attentionFeatures]float64 `json:"model_ffn"`
	FittedLayer [attentionFeatures]float64 `json:"fitted_layer"`
	ModelLayer  [attentionFeatures]float64 `json:"model_layer"`
}

type pairLayerFixture struct {
	Schema      string    `json:"schema"`
	Checkpoint  string    `json:"checkpoint_sha256"`
	Weights     string    `json:"weight_blocks_sha256"`
	Norm        string    `json:"b170_sha256"`
	Roster      string    `json:"b132_sha256"`
	GateScale   float64   `json:"gate_scale"`
	ComplexStep float64   `json:"complex_step"`
	Chebyshev   []float64 `json:"chebyshev"`
	Plain       struct {
		Pass bool `json:"passes"`
	} `json:"plain_screen"`
	Warmup pairLayerRow   `json:"warmup"`
	Pairs  []pairLayerRow `json:"pairs"`
}

type pairLayerWeights struct{ w1, w3, w2 []float64 }

func pairLayerCheckpoint(t *testing.T, path, want string) pairLayerWeights {
	t.Helper()
	const features, hidden, layers, vocabulary, kvWidth = 64, 172, 5, 512, 32
	raw, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	if len(raw) != 1056540 || fmt.Sprintf("%x", sha256.Sum256(raw)) != pairLayerModelSHA {
		t.Fatal("changed Stories260K checkpoint")
	}
	gamma := vocabulary*features + layers*(features+2*features*features+2*features*kvWidth)
	w1 := gamma + layers*features
	w2 := w1 + layers*features*hidden
	w3 := w2 + layers*features*hidden
	h := sha256.New()
	read := func(start, count int) []float64 {
		block := raw[28+4*start : 28+4*(start+count)]
		_, _ = h.Write(block)
		values := make([]float64, count)
		for i := range values {
			values[i] = float64(math.Float32frombits(binary.LittleEndian.Uint32(block[4*i:])))
		}
		return values
	}
	_ = read(gamma, features)
	weights := pairLayerWeights{read(w1, hidden*features), read(w3, hidden*features), read(w2, hidden*features)}
	if hex.EncodeToString(h.Sum(nil)) != want {
		t.Fatal("Go weights disagree with the public checkpoint extraction")
	}
	return weights
}

type pairLayerMLP struct {
	core      *storiesFFNPlan
	left      lintrans.LinearTransformation
	right     lintrans.LinearTransformation
	down      lintrans.LinearTransformation
	hiddenTag rlwe.Scale
	step      float64
}

func makePairLayerMLP(t *testing.T, p ckks.Parameters, w pairLayerWeights, f pairLayerFixture) pairLayerMLP {
	t.Helper()
	c := storiesBlockedEightPower(t, f.Chebyshev)
	core := &storiesFFNPlan{params: p, shape: storiesShape{model: attentionFeatures, slots: p.MaxSlots(),
		batch: terminalAttentionLanes, dim: p.LogMaxDimensions()}, arm: storiesStepRealBlockedEight, hLevel: 1, gatedLevel: 1,
		keyLevels: make(map[uint64]int), blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	left, right, down := lintrans.Diagonals[complex128]{}, lintrans.Diagonals[complex128]{}, lintrans.Diagonals[complex128]{}
	for delta := range complexPanelWidth {
		shift := delta * projectionStride
		left[shift], right[shift], down[shift] = make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
		for i := range p.MaxSlots() {
			h, panel := pairLayerCoordinates(i)
			source := (panel + delta) % complexPanelWidth
			if hidden := source*oddGapHeads + h; hidden < pairLayerHidden {
				down[shift][i] = complex(w.w2[panel*pairLayerHidden+hidden], w.w2[(panel+complexPanelWidth)*pairLayerHidden+hidden])
			}
			hidden := panel*oddGapHeads + h
			if hidden >= pairLayerHidden {
				continue
			}
			if h != 0 {
				source = (source + 1) % complexPanelWidth
			}
			lo := hidden*attentionFeatures + source
			hi := lo + complexPanelWidth
			a := complex(w.w1[lo]/f.GateScale, w.w3[lo]*f.ComplexStep)
			b := complex(w.w1[hi]/f.GateScale, w.w3[hi]*f.ComplexStep)
			left[shift][i], right[shift][i] = (a-1i*b)/2, (a+1i*b)/2
		}
	}
	enc := ckks.NewEncoder(p)
	inputScale := rlwe.NewScale(p.Q()[pairLayerBase])
	hiddenScale := storiesBlockedEightGeometry(p, pairLayerBase-1, p.DefaultScale(), core.blockedEight)
	downScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[1])).Div(hiddenScale)
	return pairLayerMLP{core, core.prepare(t, enc, left, pairLayerBase, inputScale),
		core.prepare(t, enc, right, pairLayerBase, inputScale), core.prepare(t, enc, down, 1, downScale), hiddenScale, f.ComplexStep}
}

func pairLayerCoordinates(i int) (head, feature int) {
	return i / terminalAttentionLanes % oddGapHeads, i / projectionStride % complexPanelWidth
}

type pairLayerOutput struct {
	affine, delta, final *rlwe.Ciphertext
}

func (m pairLayerMLP) execute(t *testing.T, p ckks.Parameters, ev *oddGapTrace,
	normalized, residual *rlwe.Ciphertext,
) pairLayerOutput {
	t.Helper()
	checkSignedCKKSError(t, projectionIngressMeta(p, normalized, pairLayerBase, p.DefaultScale()))
	checkSignedCKKSError(t, projectionIngressMeta(p, residual, pairLayerBase+successorLevel, p.DefaultScale()))
	broadcast := normalized.CopyNew()
	checkSignedCKKSError(t, projectionIngressFold(ev, broadcast, []int{32, 64, 128}))
	conjugate, err := ev.ConjugateNew(broadcast)
	checkSignedCKKSError(t, err)
	linear := lintrans.NewEvaluator(ev.Evaluator)
	a, err := linear.EvaluateNew(broadcast, m.left)
	checkSignedCKKSError(t, err)
	b, err := linear.EvaluateNew(conjugate, m.right)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(a, b, a))
	checkSignedCKKSError(t, ev.Rescale(a, a))
	field := storiesFFNEvaluator{plan: m.core, eval: ev.Evaluator}
	hidden := field.activate(t, a, nil)
	checkSignedCKKSError(t, projectionIngressMeta(p, hidden, 1, m.hiddenTag))
	field.realOutput(t, hidden, m.step)
	delta, err := linear.EvaluateNew(hidden, m.down)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(delta, delta))
	checkSignedCKKSError(t, projectionIngressMeta(p, delta, 0, p.DefaultScale()))
	delta.Scale = p.DefaultScale()
	checkSignedCKKSError(t, projectionIngressFold(ev, delta, []int{32, 64, 128}))
	final, err := ev.AddNew(delta, residual)
	checkSignedCKKSError(t, err)
	return pairLayerOutput{a, delta, final}
}

type pairLayerModelError struct {
	Aggregate float64 `json:"aggregate"`
	WorstRow  float64 `json:"worst_row"`
	Component float64 `json:"max_component"`
}

func pairLayerError(decoded []complex128, rows []pairLayerRow, target func(pairLayerRow) [64]float64) pairLayerModelError {
	var squares, energy, worst, maximum float64
	for copyID := range 2 {
		for q := range terminalAttentionLanes {
			want := target(rows[q%len(rows)])
			var local, total float64
			for f := range complexPanelWidth {
				z := decoded[copyID*8192+f*projectionStride+q] - successorPack(want, f)
				local += real(z)*real(z) + imag(z)*imag(z)
				total += want[f]*want[f] + want[f+complexPanelWidth]*want[f+complexPanelWidth]
				maximum = max(maximum, math.Abs(real(z)), math.Abs(imag(z)))
			}
			squares, energy = squares+local, energy+total
			worst = max(worst, math.Sqrt(local)/max(math.Sqrt(total), math.Ldexp(1, -20)))
		}
	}
	return pairLayerModelError{math.Sqrt(squares) / max(math.Sqrt(energy), math.Ldexp(1, -20)), worst, maximum}
}

type pairLayerPacket struct {
	Inputs     []terminalAttentionWire   `json:"inputs"`
	Output     terminalAttentionWire     `json:"output"`
	Checks     map[string]successorStage `json:"checks"`
	ModelFFN   pairLayerModelError       `json:"ffn_vs_model"`
	ModelLayer pairLayerModelError       `json:"layer_vs_model"`
	CPU        int64                     `json:"online_cpu_ns"`
	Projection int64                     `json:"projection_cpu_ns"`
	RMS        int64                     `json:"residual_rms_cpu_ns"`
	MLP        int64                     `json:"mlp_and_final_residual_cpu_ns"`
	Wall       int64                     `json:"online_wall_ns"`
	Alloc      uint64                    `json:"online_allocated_bytes"`
	Pass       bool                      `json:"pass"`
	Failure    string                    `json:"failure,omitempty"`
}

func (r *pairLayerPacket) gate(ok bool, name string) {
	if !ok && r.Failure == "" {
		r.Failure = name
	}
}

type pairLayerRun struct {
	Arm    string                  `json:"arm"`
	Bank   terminalAttentionWire   `json:"key_bank"`
	Keys   []terminalAttentionWire `json:"key_material"`
	Caps   map[uint64]int          `json:"galois_caps"`
	Relin  int                     `json:"relin_cap"`
	KeyCPU int64                   `json:"key_issuance_cpu_ns"`
	Warmup pairLayerPacket         `json:"warmup"`
	Packet pairLayerPacket         `json:"packet"`
}

func pairLayerChecks(t *testing.T, out *pairLayerPacket, p ckks.Parameters, enc *ckks.Encoder, dec *rlwe.Decryptor,
	source map[string]*rlwe.Ciphertext, output pairLayerOutput, in []projectionIngressRow, norm []successorRow,
	rows []pairLayerRow, radii []int, gapScale rlwe.Scale,
) {
	t.Helper()
	scale := p.DefaultScale()
	square := scale.Mul(scale).Div(rlwe.NewScale(p.Q()[pairLayerBase+successorLevel]))
	out.Checks = make(map[string]successorStage)
	for _, stage := range []struct {
		name  string
		level int
		scale rlwe.Scale
	}{
		{"gap", p.MaxLevel() - 1, gapScale}, {"projected", 12, scale}, {"residual", 12, scale},
		{"energy_coordinate", 11, square.Mul(rlwe.NewScale(64 * successorRadius))}, {"inverse", 7, rlwe.NewScale(p.Q()[7])},
		{"normalized", 6, scale}, {"model_norm", 6, scale}, {"affine_gate", 5, scale}, {"ffn", 0, scale}, {"layer", 0, scale},
	} {
		ct := source[stage.name]
		switch stage.name {
		case "model_norm":
			ct = source["normalized"]
		case "affine_gate":
			ct = output.affine
		case "ffn":
			ct = output.delta
		case "layer":
			ct = output.final
		}
		stats, err := successorCheck(p, enc, dec, ct, stage.level, stage.scale, func(i int) (complex128, bool) {
			lane := i % terminalAttentionLanes % len(rows)
			h, f := pairLayerCoordinates(i)
			r, w := norm[lane], rows[lane]
			switch stage.name {
			case "gap":
				return complex(math.Ldexp(float64(in[lane].Gap[h]), -40)/float64(radii[h]), 0), true
			case "projected":
				return successorPack(in[lane].terminal.Target, f), h == 0
			case "residual":
				return successorPack(r.Residual, f), h == 0
			case "energy_coordinate":
				return complex((r.Energy[h]-successorCenter)/successorRadius, 0), true
			case "inverse":
				return complex(r.Inverse[h], 0), true
			case "normalized":
				return successorPack(r.Fit, f), h == 0
			case "model_norm":
				return successorPack(r.Model, f), h == 0
			case "affine_gate":
				j := f*oddGapHeads + h
				if j < pairLayerHidden {
					return complex(w.Gate[j], w.Up[j]/64), true
				}
				return 0, false
			case "ffn":
				return successorPack(w.FittedFFN, f), h == 0
			default:
				return successorPack(w.FittedLayer, f), h == 0
			}
		})
		if err != nil {
			out.gate(false, stage.name+": "+err.Error())
			return
		}
		out.Checks[stage.name] = stats
	}
	energy, actualNorm := out.Checks["energy_coordinate"], out.Checks["normalized"]
	out.gate(out.Checks["gap"].Checked == p.MaxSlots() && out.Checks["gap"].MaxComplex <= 1e-5, "gap")
	out.gate(out.Checks["projected"].MaxComponent <= 5e-4, "projected")
	out.gate(out.Checks["residual"].MaxComplex <= 5e-4, "residual")
	out.gate(energy.Checked == p.MaxSlots() && energy.MinReal > -1 && energy.MaxReal < 1 && energy.MaxComplex <= 5e-4, "energy_coordinate")
	out.gate(out.Checks["inverse"].MaxComplex <= 5e-4, "inverse")
	out.gate(actualNorm.Checked == p.MaxSlots()/oddGapHeads && actualNorm.MaxComplex <= 5e-4 && actualNorm.MaxGuard <= 5e-4, "normalized")
	out.gate(out.Checks["model_norm"].MaxComponent <= 2e-3, "model_norm")
	out.gate(out.Checks["affine_gate"].Checked == 2*pairLayerHidden*terminalAttentionLanes && out.Checks["affine_gate"].MaxComplex <= 5e-4, "affine_gate")
	out.gate(out.Checks["layer"].Checked == p.MaxSlots()/oddGapHeads && out.Checks["layer"].MaxComplex <= 2e-3, "layer")
	decoded := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(output.delta), decoded))
	out.ModelFFN = pairLayerError(decoded, rows, func(r pairLayerRow) [64]float64 { return r.ModelFFN })
	checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(output.final), decoded))
	out.ModelLayer = pairLayerError(decoded, rows, func(r pairLayerRow) [64]float64 { return r.ModelLayer })
	out.gate(out.ModelFFN.Aggregate <= .05 && out.ModelFFN.WorstRow <= .15, "original_model_ffn")
	out.gate(out.ModelLayer.Aggregate <= .05 && out.ModelLayer.WorstRow <= .15, "original_model_layer")
}

func TestBatch174PairLayer(t *testing.T) {
	runPairLayerCampaign(t, "174")
}

func TestBatch177DelayedPairLayer(t *testing.T) {
	runPairLayerCampaign(t, "177")
}

func pairLayerDelayedDot(trace *oddGapTrace, query, previous, current *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	difference, err := trace.SubNew(previous, current)
	if err != nil {
		return nil, err
	}
	dot, err := trace.MulRelinNew(query, difference)
	if err != nil {
		return nil, err
	}
	if err = projectionIngressFold(trace, dot, []int{256, 512, 1024}); err != nil {
		return nil, err
	}
	return dot, trace.Rescale(dot, dot)
}

func runPairLayerCampaign(t *testing.T, batch string) {
	t.Helper()
	prefix := "MOLLU_B" + batch
	mode, receipt := os.Getenv(prefix+"_MODE"), os.Getenv(prefix+"_RECEIPT")
	delayed := batch == "177"
	if mode == "" && receipt == "" {
		t.Skip("requires the pinned Stories260K checkpoint and paired-layer fixture")
	}
	if receipt == "" || (mode != "pilot" && mode != "diagnostic") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("invalid B174 configuration")
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var ingress projectionIngressFixture
	var norm successorFixture
	var fixture pairLayerFixture
	archiveSHA := oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive)
	rosterSHA := oddGapLoad(t, os.Getenv("MOLLU_B154_B132"), &roster)
	ingressSHA := oddGapLoad(t, os.Getenv("MOLLU_B154_FIXTURE"), &ingress)
	normSHA := oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &norm)
	fitSHA := oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &fixture)
	if archiveSHA != complexPanelArchiveSHA || rosterSHA != complexPanelFixtureSHA || ingressSHA != projectionFixtureSHA ||
		normSHA != successorSHA || fitSHA != pairLayerFitSHA || fixture.Norm != normSHA || fixture.Roster != rosterSHA ||
		fixture.Schema != "mollu/batch-174/paired-layer-weights/v1" || !fixture.Plain.Pass || fixture.Checkpoint != pairLayerModelSHA ||
		fixture.GateScale != 5.5 || fixture.ComplexStep != 1.0/64 || len(fixture.Pairs) != terminalAttentionLanes {
		t.Fatal("changed B174 model or fixture binding")
	}
	projectionIngressBind(t, &ingress.Warmup, roster.Warmup, archive.Selected.Radii)
	if fixture.Warmup.Tokens != ingress.Warmup.Tokens || norm.Warmup.Tokens != ingress.Warmup.Tokens {
		t.Fatal("changed warmup tokens")
	}
	for i := range fixture.Pairs {
		projectionIngressBind(t, &ingress.Pairs[i], roster.Population[i], archive.Selected.Radii)
		if fixture.Pairs[i].Tokens != ingress.Pairs[i].Tokens || norm.Pairs[i].Tokens != ingress.Pairs[i].Tokens {
			t.Fatal("unmatched paired tokens")
		}
	}
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), fixture.Weights)
	old := archive.Moduli.Q
	q := append([]uint64{old[featurePanelOffset]}, old[6:12]...)
	q = append(q, old[1:6]...)
	q = append(q, successorSquareQ)
	q = append(q, old[featurePanelOffset+1:oddGapInputLevel+2]...)
	newParams := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		return p
	}
	full, capped := newParams(q), newParams(q[:len(q)-1])
	rmsLevel := pairLayerBase + successorLevel
	if full.MaxLevel() != rmsLevel+8 || full.MaxSlots() != 2*projectionStride*complexPanelWidth || full.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("wrong extended B171 geometry")
	}
	gate := oddGapPolynomial(t, archive, full.MaxSlots())
	gate.Mapping = make(map[int][]int, oddGapHeads)
	for i := range full.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	composed := projectionIngressScale(q[rmsLevel:], rlwe.NewScale(2*q[rmsLevel+1]))
	shared := makeSharedWeightedPlanAt(t, capped, gate, rmsLevel)
	inverse := bignum.NewPolynomial(bignum.Chebyshev, norm.Chebyshev, [2]float64{-1, 1})
	preparation := mvbCPU(t)
	mlp := makePairLayerMLP(t, full, weights, fixture)
	encoder := ckks.NewEncoder(full)
	var gamma [2]*rlwe.Plaintext
	for branch := range gamma {
		coeff := make([]float64, full.MaxSlots())
		for slot := range coeff {
			h, f := pairLayerCoordinates(slot)
			if h == 0 {
				coeff[slot] = (norm.Gamma[f] + float64(1-2*branch)*norm.Gamma[f+complexPanelWidth]) / 2
			}
		}
		gamma[branch] = ckks.NewPlaintext(full, rmsLevel)
		gamma[branch].Scale = rlwe.NewScale(q[rmsLevel])
		checkSignedCKKSError(t, encoder.Encode(coeff, gamma[branch]))
	}
	preparation = mvbCPU(t) - preparation
	getCaps := func(p ckks.Parameters) map[uint64]int {
		caps := maps.Clone(mlp.core.keyLevels)
		for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
			cap, id := successorRotationAt(p, shift, pairLayerBase)
			caps[id] = max(caps[id], cap)
		}
		return caps
	}
	high, low := getCaps(full), getCaps(capped)
	if delayed {
		for _, shift := range []int{256, 512, 1024} {
			id := capped.GaloisElement(shift)
			low[id] = capped.MaxLevel()
		}
	}
	ids := slices.Sorted(maps.Keys(high))
	orders := [][]string{{successorComposed, successorShared}, {successorShared, successorComposed},
		{successorComposed, successorShared}, {successorShared, successorComposed}}
	if mode == "pilot" {
		orders = orders[:1]
	}
	sources := complexPanelSourceHashes(t)
	var runs []pairLayerRun
	var commonKeyTimes []int64
	for draw, order := range orders {
		start := mvbCPU(t)
		issuer := rlwe.NewKeyGenerator(full)
		secret := issuer.GenSecretKeyNew()
		common := make(map[uint64]*rlwe.GaloisKey)
		for _, id := range ids {
			if cap := high[id]; cap == low[id] {
				common[id] = issuer.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
			}
		}
		commonKeyTimes = append(commonKeyTimes, mvbCPU(t)-start)
		var skips [2]*rlwe.Ciphertext
		for _, arm := range order {
			p, gapScale, caps := full, composed, high
			var plan *sharedWeightedPlan
			weighted := arm == successorShared
			computeDot := projectionIngressDot
			if weighted {
				p, gapScale, caps, plan = capped, shared.gapScale, low, &shared
				if delayed {
					computeDot = pairLayerDelayedDot
				}
			}
			runtime.GC()
			start = mvbCPU(t)
			kg := rlwe.NewKeyGenerator(p)
			relin := kg.GenRelinearizationKeyNew(secret)
			keys := make([]*rlwe.GaloisKey, 0, len(ids))
			for _, id := range ids {
				cap, key := caps[id], common[id]
				if key == nil {
					key = kg.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
				}
				if key.LevelQ() != cap || key.LevelP() != 0 || key.GaloisElement != id {
					t.Fatal("wrong B174 key cap")
				}
				keys = append(keys, key)
			}
			keyCPU := mvbCPU(t) - start
			bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
			result := pairLayerRun{Arm: arm, Caps: caps, Relin: relin.LevelQ(), KeyCPU: keyCPU,
				Bank: terminalAttentionWireRecord(t, "layer_bank", bank),
				Keys: []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}}
			for i, key := range keys {
				result.Keys = append(result.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", ids[i]), key))
			}
			enc, encr, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
			trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
			evaluator := polynomial.NewEvaluator(p, trace.Evaluator)
			evaluator.Evaluator.Evaluator = trace
			packet := func(index int, in []projectionIngressRow, n []successorRow, rows []pairLayerRow) (out pairLayerPacket) {
				inputs := successorInputsAt(t, p, enc, encr, in, n, archive.Selected.Radii, gapScale, weighted, skips[index], pairLayerBase)
				skips[index] = inputs[5]
				for i, ct := range inputs {
					out.Inputs = append(out.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", i), ct))
				}
				trace.events = nil
				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				startCPU, startWall := mvbCPU(t), time.Now()
				stages, projection, err := successorEvaluateWithDot(t, p, trace, evaluator, gate, inverse, gamma, inputs, plan, pairLayerBase, computeDot)
				beforeMLP := mvbCPU(t)
				var output pairLayerOutput
				if err == nil {
					output = mlp.execute(t, p, trace, stages["normalized"], stages["residual"])
				}
				endCPU := mvbCPU(t)
				out.CPU, out.Wall = endCPU-startCPU, time.Since(startWall).Nanoseconds()
				out.Projection, out.RMS, out.MLP = projection, beforeMLP-startCPU-projection, endCPU-beforeMLP
				runtime.ReadMemStats(&after)
				out.Alloc = after.TotalAlloc - before.TotalAlloc
				if err != nil {
					out.Failure = err.Error()
					return out
				}
				out.Output = terminalAttentionWireRecord(t, "layer", output.final)
				for i, ct := range inputs {
					out.gate(out.Inputs[i] == terminalAttentionWireRecord(t, out.Inputs[i].Operation, ct), "mutated input")
				}
				pairLayerChecks(t, &out, p, enc, dec, stages, output, in, n, rows, archive.Selected.Radii, gapScale)
				out.Pass = out.Failure == ""
				return out
			}
			result.Warmup = packet(0, []projectionIngressRow{ingress.Warmup}, []successorRow{norm.Warmup}, []pairLayerRow{fixture.Warmup})
			result.Packet = packet(1, ingress.Pairs, norm.Pairs, fixture.Pairs)
			runs = append(runs, result)
			t.Logf("draw=%d arm=%s CPU %.2f ms (MLP %.2f) FFN error %.4f layer error %.4f, warmup=%q packet=%q",
				draw+1, arm, float64(result.Packet.CPU)/1e6, float64(result.Packet.MLP)/1e6,
				result.Packet.ModelFFN.Aggregate, result.Packet.ModelLayer.Aggregate, result.Warmup.Failure, result.Packet.Failure)
		}
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t))
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	w := json.NewEncoder(out)
	w.SetIndent("", "  ")
	checkSignedCKKSError(t, w.Encode(map[string]any{"schema": "mollu/batch-" + batch + "/paired-first-layer/v1", "mode": mode,
		"timing_eligibility": "diagnostic", "q": q, "p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(), "runs": runs,
		"order": orders, "common_key_issuance_cpu_ns": commonKeyTimes, "unchanged_during_execution": unchanged,
		"prepared_plaintext_bytes": mlp.core.preparedCoeffBytes, "public_prepare_cpu_ns": preparation,
		"fixture_sha256": fitSHA, "checkpoint_sha256": fixture.Checkpoint, "weight_blocks_sha256": fixture.Weights,
		"source_sha256": sources, "binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(), "os": runtime.GOOS,
		"arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}))
	checkSignedCKKSError(t, out.Close())
	if !unchanged {
		t.Error("source changed during B174")
	}
	for _, run := range runs {
		if !run.Warmup.Pass || !run.Packet.Pass {
			t.Errorf("B%s accuracy gate failed", batch)
		}
	}
}
