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

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const b183FixtureSHA = "36705c039ff9247edbfdc8091652030d8afa3f1343cbc4bbccc7dcb609738976"
const b183StageSHA = "b86e3d2e9cc65e8d05e9f0a117cb3e435845e80ff67a046bdb51ec50c119e3a7"

type b183Row struct {
	Ingress  projectionIngressRow  `json:"ingress"`
	Terminal terminalAttentionPair `json:"terminal"`
	Norm     successorRow          `json:"norm"`
	Layer    pairLayerRow          `json:"layer"`
}

type b183Fixture struct {
	Schema       string `json:"schema"`
	Checkpoint   string `json:"checkpoint_sha256"`
	WeightBlocks string `json:"weight_blocks_sha256"`
	Cohorts      []struct {
		Name string    `json:"name"`
		Rows []b183Row `json:"rows"`
	} `json:"cohorts"`
}

type b183GapWitness struct {
	Slot      int        `json:"slot"`
	Tokens    [2]int     `json:"tokens"`
	Head      int        `json:"head"`
	Replica   int        `json:"replica"`
	Feature   int        `json:"feature"`
	ExactWord int64      `json:"exact_f40_word"`
	Radius    int        `json:"radius"`
	Actual    [2]float64 `json:"actual_complex"`
	Absolute  float64    `json:"abs_error"`
}

func b183GapMaximum(t *testing.T, encoder *ckks.Encoder, dec *rlwe.Decryptor, gap *rlwe.Ciphertext,
	rows []projectionIngressRow, radii []int, slots int,
) b183GapWitness {
	t.Helper()
	data := make([]complex128, slots)
	checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(gap), data))
	best := b183GapWitness{Absolute: -1}
	for i, got := range data {
		h, f := pairLayerCoordinates(i)
		row := rows[i%terminalAttentionLanes]
		word := row.Gap[h]
		expected := math.Ldexp(float64(word), -40) / float64(radii[h])
		err := cmplx.Abs(got - complex(expected, 0))
		if !storiesFinite(err) {
			t.Fatalf("nonfinite gap at slot %d", i)
		}
		if err > best.Absolute {
			best = b183GapWitness{i, row.Tokens, h, i / (projectionStride * complexPanelWidth), f, word, radii[h],
				[2]float64{real(got), imag(got)}, err}
		}
	}
	return best
}

type b183LayerSample struct {
	b179LayerSample
	Gap b183GapWitness `json:"gap_witness"`
}

type b183Arm struct {
	Name    string                  `json:"name"`
	Bank    terminalAttentionWire   `json:"bank"`
	Keys    []terminalAttentionWire `json:"keys"`
	Caps    map[uint64]int          `json:"rotation_caps"`
	Packets []b183LayerSample       `json:"packets"`
}

type b183Block struct {
	Draw    int               `json:"draw"`
	Arms    []b183Arm         `json:"arms"`
	Parents map[string]string `json:"cap_parent_sha256"`
	Pass    bool              `json:"both_arms_pass"`
}

func TestBatch183B179Holdout(t *testing.T) {
	path := os.Getenv("MOLLU_B183_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B183 fixture, archived B179 parameters and a new receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("unexpected B183 process settings")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B183 receipt must use a fresh path")
	}
	var holdout b183Fixture
	var prior b179Receipt
	var archive oddGapArchive
	var rms successorFixture
	var layer pairLayerFixture
	fixtures := map[string]string{
		"holdout": oddGapLoad(t, os.Getenv("MOLLU_B183_FIXTURE"), &holdout),
		"B179":    oddGapLoad(t, os.Getenv("MOLLU_B179_STAGE_PILOT"), &prior),
		"B089":    oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"B170":    oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &rms),
		"B174":    oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &layer),
	}
	if fixtures["holdout"] != b183FixtureSHA || fixtures["B179"] != b183StageSHA || fixtures["B089"] != complexPanelArchiveSHA ||
		fixtures["B170"] != successorSHA || fixtures["B174"] != pairLayerFitSHA || !prior.Admit || !prior.Complete ||
		len(prior.Q) != 21 || !slices.Equal(prior.P, []uint64{archive.Moduli.P}) ||
		holdout.Schema != "mollu/batch-183/first-block-holdout-fixture/v1" || holdout.Checkpoint != pairLayerModelSHA ||
		holdout.WeightBlocks != layer.Weights || len(holdout.Cohorts) != 3 {
		t.Fatal("changed B183 holdout, first-block reference or parameter archive")
	}
	expected := []string{"holdout_a", "holdout_b", "edges"}
	in := make([]projectionIngressFixture, len(expected))
	norm := make([][]successorRow, len(expected))
	model := make([][]pairLayerRow, len(expected))
	seen := make(map[[2]int]bool)
	for i, cohort := range holdout.Cohorts {
		if cohort.Name != expected[i] || len(cohort.Rows) != 32 {
			t.Fatal("wrong locked cohort")
		}
		for j := range cohort.Rows {
			row := &cohort.Rows[j]
			tokens := row.Ingress.Tokens
			if row.Norm.Tokens != tokens || row.Layer.Tokens != tokens || seen[tokens] {
				t.Fatal("changed or duplicate token pair")
			}
			seen[tokens] = true
			projectionIngressBind(t, &row.Ingress, row.Terminal, archive.Selected.Radii)
			in[i].Pairs = append(in[i].Pairs, row.Ingress)
			norm[i] = append(norm[i], row.Norm)
			model[i] = append(model[i], row.Layer)
		}
		in[i].Warmup = in[i].Pairs[0]
	}
	params := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: prior.P, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		return p
	}
	full, short := params(prior.Q), params(prior.Q[:20])
	gate := oddGapPolynomial(t, archive, full.MaxSlots())
	gate.Mapping = make(map[int][]int)
	for i := range full.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	_, plan := b179ScalePlan(t, short, gate)
	codec := make(map[string]sharedWeightedCodec)
	codecPass := true
	for i, name := range expected {
		result := sharedWeightedCodecCheck(short, plan, archive, in[i])
		codec[name] = result
		codecPass = codecPass && result.Passed
	}
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), layer.Weights)
	mlp := makePairLayerMLP(t, full, weights, layer)
	inverse := bignum.NewPolynomial(bignum.Chebyshev, rms.Chebyshev, [2]float64{-1, 1})
	encoder := ckks.NewEncoder(full)
	var gamma [2]*rlwe.Plaintext
	for branch := range gamma {
		values := make([]float64, full.MaxSlots())
		for slot := range values {
			h, f := pairLayerCoordinates(slot)
			if h == 0 {
				values[slot] = (rms.Gamma[f] + float64(1-2*branch)*rms.Gamma[f+complexPanelWidth]) / 2
			}
		}
		gamma[branch] = ckks.NewPlaintext(full, b179Base)
		gamma[branch].Scale = rlwe.NewScale(full.Q()[b179Base])
		checkSignedCKKSError(t, encoder.Encode(values, gamma[branch]))
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var blocks []b183Block
	complete, qualification := false, "incomplete"
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		writer := json.NewEncoder(f)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(map[string]any{
			"schema": "mollu/batch-183/first-block-holdout/v1", "timing_eligibility": "correctness-only shared lease",
			"q": full.Q(), "p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(),
			"fixture_sha256": fixtures, "codec": codec, "native_complete": complete, "qualification": qualification,
			"blocks": blocks, "checkpoint_sha256": layer.Checkpoint, "weights_sha256": layer.Weights,
			"prepared_plaintext_bytes": mlp.core.preparedCoeffBytes, "source_sha256": sources,
			"binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		}))
		checkSignedCKKSError(t, f.Close())
	})
	for i := range 2 {
		runtime.GC()
		block := b183Block{Draw: i + 1, Parents: make(map[string]string), Pass: true}
		blocks = append(blocks, block)
		current := &blocks[len(blocks)-1]
		b183RunBlock(t, current, full, short, gate, inverse, gamma, mlp, plan, in, norm, model, archive.Selected.Radii, expected)
		if !current.Pass || !codecPass {
			break
		}
	}
	complete = maps.Equal(sources, complexPanelSourceHashes(t))
	controls, candidate, structural := true, codecPass, true
	for _, block := range blocks {
		for _, arm := range block.Arms {
			for _, packet := range arm.Packets {
				structural = structural && len(packet.Checks) == 10 && packet.Failure != "mutated input"
				if arm.Name == "composed" {
					controls = controls && packet.Pass
				} else {
					candidate = candidate && packet.Pass
				}
			}
		}
	}
	switch {
	case !complete || !controls || !structural:
		qualification = "inconclusive"
	case !candidate:
		qualification = "rejected"
	case len(blocks) == 2:
		qualification = "qualified_sampled"
	}
	if qualification != "qualified_sampled" {
		t.Errorf("B183 %s after %d full paired blocks", qualification, len(blocks))
	}
}

func b183RunBlock(t *testing.T, block *b183Block, full, short ckks.Parameters, gate polynomial.PolynomialVector,
	inverse bignum.Polynomial, gamma [2]*rlwe.Plaintext, mlp pairLayerMLP, plan sharedWeightedPlan,
	ingress []projectionIngressFixture, norm [][]successorRow, model [][]pairLayerRow, radii []int, names []string,
) {
	t.Helper()
	caps := maps.Clone(mlp.core.keyLevels)
	for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
		cap, id := successorRotationAt(full, shift, pairLayerBase)
		caps[id] = max(caps[id], cap)
	}
	capped := maps.Clone(caps)
	for _, shift := range b179DotRotations {
		capped[short.GaloisElement(shift)]--
	}
	gen := rlwe.NewKeyGenerator(full)
	secret := gen.GenSecretKeyNew()
	var high, low []*rlwe.GaloisKey
	for _, id := range slices.Sorted(maps.Keys(caps)) {
		cap := caps[id]
		key := gen.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		high = append(high, key)
		if cap != capped[id] {
			prefix := b179RestrictRotation(t, short, key)
			parentWire := terminalAttentionWireRecord(t, "parent", key)
			childWire := terminalAttentionWireRecord(t, "child", prefix)
			block.Parents[childWire.SHA] = parentWire.SHA
			low = append(low, prefix)
		} else {
			low = append(low, key)
		}
	}
	skips := make([]*rlwe.Ciphertext, len(names))
	enc, encr := ckks.NewEncoder(full), rlwe.NewEncryptor(full, secret)
	for i := range skips {
		slots := make([]complex128, full.MaxSlots())
		for slot := range slots {
			_, f := pairLayerCoordinates(slot)
			slots[slot] = successorPack(norm[i][slot%terminalAttentionLanes].Skip, f)
		}
		plain := ckks.NewPlaintext(full, b179Base)
		checkSignedCKKSError(t, enc.Encode(slots, plain))
		var err error
		skips[i], err = encr.EncryptNew(plain)
		checkSignedCKKSError(t, err)
	}
	stockScale := projectionIngressScale(full.Q()[b179Base:], rlwe.NewScale(2*full.Q()[b179Base+1]))
	arms := []struct {
		name         string
		p            ckks.Parameters
		keys         []*rlwe.GaloisKey
		caps         map[uint64]int
		scale, value rlwe.Scale
		valueCap     int
		bytes        int64
	}{
		{"composed", full, high, caps, stockScale, rlwe.NewScale(1 << 33), 13, 1624303966},
		{"early", short, low, capped, plan.gapScale, rlwe.NewScale(1 << 29), 14, 1539366526},
	}
	if block.Draw == 2 {
		slices.Reverse(arms)
	}
	for _, arm := range arms {
		p := arm.p
		relin := rlwe.NewKeyGenerator(p).GenRelinearizationKeyNew(secret)
		bank := rlwe.NewMemEvaluationKeySet(relin, arm.keys...)
		record := b183Arm{Name: arm.name, Caps: arm.caps, Bank: terminalAttentionWireRecord(t, "layer_bank", bank),
			Keys: []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}}
		if record.Bank.Bytes != arm.bytes {
			t.Fatalf("%s bank has unexpected size %d", arm.name, record.Bank.Bytes)
		}
		for _, key := range arm.keys {
			if key.LevelQ() != arm.caps[key.GaloisElement] || key.LevelP() != 0 {
				t.Fatal("wrong full-block key cap")
			}
			record.Keys = append(record.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", key.GaloisElement), key))
		}
		block.Arms = append(block.Arms, record)
		saved := &block.Arms[len(block.Arms)-1]
		enc, dec := ckks.NewEncoder(p), rlwe.NewDecryptor(p, secret)
		ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
		poly := polynomial.NewEvaluator(p, ev.Evaluator)
		poly.Evaluator.Evaluator = ev
		for i, name := range names {
			rows := ingress[i].Pairs
			inputs := append(b179Issue(t, p, secret, rows, radii, arm.scale, arm.value, arm.valueCap), skips[i])
			var sample pairLayerPacket
			for j, ct := range inputs {
				sample.Inputs = append(sample.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", j), ct))
			}
			gap, err := projectionIngressDot(ev, inputs[0], inputs[1], inputs[2])
			checkSignedCKKSError(t, err)
			var projected *rlwe.Ciphertext
			if arm.name == "early" {
				projected, _ = b179WeightedProjection(t, p, ev, plan, gap, inputs)
			} else {
				values, err := projectionIngressValues(ev, inputs[3], inputs[4])
				checkSignedCKKSError(t, err)
				projected, err = successorComposedProjection(p, ev, poly, gate, gap, values, b179Base)
				checkSignedCKKSError(t, err)
			}
			stages, out := b179ContinueLayer(t, p, ev, poly, inverse, gamma, mlp, gap, projected, inputs[5])
			for j, ct := range inputs {
				sample.gate(sample.Inputs[j] == terminalAttentionWireRecord(t, sample.Inputs[j].Operation, ct), "mutated input")
			}
			pairLayerChecks(t, &sample, p, enc, dec, stages, out, rows, norm[i], model[i], radii, arm.scale)
			witness := b183GapMaximum(t, enc, dec, gap, rows, radii, p.MaxSlots())
			if s, ok := sample.Checks["gap"]; ok && witness.Absolute != s.MaxComplex {
				t.Fatal("all-slot maximum and witness disagree")
			}
			sample.Pass = sample.Failure == ""
			block.Pass = block.Pass && sample.Pass
			saved.Packets = append(saved.Packets, b183LayerSample{b179LayerSample{
				Name: name, Inputs: sample.Inputs, Reply: terminalAttentionWireRecord(t, "layer_q0", out.final),
				Checks: sample.Checks, ModelFFN: sample.ModelFFN, ModelLayer: sample.ModelLayer,
				Pass: sample.Pass, Failure: sample.Failure,
			}, witness})
			t.Logf("block %d %s %s gap %.9g at %v h%d, fitted layer %.9g, first gate %q",
				block.Draw, arm.name, name, witness.Absolute, witness.Tokens, witness.Head,
				sample.Checks["layer"].MaxComplex, sample.Failure)
		}
	}
}
