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
)

const b189FixtureSHA = "8584bf7bbc3bcec381a048d1f16d32f7dc721975cac9eb12d405512bf4e3fdcb"

type b189Fixture struct {
	Schema  string `json:"schema"`
	Cohorts []struct {
		Name string `json:"name"`
		Rows []struct {
			Ingress  projectionIngressRow  `json:"ingress"`
			Terminal terminalAttentionPair `json:"terminal"`
		} `json:"rows"`
	} `json:"cohorts"`
}

type b189Dot struct {
	Steps          []dotRoundingStage
	Terms          [][]complex128
	Decoded        []complex128
	ReplayResidual float64
	Worst          int
}

type b189Arm struct {
	Name    string                  `json:"name"`
	Bank    terminalAttentionWire   `json:"bank"`
	DotCaps []int                   `json:"dot_caps"`
	Relin   terminalAttentionWire   `json:"relinearization"`
	Keys    []terminalAttentionWire `json:"galois_keys"`
}

type b189ArmPacket struct {
	Steps          []dotRoundingStage    `json:"dot_steps"`
	ReplayResidual float64               `json:"observed_replay_residual"`
	Projection     successorStage        `json:"projection"`
	Output         terminalAttentionWire `json:"projected_wire"`
	Worst          b183GapWitness        `json:"worst_gap"`
	Probe          b183GapWitness        `json:"common_probe"`
	Contributions  map[string][2]float64 `json:"common_probe_propagated_contributions"`
	Failures       []string              `json:"failed_gates"`
}

type b189Packet struct {
	Name    string                             `json:"name"`
	Inputs  map[string][]terminalAttentionWire `json:"inputs"`
	Product map[string]terminalAttentionWire   `json:"products"`
	Arms    map[string]b189ArmPacket           `json:"arms"`
	Probe   int                                `json:"common_probe_slot"`
	Stable  bool                               `json:"unchanged_inputs_and_products"`
}

type b189Block struct {
	Draw    int                `json:"draw"`
	Order   []string           `json:"order"`
	Keys    []b179Rotation     `json:"key_inventory"`
	Arms    map[string]b189Arm `json:"banks"`
	Packets []b189Packet       `json:"packets"`
	Pass    bool               `json:"passes_admission"`
}

func b189Fold(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, dec *rlwe.Decryptor, eval *ckks.Evaluator,
	input *rlwe.Ciphertext, rows []projectionIngressRow, radii []int, gapScale rlwe.Scale, rescaleAfter int,
) (*rlwe.Ciphertext, b189Dot) {
	t.Helper()
	ct := input.CopyNew()
	coeff := make([]int64, p.MaxSlots())
	denom := make([]int, len(coeff))
	for i := range coeff {
		row := rows[i%terminalAttentionLanes]
		h, f := pairLayerCoordinates(i)
		j := f % 8
		coeff[i] = row.Query[h][j] * (row.Previous[h][j] - row.Current[h][j])
		denom[i] = radii[h]
	}
	level, scale := p.MaxLevel(), gapScale.Mul(rlwe.NewScale(p.Q()[p.MaxLevel()]))
	var r b189Dot
	var previous []complex128
	record := func(name string, shift int) {
		stats, err := successorCheck(p, encoder, dec, ct, level, scale, func(i int) (complex128, bool) {
			return complex(math.Ldexp(float64(coeff[i]), -40)/float64(denom[i]), 0), true
		})
		checkSignedCKKSError(t, err)
		got := make([]complex128, len(coeff))
		checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(ct), got))
		// Advance each already injected residual by the same public fold.
		if shift != 0 {
			for i, term := range r.Terms {
				next := make([]complex128, len(term))
				for j := range term {
					next[j] = term[j] + term[(j+shift)%len(term)]
				}
				r.Terms[i] = next
			}
		}
		local := make([]complex128, len(got))
		var largest float64
		for i, value := range got {
			want := complex(math.Ldexp(float64(coeff[i]), -40)/float64(denom[i]), 0)
			if previous != nil {
				want = previous[i]
				if shift != 0 {
					want += previous[(i+shift)%len(previous)]
				}
			}
			local[i] = value - want
			largest = max(largest, cmplx.Abs(local[i]))
		}
		r.Terms = append(r.Terms, local)
		r.Steps = append(r.Steps, dotRoundingStage{Name: name, Stats: stats, Local: largest})
		previous = got
	}
	record("mul_relin", 0)
	round := func() {
		checkSignedCKKSError(t, eval.Rescale(ct, ct))
		level, scale = level-1, gapScale
		record("rescale", 0)
	}
	for i, shift := range b179DotRotations {
		if i == rescaleAfter {
			round()
		}
		next := make([]int64, len(coeff))
		for j := range next {
			next[j] = coeff[j] + coeff[(j+shift)%len(coeff)]
		}
		coeff = next
		rot, err := eval.RotateNew(ct, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Add(ct, rot, ct))
		record(fmt.Sprintf("fold_%d", shift), shift)
	}
	if rescaleAfter == len(b179DotRotations) {
		round()
	}
	r.Decoded = previous
	largest := -1.0
	for i := range coeff {
		h, _ := pairLayerCoordinates(i)
		row := rows[i%terminalAttentionLanes]
		if coeff[i] != row.Gap[h] {
			t.Fatal("wrong exact folded reference")
		}
		var sum complex128
		for _, term := range r.Terms {
			sum += term[i]
		}
		observed := r.Decoded[i] - complex(math.Ldexp(float64(coeff[i]), -40)/float64(denom[i]), 0)
		r.ReplayResidual = max(r.ReplayResidual, cmplx.Abs(observed-sum))
		if d := cmplx.Abs(observed); d > largest {
			largest, r.Worst = d, i
		}
	}
	if r.ReplayResidual > 1e-12 || largest != r.Steps[len(r.Steps)-1].Stats.MaxComplex {
		t.Fatal("local propagation or maximum witness disagrees")
	}
	return ct, r
}

func (r b189Dot) witness(slot int, rows []projectionIngressRow, radii []int) b183GapWitness {
	h, f := pairLayerCoordinates(slot)
	row := rows[slot%terminalAttentionLanes]
	z := r.Decoded[slot]
	want := math.Ldexp(float64(row.Gap[h]), -40) / float64(radii[h])
	return b183GapWitness{
		Slot: slot, Tokens: row.Tokens, Head: h, Feature: f, Replica: slot / 8192, ExactWord: row.Gap[h],
		Radius: radii[h], Actual: [2]float64{real(z), imag(z)}, Absolute: cmplx.Abs(z - complex(want, 0)),
	}
}

func (r b189Dot) contributions(slot int) map[string][2]float64 {
	out := make(map[string][2]float64)
	for i, s := range r.Steps {
		z := r.Terms[i][slot]
		out[s.Name] = [2]float64{real(z), imag(z)}
	}
	return out
}

func TestBatch189MixedFold(t *testing.T) {
	path := os.Getenv("MOLLU_B189_RECEIPT")
	if path == "" {
		t.Skip("requires the fixed B189/B177 fixtures and a new artifact")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("changed frozen process settings")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B189 requires a fresh receipt path")
	}
	var old struct {
		Q []uint64 `json:"q"`
		P []uint64 `json:"p"`
	}
	var fixture b189Fixture
	var archive oddGapArchive
	bindings := map[string]string{
		"B089": oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"B177": oddGapLoad(t, os.Getenv("MOLLU_B189_B177"), &old),
		"B189": oddGapLoad(t, os.Getenv("MOLLU_B189_FIXTURE"), &fixture),
	}
	if bindings["B089"] != complexPanelArchiveSHA || bindings["B177"] != b179B177SHA ||
		bindings["B189"] != b189FixtureSHA || len(old.Q) != 21 || !slices.Equal(old.P, []uint64{archive.Moduli.P}) ||
		fixture.Schema != "mollu/batch-189/mixed-dot-fixture/v1" || len(fixture.Cohorts) != 2 {
		t.Fatal("changed B189 fixture bindings")
	}
	expected := []string{"archived_edge", "fresh_projection"}
	var inputs []projectionIngressFixture
	for i, cohort := range fixture.Cohorts {
		if cohort.Name != expected[i] || len(cohort.Rows) != 32 {
			t.Fatal("changed B189 packet shape")
		}
		var rows []projectionIngressRow
		for _, row := range cohort.Rows {
			projectionIngressBind(t, &row.Ingress, row.Terminal, archive.Selected.Radii)
			rows = append(rows, row.Ingress)
		}
		inputs = append(inputs, projectionIngressFixture{Warmup: rows[0], Pairs: rows})
	}
	params := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: old.P, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		return p
	}
	full, short := params(old.Q), params(old.Q[:20])
	gate := oddGapPolynomial(t, archive, full.MaxSlots())
	gate.Mapping = make(map[int][]int, oddGapHeads)
	for i := range full.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	plan := makeSharedWeightedPlanAt(t, short, gate, b179Base)
	codec, codecPass := make(map[string]sharedWeightedCodec), true
	for i, p := range inputs {
		c := sharedWeightedCodecCheck(short, plan, archive, p)
		codec[expected[i]] = c
		codecPass = codecPass && storiesFinite(c.PacketError) && c.PacketError <= 5e-5 &&
			storiesFinite(c.PacketModel) && c.PacketModel <= 5e-4
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var blocks []b189Block
	decision, complete := "incomplete", false
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		out := json.NewEncoder(f)
		out.SetIndent("", "  ")
		checkSignedCKKSError(t, out.Encode(map[string]any{
			"schema": "mollu/batch-189/mixed-fold/v1", "timing_eligibility": "correctness-only shared lease",
			"q": full.Q(), "p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(), "weighted_lift": sharedWeightedScaleRaise,
			"weighted_value_scale_log2": 33, "fixtures_sha256": bindings, "source_sha256": sources,
			"binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"codec": codec, "distinct_codec_pass": codecPass, "blocks": blocks, "decision": decision, "complete": complete,
		}))
		checkSignedCKKSError(t, f.Close())
	})
	for draw := 1; draw <= 2; draw++ {
		runtime.GC()
		blocks = append(blocks, b189Block{Draw: draw, Pass: codecPass, Arms: make(map[string]b189Arm)})
		block := &blocks[len(blocks)-1]
		b189RunBlock(t, block, full, short, gate, plan, archive.Selected.Radii, inputs, expected)
		if !block.Pass {
			break
		}
	}
	complete = maps.Equal(sources, complexPanelSourceHashes(t))
	controls, mixed := complete, codecPass
	for _, block := range blocks {
		for _, p := range block.Packets {
			controls = controls && p.Stable && len(p.Arms["composed"].Failures) == 0 && len(p.Arms["late"].Failures) == 0
			mixed = mixed && len(p.Arms["mixed"].Failures) == 0
		}
	}
	switch {
	case !controls:
		decision = "inconclusive"
	case !mixed:
		decision = "rejected"
	case len(blocks) == 2:
		decision = "qualified_sampled_projection"
	}
	if decision != "qualified_sampled_projection" {
		t.Errorf("B189 %s after %d paired blocks", decision, len(blocks))
	}
}

func b189RunBlock(t *testing.T, block *b189Block, full, short ckks.Parameters, gate polynomial.PolynomialVector,
	plan sharedWeightedPlan, radii []int, fixtures []projectionIngressFixture, names []string,
) {
	t.Helper()
	issuer := rlwe.NewKeyGenerator(full)
	secret := issuer.GenSecretKeyNew()
	fullRelin := issuer.GenRelinearizationKeyNew(secret)
	shortRelin := rlwe.NewKeyGenerator(short).GenRelinearizationKeyNew(secret)
	var high, low, heads []*rlwe.GaloisKey
	var highWire, lowWire, headWire []terminalAttentionWire
	for _, shift := range append(slices.Clone(b179DotRotations), b179HeadRotations...) {
		cap := b179Base
		if slices.Contains(b179DotRotations, shift) {
			cap = short.MaxLevel()
		}
		parent := issuer.GenGaloisKeyNew(full.GaloisElement(shift), secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		pw := terminalAttentionWireRecord(t, fmt.Sprintf("rotation_%d_q%d", shift, cap), parent)
		block.Keys = append(block.Keys, b179Rotation{shift, parent.GaloisElement, parent.LevelQ(), parent.LevelP(), pw, ""})
		if cap == b179Base {
			heads, headWire = append(heads, parent), append(headWire, pw)
		} else {
			child := b179RestrictRotation(t, short, parent)
			cw := terminalAttentionWireRecord(t, fmt.Sprintf("rotation_%d_q%d", shift, child.LevelQ()), child)
			block.Keys = append(block.Keys, b179Rotation{shift, child.GaloisElement, child.LevelQ(), child.LevelP(), cw, pw.SHA})
			high, low = append(high, parent), append(low, child)
			highWire, lowWire = append(highWire, pw), append(lowWire, cw)
		}
	}
	middle := []*rlwe.GaloisKey{high[0], low[1], low[2]}
	middleWire := []terminalAttentionWire{highWire[0], lowWire[1], lowWire[2]}
	type job struct {
		p         ckks.Parameters
		r         *rlwe.RelinearizationKey
		g         []*rlwe.GaloisKey
		wires     []terminalAttentionWire
		after     int
		wantBytes int64
		bank      *rlwe.MemEvaluationKeySet
	}
	jobs := map[string]job{
		"composed": {full, fullRelin, high, highWire, 0, 1189127494, nil},
		"early":    {short, shortRelin, low, lowWire, 0, 1104190054, nil},
		"mixed":    {short, shortRelin, middle, middleWire, 1, 1125162262, nil},
		"late":     {short, shortRelin, high, highWire, 3, 1167106678, nil},
	}
	block.Order = []string{"composed", "early", "mixed", "late"}
	if block.Draw == 2 {
		slices.Reverse(block.Order)
	}
	for _, name := range block.Order {
		profile := jobs[name]
		profile.bank = rlwe.NewMemEvaluationKeySet(profile.r, append(slices.Clone(profile.g), heads...)...)
		jobs[name] = profile
		bank := terminalAttentionWireRecord(t, "projection_bank", profile.bank)
		if bank.Bytes != profile.wantBytes {
			t.Fatalf("%s unexpected bank size %d", name, bank.Bytes)
		}
		caps := make([]int, len(profile.g))
		for i, g := range profile.g {
			caps[i] = g.LevelQ()
			if g.LevelP() != 0 {
				t.Fatal("unexpected rotation P basis")
			}
		}
		block.Arms[name] = b189Arm{Name: name, Bank: bank, DotCaps: caps,
			Relin: terminalAttentionWireRecord(t, "relinearization", profile.r),
			Keys:  append(slices.Clone(profile.wires), headWire...)}
	}
	composedScale := projectionIngressScale(full.Q()[b179Base:], rlwe.NewScale(2*full.Q()[b179Base+1]))
	for i, f := range fixtures {
		rows := f.Pairs
		composedInput := b179Issue(t, full, secret, rows, radii, composedScale, rlwe.NewScale(1<<33), b179Base+1)
		weightedInput := b179Issue(t, short, secret, rows, radii, plan.gapScale, rlwe.NewScale(1<<33), b179Base+2)
		wire := func(input []*rlwe.Ciphertext) (out []terminalAttentionWire) {
			for j, ct := range input {
				out = append(out, terminalAttentionWireRecord(t, b179Names[j], ct))
			}
			return
		}
		composedProduct := b179MultiplyDot(t, ckks.NewEvaluator(full, jobs["composed"].bank), composedInput)
		weightedProduct := b179MultiplyDot(t, ckks.NewEvaluator(short, jobs["late"].bank), weightedInput)
		result := b189Packet{
			Name: names[i], Inputs: map[string][]terminalAttentionWire{"composed": wire(composedInput), "weighted": wire(weightedInput)},
			Product: map[string]terminalAttentionWire{"composed": terminalAttentionWireRecord(t, "product", composedProduct),
				"weighted": terminalAttentionWireRecord(t, "product", weightedProduct)},
			Arms: make(map[string]b189ArmPacket),
		}
		dots := make(map[string]b189Dot)
		for _, name := range block.Order {
			job := jobs[name]
			p := job.p
			gapScale, input, product := plan.gapScale, weightedInput, weightedProduct
			if name == "composed" {
				gapScale, input, product = composedScale, composedInput, composedProduct
			}
			ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, job.bank)}
			enc, dec := ckks.NewEncoder(p), rlwe.NewDecryptor(p, secret)
			gap, dot := b189Fold(t, p, enc, dec, ev.Evaluator, product, rows, radii, gapScale, job.after)
			dots[name] = dot
			poly := polynomial.NewEvaluator(p, ev.Evaluator)
			poly.Evaluator.Evaluator = ev
			var projected *rlwe.Ciphertext
			var err error
			if name == "composed" {
				values, e := projectionIngressValues(ev, input[3], input[4])
				checkSignedCKKSError(t, e)
				projected, err = successorComposedProjection(p, ev, poly, gate, gap, values, b179Base)
			} else {
				values, e := sharedWeightedValues(ev, input[3], input[4], b179Base)
				checkSignedCKKSError(t, e)
				projected, err = sharedWeightedTail(ev, poly, p, plan, gap, values, nil)
			}
			checkSignedCKKSError(t, err)
			stats, err := successorCheck(p, enc, dec, projected, b179Base, p.DefaultScale(), func(slot int) (complex128, bool) {
				h, f := pairLayerCoordinates(slot)
				return successorPack(rows[slot%terminalAttentionLanes].terminal.Target, f), h == 0
			})
			checkSignedCKKSError(t, err)
			if stats.Checked != 2048 || dot.Steps[len(dot.Steps)-1].Stats.Checked != p.MaxSlots() {
				t.Fatal("wrong checked slots or metadata")
			}
			worst := dot.witness(dot.Worst, rows, radii)
			record := b189ArmPacket{Steps: dot.Steps, ReplayResidual: dot.ReplayResidual, Projection: stats,
				Output: terminalAttentionWireRecord(t, "projected_q12", projected), Worst: worst, Failures: []string{}}
			if worst.Absolute > 1e-5 {
				record.Failures = append(record.Failures, "gap")
			}
			if stats.MaxComponent > 5e-4 {
				record.Failures = append(record.Failures, "projection")
			}
			block.Pass = block.Pass && (name == "early" || len(record.Failures) == 0)
			result.Arms[name] = record
			t.Logf("B189 draw=%d packet=%s arm=%s gap=%.9g projection=%.9g gates=%v",
				block.Draw, result.Name, name, worst.Absolute, stats.MaxComponent, record.Failures)
		}
		result.Probe = dots["mixed"].Worst
		if result.Name == "archived_edge" {
			result.Probe = 1911
		}
		for name, dot := range dots {
			record := result.Arms[name]
			record.Probe = dot.witness(result.Probe, rows, radii)
			record.Contributions = dot.contributions(result.Probe)
			result.Arms[name] = record
		}
		result.Stable = slices.Equal(result.Inputs["composed"], wire(composedInput)) &&
			slices.Equal(result.Inputs["weighted"], wire(weightedInput)) &&
			result.Product["composed"] == terminalAttentionWireRecord(t, "product", composedProduct) &&
			result.Product["weighted"] == terminalAttentionWireRecord(t, "product", weightedProduct)
		block.Pass = block.Pass && result.Stable
		block.Packets = append(block.Packets, result)
	}
}
