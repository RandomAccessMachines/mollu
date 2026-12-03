//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

// Resume the actual B177 residual/RMS computation from a checked degree-one
// Q12 projection. The operations and thresholds are those of
// successorEvaluateWithDot and pairLayerChecks.
func b179ContinueLayer(t *testing.T, p ckks.Parameters, trace *oddGapTrace, eval *polynomial.Evaluator,
	inverse bignum.Polynomial, weights [2]*rlwe.Plaintext, mlp pairLayerMLP, gap, projected, skip *rlwe.Ciphertext,
) (map[string]*rlwe.Ciphertext, pairLayerOutput) {
	t.Helper()
	check := func(ct *rlwe.Ciphertext, err error) *rlwe.Ciphertext {
		t.Helper()
		checkSignedCKKSError(t, err)
		return ct
	}
	residual := check(trace.AddNew(projected, skip))
	conjugate := check(trace.ConjugateNew(residual))
	energy := check(trace.MulRelinNew(residual, conjugate))
	checkSignedCKKSError(t, trace.Rescale(energy, energy))
	checkSignedCKKSError(t, projectionIngressFold(trace, energy, []int{256, 512, 1024, 2048, 4096}))
	energy.Scale = energy.Scale.Mul(rlwe.NewScale(64 * successorRadius))
	checkSignedCKKSError(t, trace.Add(energy, (successorEpsilon-successorCenter)/successorRadius, energy))
	inv := check(eval.Evaluate(energy, inverse, rlwe.NewScale(p.Q()[pairLayerBase+1])))
	multiplied := check(trace.MulNew(residual, weights[0]))
	other := check(trace.MulNew(conjugate, weights[1]))
	checkSignedCKKSError(t, trace.Add(multiplied, other, multiplied))
	checkSignedCKKSError(t, trace.Rescale(multiplied, multiplied))
	normalized := check(trace.MulRelinNew(multiplied, inv))
	checkSignedCKKSError(t, trace.Rescale(normalized, normalized))
	return map[string]*rlwe.Ciphertext{"gap": gap, "projected": projected, "residual": residual,
		"energy_coordinate": energy, "inverse": inv, "normalized": normalized}, mlp.execute(t, p, trace, normalized, residual)
}

type b179LayerSample struct {
	Name       string                    `json:"name"`
	Inputs     []terminalAttentionWire   `json:"inputs"`
	Reply      terminalAttentionWire     `json:"reply"`
	Checks     map[string]successorStage `json:"checks"`
	ModelFFN   pairLayerModelError       `json:"ffn_vs_model"`
	ModelLayer pairLayerModelError       `json:"layer_vs_model"`
	Pass       bool                      `json:"pass"`
	Failure    string                    `json:"first_failed_gate,omitempty"`
}

type b179LayerArm struct {
	Name    string                  `json:"name"`
	Keys    []terminalAttentionWire `json:"keys"`
	Caps    map[uint64]int          `json:"rotation_caps"`
	Bank    terminalAttentionWire   `json:"bank"`
	Packets []b179LayerSample       `json:"packets"`
}

func TestBatch179EarlyDotFullLayer(t *testing.T) {
	path := os.Getenv("MOLLU_B179_FULL_RECEIPT")
	if path == "" {
		t.Skip("requires a passing B179 stage pilot and the pinned B177 first-layer fixtures")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("unexpected B179 full-block process settings")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B179 full-block receipt must use a fresh path")
	}
	var prior b179Receipt
	stageHash := oddGapLoad(t, os.Getenv("MOLLU_B179_STAGE_PILOT"), &prior)
	var archive oddGapArchive
	var ingress projectionIngressFixture
	var roster terminalAttentionFixture
	var norm successorFixture
	var layer pairLayerFixture
	fixtures := map[string]string{
		"B089": oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"B132": oddGapLoad(t, os.Getenv("MOLLU_B154_B132"), &roster),
		"B154": oddGapLoad(t, os.Getenv("MOLLU_B154_FIXTURE"), &ingress),
		"B170": oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &norm),
		"B174": oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &layer),
	}
	if prior.Schema != "mollu/batch-179/early-dot-scale/v1" || !prior.Complete || !prior.Admit || len(prior.Packets) != 2 ||
		prior.Sources["stories_early_dot_scale_test.go"] != complexPanelFileHash(t, "stories_early_dot_scale_test.go") ||
		prior.Fixture["B177"] != b179B177SHA || len(prior.Q) != 21 || !slices.Equal(prior.P, []uint64{archive.Moduli.P}) ||
		fixtures["B089"] != complexPanelArchiveSHA || fixtures["B132"] != complexPanelFixtureSHA || fixtures["B154"] != projectionFixtureSHA ||
		fixtures["B170"] != successorSHA || fixtures["B174"] != pairLayerFitSHA || layer.Checkpoint != pairLayerModelSHA ||
		layer.Norm != fixtures["B170"] || layer.Roster != fixtures["B132"] || !layer.Plain.Pass {
		t.Fatal("missing qualified B179 pilot or changed B177 fixture")
	}
	projectionIngressBind(t, &ingress.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range ingress.Pairs {
		projectionIngressBind(t, &ingress.Pairs[i], roster.Population[i], archive.Selected.Radii)
		if ingress.Pairs[i].Tokens != norm.Pairs[i].Tokens || ingress.Pairs[i].Tokens != layer.Pairs[i].Tokens {
			t.Fatal("changed first-block token pairs")
		}
	}
	newParams := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: prior.P, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		return p
	}
	full, short := newParams(prior.Q), newParams(prior.Q[:20])
	gate := oddGapPolynomial(t, archive, full.MaxSlots())
	gate.Mapping = make(map[int][]int, oddGapHeads)
	for i := range full.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	_, plan := b179ScalePlan(t, short, gate)
	inverse := bignum.NewPolynomial(bignum.Chebyshev, norm.Chebyshev, [2]float64{-1, 1})
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), layer.Weights)
	mlp := makePairLayerMLP(t, full, weights, layer)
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
		gamma[branch] = ckks.NewPlaintext(full, b179Base)
		gamma[branch].Scale = rlwe.NewScale(full.Q()[b179Base])
		checkSignedCKKSError(t, encoder.Encode(coeff, gamma[branch]))
	}
	var runs []b179LayerArm
	parents := make(map[string]string)
	accepted := false
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	sources := complexPanelSourceHashes(t)
	t.Cleanup(func() {
		output, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		writer := json.NewEncoder(output)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(map[string]any{
			"schema": "mollu/batch-179/early-dot-first-layer/v1", "timing_eligibility": "correctness-only shared lease",
			"stage_pilot_sha256": stageHash, "fixture_sha256": fixtures, "checkpoint_sha256": layer.Checkpoint,
			"weight_blocks_sha256": layer.Weights, "prepared_plaintext_bytes": mlp.core.preparedCoeffBytes,
			"q": full.Q(), "p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(),
			"source_sha256": sources, "binary_sha256": complexPanelFileHash(t, exe),
			"go": runtime.Version(), "arch": runtime.GOARCH, "os": runtime.GOOS,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"runs": runs, "cap_parent_sha256": parents, "admit": accepted,
		}))
		checkSignedCKKSError(t, output.Close())
	})
	caps := maps.Clone(mlp.core.keyLevels)
	for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
		cap, id := successorRotationAt(full, shift, pairLayerBase)
		caps[id] = max(caps[id], cap)
	}
	capped := maps.Clone(caps)
	for _, shift := range b179DotRotations {
		id := short.GaloisElement(shift)
		if capped[id] != short.MaxLevel() {
			t.Fatal("changed maximum dot-key consumer")
		}
		capped[id]--
	}
	issuer := rlwe.NewKeyGenerator(full)
	secret := issuer.GenSecretKeyNew()
	high, low := []*rlwe.GaloisKey{}, []*rlwe.GaloisKey{}
	for _, id := range slices.Sorted(maps.Keys(caps)) {
		cap := caps[id]
		obj := issuer.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		high = append(high, obj)
		if caps[id] != capped[id] {
			prefix := b179RestrictRotation(t, short, obj)
			child := terminalAttentionWireRecord(t, "prefix", prefix)
			parent := terminalAttentionWireRecord(t, "parent", obj)
			parents[child.SHA] = parent.SHA
			low = append(low, prefix)
		} else {
			low = append(low, obj)
		}
	}
	skips := make([]*rlwe.Ciphertext, 2)
	composedScale := projectionIngressScale(full.Q()[b179Base:], rlwe.NewScale(2*full.Q()[b179Base+1]))
	for _, arm := range []struct {
		name         string
		p            ckks.Parameters
		keys         []*rlwe.GaloisKey
		caps         map[uint64]int
		scale, value rlwe.Scale
		valueCap     int
		bankBytes    int64
	}{
		{"composed", full, high, caps, composedScale, rlwe.NewScale(1 << 33), 13, 1624303966},
		{"early", short, low, capped, plan.gapScale, rlwe.NewScale(1 << 29), 14, prior.CompleteForecast},
	} {
		relin := rlwe.NewKeyGenerator(arm.p).GenRelinearizationKeyNew(secret)
		bank := rlwe.NewMemEvaluationKeySet(relin, arm.keys...)
		wire := terminalAttentionWireRecord(t, "layer_bank", bank)
		runs = append(runs, b179LayerArm{Name: arm.name, Caps: arm.caps, Bank: wire,
			Keys: []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}})
		record := &runs[len(runs)-1]
		for _, key := range arm.keys {
			if key.LevelQ() != arm.caps[key.GaloisElement] || key.LevelP() != 0 {
				t.Fatal("full-block key cap or basis differs")
			}
			record.Keys = append(record.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", key.GaloisElement), key))
		}
		if wire.Bytes != arm.bankBytes {
			t.Fatalf("full %s bank %d differs from charged %d", arm.name, wire.Bytes, arm.bankBytes)
		}
		p := arm.p
		enc, dec, encr := ckks.NewEncoder(p), rlwe.NewDecryptor(p, secret), rlwe.NewEncryptor(p, secret)
		ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
		stockEval := polynomial.NewEvaluator(p, ev.Evaluator)
		stockEval.Evaluator.Evaluator = ev
		for i, rows := range [][]projectionIngressRow{{ingress.Warmup}, ingress.Pairs} {
			normRows := [][]successorRow{{norm.Warmup}, norm.Pairs}[i]
			layerRows := [][]pairLayerRow{{layer.Warmup}, layer.Pairs}[i]
			if skips[i] == nil {
				plain := ckks.NewPlaintext(p, b179Base)
				slots := make([]complex128, p.MaxSlots())
				for slot := range slots {
					_, f := pairLayerCoordinates(slot)
					slots[slot] = successorPack(normRows[slot%terminalAttentionLanes%len(rows)].Skip, f)
				}
				checkSignedCKKSError(t, enc.Encode(slots, plain))
				skips[i], err = encr.EncryptNew(plain)
				checkSignedCKKSError(t, err)
			}
			input := b179Issue(t, p, secret, rows, archive.Selected.Radii, arm.scale, arm.value, arm.valueCap)
			input = append(input, skips[i])
			var sample pairLayerPacket
			for j, ct := range input {
				sample.Inputs = append(sample.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", j), ct))
			}
			gap, err := projectionIngressDot(ev, input[0], input[1], input[2])
			checkSignedCKKSError(t, err)
			var projected *rlwe.Ciphertext
			if arm.name == "composed" {
				values, err := projectionIngressValues(ev, input[3], input[4])
				checkSignedCKKSError(t, err)
				projected, err = successorComposedProjection(p, ev, stockEval, gate, gap, values, b179Base)
				checkSignedCKKSError(t, err)
			} else {
				projected, _ = b179WeightedProjection(t, p, ev, plan, gap, input)
			}
			stages, out := b179ContinueLayer(t, p, ev, stockEval, inverse, gamma, mlp, gap, projected, input[5])
			for j, ct := range input {
				sample.gate(sample.Inputs[j] == terminalAttentionWireRecord(t, sample.Inputs[j].Operation, ct), "mutated input")
			}
			pairLayerChecks(t, &sample, p, enc, dec, stages, out, rows, normRows, layerRows, archive.Selected.Radii, arm.scale)
			sample.Pass = sample.Failure == ""
			name := []string{"warmup", "packet"}[i]
			record.Packets = append(record.Packets, b179LayerSample{
				Name: name, Inputs: sample.Inputs, Reply: terminalAttentionWireRecord(t, "layer_q0", out.final),
				Checks: sample.Checks, ModelFFN: sample.ModelFFN, ModelLayer: sample.ModelLayer, Pass: sample.Pass, Failure: sample.Failure,
			})
			t.Logf("%s %s gap %.9g projection %.9g layer %.9g, failed gate %q",
				arm.name, name, sample.Checks["gap"].MaxComplex, sample.Checks["projected"].MaxComponent,
				sample.Checks["layer"].MaxComplex, sample.Failure)
		}
	}
	accepted = maps.Equal(sources, complexPanelSourceHashes(t))
	for i, sample := range runs[0].Packets {
		other := runs[1].Packets[i]
		accepted = accepted && sample.Pass && other.Pass && sample.Inputs[5] == other.Inputs[5]
	}
	if !accepted {
		t.Error("B179 full correctness observation missed a gate")
	}
}
