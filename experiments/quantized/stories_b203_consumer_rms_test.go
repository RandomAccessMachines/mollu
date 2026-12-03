//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const b203FixtureSHA = "06a0c584fce911b54dd3e1970d247ba437414e9b854933c5d1252ac46d14ce33"
const b203FitSHA = "0aeac40353bec6a840d428ea005104276dc51022b7f8a0327d52a3b70a21ba05"

type b203Factors struct {
	Kappa      float64          `json:"kappa"`
	Sign       int              `json:"sign"`
	Quadratics [8][4][2]float64 `json:"quadratics"`
}

type b203Fixture struct {
	Schema     string               `json:"schema"`
	Fit        string               `json:"b202_sha256"`
	Checkpoint string               `json:"checkpoint_sha256"`
	Weights    string               `json:"weights_sha256"`
	Factors    b203Factors          `json:"factors"`
	Warmup     b183Row              `json:"warmup"`
	Packets    map[string][]b183Row `json:"packets"`
}

type b203Plan struct {
	compact          bool
	residualLevel    int
	energyScale      rlwe.Scale
	retag, inverse   rlwe.Scale
	shift, add       [4]*rlwe.Plaintext
	gamma            [2]*rlwe.Plaintext
	gammaReference   [64]float64
	gammaDecoded     [2][]complex128
	gammaBounds      [2][2]float64
	preparationBytes uint64
}

func b203Decode(t *testing.T, encoder *ckks.Encoder, pt *rlwe.Plaintext, slots int) []complex128 {
	t.Helper()
	out := make([]complex128, slots)
	checkSignedCKKSError(t, encoder.Decode(pt, out))
	for i, v := range out {
		if !storiesFinite(real(v)) || !storiesFinite(imag(v)) {
			t.Fatalf("B203 nonfinite decode at slot %d", i)
		}
	}
	return out
}

func b203Prepare(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, gamma [64]float64,
	factors b203Factors, compact bool,
) b203Plan {
	t.Helper()
	plan := b203Plan{compact: compact, residualLevel: 12, gammaReference: gamma}
	if compact {
		plan.residualLevel--
	}
	r := plan.residualLevel
	q := p.Q()
	plan.energyScale = p.DefaultScale().Mul(p.DefaultScale()).Div(rlwe.NewScale(q[r])).Mul(rlwe.NewScale(64 * successorRadius))
	plan.inverse = rlwe.NewScale(q[7])
	encode := func(values []float64, level int, scale rlwe.Scale) *rlwe.Plaintext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, enc.Encode(values, pt))
		plan.preparationBytes += uint64(p.N() * (level + 1) * 8)
		return pt
	}
	if compact {
		if r != 11 || factors.Sign != 1 || !storiesFinite(factors.Kappa) || factors.Kappa <= 0 {
			t.Fatal("B203 unexpected factored profile")
		}
		plan.retag = plan.energyScale.Div(rlwe.NewScale(factors.Kappa))
		left := plan.retag.Mul(plan.retag).Div(rlwe.NewScale(q[10]))
		middle := left.Mul(left).Div(rlwe.NewScale(q[9]))
		plan.inverse = middle.Mul(middle).Div(rlwe.NewScale(q[8]))
		for j := range plan.shift {
			s, b := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
			for i := range s {
				h, _ := pairLayerCoordinates(i)
				s[i], b[i] = -factors.Quadratics[h][j][0], factors.Quadratics[h][j][1]
			}
			plan.shift[j] = encode(s, 10, plan.retag)
			plan.add[j] = encode(b, 9, left)
		}
	}
	gs := rlwe.NewScale(q[r]).Mul(rlwe.NewScale(q[7])).Div(plan.inverse)
	highPrecision := ckks.NewEncoder(p, 128)
	for branch := range plan.gamma {
		v := make([]float64, p.MaxSlots())
		for i := range v {
			h, f := pairLayerCoordinates(i)
			if h == 0 {
				v[i] = (gamma[f] + float64(1-2*branch)*gamma[f+32]) / 2
			}
		}
		plan.gamma[branch] = encode(v, r, gs)
		plan.gammaDecoded[branch] = b203Decode(t, highPrecision, plan.gamma[branch], p.MaxSlots())
		for i, value := range plan.gammaDecoded[branch] {
			h, _ := pairLayerCoordinates(i)
			e := cmplx.Abs(value - complex(v[i], 0))
			if h == 0 {
				plan.gammaBounds[branch][0] = max(plan.gammaBounds[branch][0], e)
			} else {
				plan.gammaBounds[branch][1] = max(plan.gammaBounds[branch][1], e)
			}
		}
	}
	return plan
}

func b203Prefix(t *testing.T, p ckks.Parameters, ev *oddGapTrace, eval *polynomial.Evaluator,
	plan b203Plan, gain polynomial.PolynomialVector, inverse bignum.Polynomial, in []*rlwe.Ciphertext,
) map[string]*rlwe.Ciphertext {
	t.Helper()
	gap, err := projectionIngressDot(ev, in[0], in[1], in[2])
	checkSignedCKKSError(t, err)
	values, err := projectionIngressValues(ev, in[3], in[4])
	checkSignedCKKSError(t, err)
	out, err := successorComposedProjection(p, ev, eval, gain, gap, values, plan.residualLevel)
	checkSignedCKKSError(t, err)
	res, err := ev.AddNew(out, in[5])
	checkSignedCKKSError(t, err)
	adj, err := ev.ConjugateNew(res)
	checkSignedCKKSError(t, err)
	energy, err := ev.MulRelinNew(res, adj)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(energy, energy))
	checkSignedCKKSError(t, projectionIngressFold(ev, energy, []int{256, 512, 1024, 2048, 4096}))
	energy.Scale = energy.Scale.Mul(rlwe.NewScale(64 * successorRadius))
	checkSignedCKKSError(t, ev.Add(energy, (successorEpsilon-successorCenter)/successorRadius, energy))
	var inv *rlwe.Ciphertext
	if plan.compact {
		x := energy.CopyNew()
		x.Scale = plan.retag
		multiply := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
			v, err := ev.MulRelinNew(a, b)
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, ev.Rescale(v, v))
			return v
		}
		var quad [4]*rlwe.Ciphertext
		for i := range quad {
			part, err := ev.AddNew(x, plan.shift[i])
			checkSignedCKKSError(t, err)
			quad[i] = multiply(part, part)
			checkSignedCKKSError(t, ev.Add(quad[i], plan.add[i], quad[i]))
		}
		a, b := multiply(quad[0], quad[1]), multiply(quad[2], quad[3])
		inv = multiply(a, b)
	} else {
		inv, err = eval.Evaluate(energy, inverse, plan.inverse)
		checkSignedCKKSError(t, err)
	}
	checkSignedCKKSError(t, projectionIngressMeta(p, inv, 7, plan.inverse))
	left, err := ev.MulNew(res, plan.gamma[0])
	checkSignedCKKSError(t, err)
	right, err := ev.MulNew(adj, plan.gamma[1])
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(left, right, left))
	checkSignedCKKSError(t, ev.Rescale(left, left))
	norm, err := ev.MulRelinNew(left, inv)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(norm, norm))
	return map[string]*rlwe.Ciphertext{
		"gap": gap, "projected": out, "residual": res, "adjoint": adj,
		"energy_coordinate": energy, "inverse": inv, "gamma": left, "normalized": norm,
	}
}

func b203MLP(t *testing.T, p ckks.Parameters, ev *oddGapTrace, m pairLayerMLP, r int,
	normalized, residual *rlwe.Ciphertext,
) pairLayerOutput {
	t.Helper()
	if r == 12 {
		return m.execute(t, p, ev, normalized, residual)
	}
	// Only the residual's input cap changes. W1/W3, SwiGLU and W2 consume
	// the same levels as B177. The final addition still uses the Q0 view.
	checkSignedCKKSError(t, projectionIngressMeta(p, normalized, pairLayerBase, p.DefaultScale()))
	checkSignedCKKSError(t, projectionIngressMeta(p, residual, r, p.DefaultScale()))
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

type b203Packet struct {
	Name       string                    `json:"name"`
	Inputs     []terminalAttentionWire   `json:"inputs"`
	Output     terminalAttentionWire     `json:"output"`
	Checks     map[string]successorStage `json:"checks"`
	ModelFFN   pairLayerModelError       `json:"ffn_vs_model"`
	ModelLayer pairLayerModelError       `json:"layer_vs_model"`
	Leakage    map[string]float64        `json:"leakage"`
	Failure    string                    `json:"failure,omitempty"`
}

func b203Checks(t *testing.T, p ckks.Parameters, plan b203Plan, enc *ckks.Encoder, dec *rlwe.Decryptor,
	row *b203Packet, ct map[string]*rlwe.Ciphertext, rows []b183Row, radii []int, gapScale rlwe.Scale,
) bool {
	t.Helper()
	row.Failure = ""
	check := func(ok bool, name string) {
		if !ok && row.Failure == "" {
			row.Failure = name
		}
	}
	row.Checks = make(map[string]successorStage)
	scale := p.DefaultScale()
	r := plan.residualLevel
	gammaScale := scale.Mul(plan.gamma[0].Scale).Div(rlwe.NewScale(p.Q()[r]))
	for _, stage := range []struct {
		name  string
		level int
		scale rlwe.Scale
	}{
		{"gap", p.MaxLevel() - 1, gapScale}, {"projected", r, scale}, {"residual", r, scale},
		{"energy_coordinate", r - 1, plan.energyScale}, {"inverse", 7, plan.inverse}, {"gamma", r - 1, gammaScale},
		{"normalized", 6, scale}, {"model_norm", 6, scale}, {"affine_gate", 5, scale}, {"ffn", 0, scale}, {"layer", 0, scale},
	} {
		stats, err := successorCheck(p, enc, dec, ct[stage.name], stage.level, stage.scale, func(i int) (complex128, bool) {
			row := rows[i%32%len(rows)]
			h, f := pairLayerCoordinates(i)
			switch stage.name {
			case "gap":
				return complex(math.Ldexp(float64(row.Ingress.Gap[h]), -40)/float64(radii[h]), 0), true
			case "projected":
				return successorPack(row.Ingress.terminal.Target, f), h == 0
			case "residual":
				return successorPack(row.Norm.Residual, f), h == 0
			case "energy_coordinate":
				return complex((row.Norm.Energy[h]-successorCenter)/successorRadius, 0), true
			case "inverse":
				return complex(row.Norm.Inverse[h], 0), !plan.compact || h == 0
			case "gamma":
				return complex(row.Norm.Residual[f]*plan.gammaReference[f],
					row.Norm.Residual[f+32]*plan.gammaReference[f+32]), h == 0
			case "normalized":
				return successorPack(row.Norm.Fit, f), h == 0
			case "model_norm":
				return successorPack(row.Norm.Model, f), h == 0
			case "affine_gate":
				j := f*8 + h
				if j < pairLayerHidden {
					return complex(row.Layer.Gate[j], row.Layer.Up[j]/64), true
				}
				return 0, false
			case "ffn":
				return successorPack(row.Layer.FittedFFN, f), h == 0
			default:
				return successorPack(row.Layer.FittedLayer, f), h == 0
			}
		})
		if err != nil {
			check(false, stage.name+": "+err.Error())
			return false
		}
		row.Checks[stage.name] = stats
	}
	s := row.Checks
	check(s["gap"].Checked == p.MaxSlots() && s["gap"].MaxComplex <= 1e-5, "gap")
	check(s["projected"].MaxComponent <= 5e-4 && s["residual"].MaxComplex <= 5e-4, "projection or residual")
	energy := s["energy_coordinate"]
	check(energy.Checked == p.MaxSlots() && energy.MinReal > -1 && energy.MaxReal < 1 && energy.MaxComplex <= 5e-4, "energy_coordinate")
	want := p.MaxSlots()
	if plan.compact {
		want /= 8
	}
	check(s["inverse"].Checked == want && s["inverse"].MaxComplex <= 5e-4 && s["inverse"].MaxGuard <= 8, "inverse")
	check(s["normalized"].Checked == p.MaxSlots()/8 && s["normalized"].MaxGuard <= 5e-4 &&
		s["normalized"].MaxComplex <= 5e-4 && s["model_norm"].MaxComponent <= 2e-3, "normalized")
	check(s["affine_gate"].Checked == 2*pairLayerHidden*32 && s["affine_gate"].MaxComplex <= 5e-4, "affine_gate")
	check(s["layer"].Checked == p.MaxSlots()/8 && s["layer"].MaxComplex <= 2e-3, "layer")

	decode := func(name string) []complex128 { return b203Decode(t, enc, dec.DecryptNew(ct[name]), p.MaxSlots()) }
	res, other, inverse := decode("residual"), decode("adjoint"), decode("inverse")
	weighted, normalized := decode("gamma"), decode("normalized")
	row.Leakage = make(map[string]float64)
	for i, value := range weighted {
		h, _ := pairLayerCoordinates(i)
		if h == 0 {
			continue
		}
		pos, neg := plan.gammaDecoded[0][i]*res[i], plan.gammaDecoded[1][i]*other[i]
		for key, mag := range map[string]float64{
			"inverse_inactive_error_to_p15":                 cmplx.Abs(inverse[i] - complex(rows[i%32%len(rows)].Norm.Inverse[h], 0)),
			"ideal_gamma_leakage_bound":                     cmplx.Abs(pos) + cmplx.Abs(neg),
			"observed_post_gamma_guard":                     cmplx.Abs(value),
			"local_gamma_rounding_and_native_error":         cmplx.Abs(value - (pos + neg)),
			"local_normalization_rounding_and_native_error": cmplx.Abs(normalized[i] - value*inverse[i]),
		} {
			row.Leakage[key] = max(row.Leakage[key], mag)
		}
	}
	check(row.Leakage["observed_post_gamma_guard"] <= 5e-4, "gamma_guard")
	model := make([]pairLayerRow, len(rows))
	for i := range model {
		model[i] = rows[i].Layer
	}
	row.ModelFFN = pairLayerError(decode("ffn"), model, func(r pairLayerRow) [64]float64 { return r.ModelFFN })
	row.ModelLayer = pairLayerError(decode("layer"), model, func(r pairLayerRow) [64]float64 { return r.ModelLayer })
	check(row.ModelFFN.Aggregate <= .05 && row.ModelFFN.WorstRow <= .15, "original_model_ffn")
	check(row.ModelLayer.Aggregate <= .05 && row.ModelLayer.WorstRow <= .15, "original_model_layer")
	return true
}

type b203Arm struct {
	Name          string                  `json:"name"`
	Q             []uint64                `json:"q"`
	Caps          map[uint64]int          `json:"caps"`
	Bank          terminalAttentionWire   `json:"bank"`
	Keys          []terminalAttentionWire `json:"keys"`
	Prepared      uint64                  `json:"prepared_coefficient_bytes"`
	GammaLogScale float64                 `json:"gamma_log_scale"`
	GammaBounds   [2][2]float64           `json:"gamma_codec_bounds"`
	Packets       []b203Packet            `json:"packets"`
}

func TestBatch203ConsumerRMS(t *testing.T) {
	path := os.Getenv("MOLLU_B203_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen model, factors and new receipt")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B203 receipt must use a fresh path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B203 process configuration")
	}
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
	if bindings["fixture"] != b203FixtureSHA || bindings["attention"] != complexPanelArchiveSHA ||
		bindings["rms"] != successorSHA || bindings["layer"] != pairLayerFitSHA || fixture.Fit != b203FitSHA ||
		fixture.Schema != "mollu/batch-203/consumer-rms-fixture/v1" || fixture.Checkpoint != pairLayerModelSHA ||
		fixture.Weights != layer.Weights || len(fixture.Packets["fresh"]) != 32 || len(fixture.Packets["holdout_b"]) != 32 {
		t.Fatal("B203 archive binding")
	}
	packets := [][]b183Row{{fixture.Warmup}, fixture.Packets["holdout_b"], fixture.Packets["fresh"]}
	names := []string{"warmup", "holdout_b", "fresh"}
	seen := make(map[[2]int]bool)
	for _, packet := range packets {
		for i := range packet {
			row := &packet[i]
			tokens := row.Ingress.Tokens
			if seen[tokens] || row.Norm.Tokens != tokens || row.Layer.Tokens != tokens {
				t.Fatal("B203 packet lineage")
			}
			seen[tokens] = true
			projectionIngressBind(t, &row.Ingress, row.Terminal, archive.Selected.Radii)
		}
	}
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), layer.Weights)
	old := archive.Moduli.Q
	q := append([]uint64{old[featurePanelOffset]}, old[6:12]...)
	q = append(q, old[1:6]...)
	q = append(q, successorSquareQ)
	q = append(q, old[featurePanelOffset+1:oddGapInputLevel+2]...)
	if len(q) != 21 || q[11] != 17181442049 {
		t.Fatal("B203 prime removal index")
	}
	basis := [][]uint64{q, append(slices.Clone(q[:11]), q[12:]...)}
	parameters := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		return p
	}
	full := parameters(basis[0])
	secret := rlwe.NewKeyGenerator(full).GenSecretKeyNew()
	coefficients, _ := phaseSecret(t, full.RingQ().AtLevel(0), secret)
	sameSecret := false
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var run []b203Arm
	status := "incomplete"
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.NewEncoder(f).Encode(map[string]any{
			"schema": "mollu/batch-203/consumer-rms/v1", "status": status, "runs": run, "binding_sha256": bindings,
			"source_sha256": sources, "binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(),
			"os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
			"gomemlimit": os.Getenv("GOMEMLIMIT"), "log_n": full.LogN(), "P": full.P(),
			"secret_lineage": map[string]any{"draws": 1, "policy": "center full Q0 and reencode in compact QP",
				"all_common_qp_limbs_verified": sameSecret},
			"scope": "one full-ring correctness draw, no performance comparison",
		}))
		checkSignedCKKSError(t, f.Close())
	})
	shared := make(map[uint64]*rlwe.GaloisKey)
	for i, name := range []string{"composed_p15", "compact_p8"} {
		runtime.GC()
		p := parameters(basis[i])
		compact := i == 1
		sk := secret
		if compact {
			sk = packedRaiseKey(p, coefficients)
			for k, limb := range sk.Value.Q.Coeffs {
				original := k
				if k >= 11 {
					original++
				}
				if p.Q()[k] != q[original] || !slices.Equal(limb, secret.Value.Q.Coeffs[original]) {
					t.Fatal("B203 wrong secret-limb restriction")
				}
			}
			for k, limb := range sk.Value.P.Coeffs {
				if p.P()[k] != full.P()[k] || !slices.Equal(limb, secret.Value.P.Coeffs[k]) {
					t.Fatal("B203 wrong P secret limb")
				}
			}
			sameSecret = true
		}
		enc, encryptor, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
		plan := b203Prepare(t, p, enc, rms.Gamma, fixture.Factors, compact)
		mlp := makePairLayerMLP(t, p, weights, layer)
		kg := rlwe.NewKeyGenerator(p)
		caps := maps.Clone(mlp.core.keyLevels)
		base := plan.residualLevel - 6
		for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
			cap, id := successorRotationAt(p, shift, base)
			caps[id] = max(caps[id], cap)
		}
		ids := slices.Sorted(maps.Keys(caps))
		keys := make([]*rlwe.GaloisKey, len(ids))
		relin := kg.GenRelinearizationKeyNew(sk)
		arm := b203Arm{Name: name, Q: p.Q(), Caps: caps, Prepared: plan.preparationBytes + mlp.core.preparedCoeffBytes,
			GammaLogScale: plan.gamma[0].Scale.Log2(), GammaBounds: plan.gammaBounds,
			Keys: []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}}
		for j, id := range ids {
			cap := caps[id]
			key := shared[id]
			if key == nil || key.LevelQ() != cap {
				key = kg.GenGaloisKeyNew(id, sk, rlwe.EvaluationKeyParameters{LevelQ: &cap})
			}
			if cap <= 10 && !compact {
				shared[id] = key
			}
			if key.LevelQ() != cap || key.LevelP() != 0 || key.GaloisElement != id {
				t.Fatal("B203 invalid published cap")
			}
			keys[j] = key
			arm.Keys = append(arm.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", id), key))
		}
		bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
		arm.Bank = terminalAttentionWireRecord(t, "layer_bank", bank)
		run = append(run, arm)
		active := &run[len(run)-1]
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
		for j, rows := range packets {
			active.Packets = append(active.Packets, b203Packet{Name: names[j], Failure: "incomplete native packet"})
			packet := &active.Packets[len(active.Packets)-1]
			ingress, norm := make([]projectionIngressRow, len(rows)), make([]successorRow, len(rows))
			for k, row := range rows {
				ingress[k], norm[k] = row.Ingress, row.Norm
			}
			in := successorInputsAt(t, p, enc, encryptor, ingress, norm, archive.Selected.Radii, gapScale, false, nil, base)
			for k, ct := range in {
				packet.Inputs = append(packet.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", k), ct))
			}
			state := b203Prefix(t, p, ev, eval, plan, gate, inverse, in)
			if !compact && j == 0 {
				ref, _, err := successorEvaluateAt(t, p, ev, eval, gate, inverse, plan.gamma, in, nil, base)
				checkSignedCKKSError(t, err)
				for k, ct := range ref {
					if terminalAttentionWireRecord(t, k, ct) != terminalAttentionWireRecord(t, k, state[k]) {
						t.Fatalf("B203 wrapper changed the original composed %s ciphertext", k)
					}
				}
			}
			out := b203MLP(t, p, ev, mlp, plan.residualLevel, state["normalized"], state["residual"])
			state["model_norm"], state["affine_gate"], state["ffn"], state["layer"] = state["normalized"], out.affine, out.delta, out.final
			structural := b203Checks(t, p, plan, enc, dec, packet, state, rows, archive.Selected.Radii, gapScale)
			packet.Output = terminalAttentionWireRecord(t, "layer", out.final)
			for k, ct := range in {
				if packet.Inputs[k] != terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", k), ct) {
					t.Fatal("B203 mutated input")
				}
			}
			if !structural {
				break
			}
		}
	}
	status = "qualified_sampled"
	for i, arm := range run {
		for _, packet := range arm.Packets {
			if packet.Failure != "" {
				if i == 0 || status == "inconclusive_control_failure" {
					status = "inconclusive_control_failure"
				} else {
					status = "rejected_candidate"
				}
			}
		}
	}
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("B203 changed executing source")
	}
	if status != "qualified_sampled" {
		t.Errorf("B203 %s", status)
	}
}
