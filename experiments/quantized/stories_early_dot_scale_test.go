//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	commonpoly "github.com/tuneinsight/lattigo/v6/circuits/common/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	b179Base          = pairLayerBase + successorLevel
	b179Lift          = uint64(16)
	b179ValueTransfer = uint64(16)
	b179B177SHA       = "1e45a03910c10b75b62ff6af6232b341e7314e829ace4a73c6e14bb41eba3f5e"
)

var b179DotRotations = []int{256, 512, 1024}
var b179HeadRotations = []int{32, 64, 128}
var b179Names = []string{"query", "previous_key", "current_key", "previous_value", "current_value"}

func b179ScalePlan(t *testing.T, p ckks.Parameters, gate polynomial.PolynomialVector) (stock, transferred sharedWeightedPlan) {
	t.Helper()
	stock = makeSharedWeightedPlanAt(t, p, gate, b179Base)
	transferred = stock
	ratio := new(big.Float).SetPrec(256).SetInt64(2)
	ratio.Sqrt(ratio).Sqrt(ratio)
	move := rlwe.NewScale(b179ValueTransfer)
	transferred.gapScale = stock.gapScale.Mul(rlwe.NewScale(ratio))
	transferred.scale = stock.scale.Mul(move)
	transferred.t32Scale = transferred.scale
	transferred.lowScale = stock.lowScale.Mul(move)
	transferred.pairs[0].scale = stock.pairs[0].scale.Mul(move)
	// S16 grows by 16 while the lower value scale widens both targets by 16.
	// Therefore the Q14 targets for Lhi and H stay at their original values.
	if math.Abs(transferred.gapScale.Log2()-33.500171502738155) > 1e-12 ||
		!transferred.scale.Mul(rlwe.NewScale(b179Lift*b179Lift)).InDelta(rlwe.NewScale(p.Q()[b179Base+2]), 100) {
		t.Fatal("unexpected frozen gap or giant scale")
	}
	return
}

func b179Issue(t *testing.T, p ckks.Parameters, secret *rlwe.SecretKey, rows []projectionIngressRow,
	radii []int, gapScale, valueScale rlwe.Scale, valueCap int,
) []*rlwe.Ciphertext {
	t.Helper()
	encoder, issuer := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret)
	var qkv [3][]float64
	var uv [2][]complex128
	for i := range qkv {
		qkv[i] = make([]float64, p.MaxSlots())
	}
	for i := range uv {
		uv[i] = make([]complex128, p.MaxSlots())
	}
	for i := range p.MaxSlots() {
		row := rows[i%terminalAttentionLanes%len(rows)]
		h, f := pairLayerCoordinates(i)
		qkv[0][i] = math.Ldexp(float64(row.Query[h][f%8]), -20) / float64(radii[h])
		qkv[1][i] = math.Ldexp(float64(row.Previous[h][f%8]), -20)
		qkv[2][i] = math.Ldexp(float64(row.Current[h][f%8]), -20)
		for k, x := range [2][attentionFeatures]int64{row.terminal.U[h], row.terminal.V[h]} {
			uv[k][i] = complex(math.Ldexp(float64(x[f]), -13), math.Ldexp(float64(x[f+complexPanelWidth]), -13))
		}
	}
	ready := func(values any, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := issuer.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, projectionIngressMeta(p, ct, level, scale))
		return ct
	}
	keyScale := rlwe.NewScale(p.Q()[p.MaxLevel()])
	return []*rlwe.Ciphertext{
		ready(qkv[0], p.MaxLevel(), gapScale), ready(qkv[1], p.MaxLevel(), keyScale), ready(qkv[2], p.MaxLevel(), keyScale),
		ready(uv[0], valueCap, valueScale), ready(uv[1], valueCap, valueScale),
	}
}

// One-P singleton restriction, from the indexing of the B017 deployment
// helper. These vectors own their backing arrays, including the P limb.
func b179RestrictRotation(t *testing.T, p ckks.Parameters, parent *rlwe.GaloisKey) *rlwe.GaloisKey {
	t.Helper()
	level := p.MaxLevel() - 1
	child := rlwe.NewGaloisKey(p, rlwe.EvaluationKeyParameters{LevelQ: &level})
	child.GaloisElement, child.NthRoot = parent.GaloisElement, parent.NthRoot
	if p.PCount() != 1 || parent.LevelQ() != level+1 || parent.LevelP() != 0 ||
		child.LevelQ() != level || child.LevelP() != 0 || len(parent.Value) != level+2 || len(child.Value) != level+1 {
		t.Fatal("incompatible rotation restriction")
	}
	for i, row := range child.Value {
		if len(row) != 1 || len(parent.Value[i]) != 1 {
			t.Fatal("rotation cap requires singleton native rows")
		}
		for j := range row[0] {
			dst, src := row[0][j], parent.Value[i][0][j]
			dst.CopyLvl(level, 0, src)
			for q := range dst.Q.Coeffs {
				if !slices.Equal(dst.Q.Coeffs[q], src.Q.Coeffs[q]) {
					t.Fatal("native Q prefix lost a coefficient")
				}
			}
			if !slices.Equal(dst.P.Coeffs[0], src.P.Coeffs[0]) || &dst.P.Coeffs[0][0] == &src.P.Coeffs[0][0] ||
				&dst.Q.Coeffs[0][0] == &src.Q.Coeffs[0][0] {
				t.Fatal("native restriction retained backing storage or changed P")
			}
		}
	}
	return child
}

func b179MultiplyDot(t *testing.T, eval *ckks.Evaluator, input []*rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	diff, err := eval.SubNew(input[1], input[2])
	checkSignedCKKSError(t, err)
	dot, err := eval.MulRelinNew(input[0], diff)
	checkSignedCKKSError(t, err)
	return dot
}

func b179FoldDot(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, dec *rlwe.Decryptor, eval *ckks.Evaluator,
	start *rlwe.Ciphertext, rows []projectionIngressRow, radii []int, gapScale rlwe.Scale, late bool,
) (*rlwe.Ciphertext, []dotRoundingStage) {
	t.Helper()
	ct := start.CopyNew()
	partial := make([]int64, p.MaxSlots())
	for i := range partial {
		row := rows[i%terminalAttentionLanes%len(rows)]
		h, f := pairLayerCoordinates(i)
		u := f % 8
		partial[i] = row.Query[h][u] * (row.Previous[h][u] - row.Current[h][u])
	}
	var stages []dotRoundingStage
	var previous []complex128
	level, scale := p.MaxLevel(), gapScale.Mul(rlwe.NewScale(p.Q()[p.MaxLevel()]))
	record := func(name string, shift int) {
		stats, err := successorCheck(p, encoder, dec, ct, level, scale, func(i int) (complex128, bool) {
			h, _ := pairLayerCoordinates(i)
			return complex(math.Ldexp(float64(partial[i]), -40)/float64(radii[h]), 0), true
		})
		checkSignedCKKSError(t, err)
		decoded := make([]complex128, p.MaxSlots())
		checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(ct), decoded))
		var local float64
		if previous != nil {
			for i, got := range decoded {
				want := previous[i]
				if shift != 0 {
					want += previous[(i+shift)%len(previous)]
				}
				v := cmplx.Abs(got - want)
				if !storiesFinite(v) {
					t.Fatal("nonfinite fold residual")
				}
				local = max(local, v)
			}
		}
		stages = append(stages, dotRoundingStage{Name: name, Stats: stats, Local: local})
		previous = decoded
	}
	record("mul_relin", 0)
	rescale := func() {
		checkSignedCKKSError(t, eval.Rescale(ct, ct))
		level, scale = level-1, gapScale
		record("rescale", 0)
	}
	if !late {
		rescale()
	}
	for _, shift := range b179DotRotations {
		next := make([]int64, len(partial))
		for i := range next {
			next[i] = partial[i] + partial[(i+shift)%len(partial)]
		}
		partial = next
		rotation, err := eval.RotateNew(ct, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Add(ct, rotation, ct))
		record(fmt.Sprintf("fold_%d", shift), shift)
	}
	if late {
		rescale()
	}
	for i, v := range partial {
		h, _ := pairLayerCoordinates(i)
		if v != rows[i%terminalAttentionLanes%len(rows)].Gap[h] {
			t.Fatalf("partial dot reference disagrees with exact F40 target at slot %d", i)
		}
	}
	return ct, stages
}

func b179WeightedProjection(t *testing.T, p ckks.Parameters, trace *oddGapTrace, plan sharedWeightedPlan,
	gap *rlwe.Ciphertext, in []*rlwe.Ciphertext,
) (*rlwe.Ciphertext, []weightedProjectionStage) {
	t.Helper()
	level := plan.base
	valueScale := rlwe.NewScale(1 << 29)
	check := func(ct *rlwe.Ciphertext, err error) *rlwe.Ciphertext {
		t.Helper()
		checkSignedCKKSError(t, err)
		return ct
	}
	values, err := sharedWeightedValues(trace, in[3], in[4], level)
	checkSignedCKKSError(t, err)
	move := rlwe.NewScale(b179ValueTransfer)
	values.mean = check(trace.MulNew(values.mean, b179ValueTransfer))
	values.mean.Scale = values.mean.Scale.Mul(move)
	var stages []weightedProjectionStage
	record := func(name string, ct *rlwe.Ciphertext, wantLevel int, wantScale rlwe.Scale) {
		t.Helper()
		if err := projectionIngressMeta(p, ct, wantLevel, wantScale); err != nil {
			t.Fatalf("%s: %v (got L%d scale %.12f, want L%d scale %.12f)", name, err,
				ct.Level(), ct.Scale.Log2(), wantLevel, wantScale.Log2())
		}
		stages = append(stages, weightedProjectionStage{name, ct, wantLevel, wantScale})
	}
	record("difference", values.difference, level+2, valueScale)
	record("restored_mean", values.mean, level, p.DefaultScale())
	checkSignedCKKSError(t, projectionIngressMeta(p, gap, level+6, plan.gapScale))
	ev := polynomial.NewEvaluator(p, trace.Evaluator)
	ev.Evaluator.Evaluator = trace
	basis := commonpoly.NewPowerBasis(gap, bignum.Chebyshev)
	for _, n := range []int{16, 7, 5} {
		checkSignedCKKSError(t, basis.GenPower(n, false, trace))
	}
	if len(basis.Value) != 8 {
		t.Fatal("weighted basis changed")
	}
	t16 := basis.Value[16]
	record("t16", t16, level+2, plan.scale)
	raised := check(trace.MulNew(t16, b179Lift))
	raised.Scale = raised.Scale.Mul(rlwe.NewScale(b179Lift))
	t32 := check(trace.MulRelinNew(raised, raised))
	checkSignedCKKSError(t, trace.Add(t32, t32, t32))
	checkSignedCKKSError(t, trace.Add(t32, -1, t32))
	checkSignedCKKSError(t, trace.Rescale(t32, t32))
	record("t32", t32, level+1, plan.scale)

	baby := func(i int) *rlwe.Ciphertext {
		return check(sharedWeightedPairEval(trace, ev, basis, plan.pairs[i], plan.q3, level+3))
	}
	high := baby(2)
	checkSignedCKKSError(t, trace.Relinearize(high, high))
	record("high", high, level+2, plan.pairs[2].scale)
	weightedHigh := check(trace.MulRelinNew(high, values.difference))
	checkSignedCKKSError(t, trace.Rescale(weightedHigh, weightedHigh))
	mergeScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[level+1]))
	record("weighted_high", weightedHigh, level+1, mergeScale.Div(t32.Scale))

	left, right := baby(0), baby(1)
	checkSignedCKKSError(t, trace.Relinearize(right, right))
	low := check(trace.MulNew(t16, right))
	join := func(a, b *rlwe.Ciphertext, wantLevel int, wantScale rlwe.Scale) {
		t.Helper()
		if a.Level() != wantLevel || b.Level() != wantLevel || a.Degree() != 2 || b.Degree() != 2 ||
			!a.Scale.InDelta(wantScale, 100) || !b.Scale.InDelta(wantScale, 100) {
			t.Fatal("weighted merge metadata differs")
		}
		a.Scale, b.Scale = wantScale, wantScale
		checkSignedCKKSError(t, trace.Add(a, b, a))
	}
	join(low, left, level+2, plan.pairs[0].scale)
	checkSignedCKKSError(t, trace.Rescale(low, low))
	checkSignedCKKSError(t, trace.Relinearize(low, low))
	record("low", low, level+1, plan.lowScale)
	weightedLow := check(trace.MulNew(low, values.difference))
	top := check(trace.MulNew(t32, weightedHigh))
	join(weightedLow, top, level+1, mergeScale)
	checkSignedCKKSError(t, trace.Relinearize(weightedLow, weightedLow))
	checkSignedCKKSError(t, trace.Rescale(weightedLow, weightedLow))
	checkSignedCKKSError(t, trace.Add(weightedLow, values.mean, weightedLow))
	checkSignedCKKSError(t, projectionIngressFold(trace, weightedLow, b179HeadRotations))
	checkSignedCKKSError(t, projectionIngressMeta(p, weightedLow, level, p.DefaultScale()))
	return weightedLow, stages
}

func b179BranchChecks(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, dec *rlwe.Decryptor, plan sharedWeightedPlan,
	rows []projectionIngressRow, radii []int, checkpoints []weightedProjectionStage,
) map[string]successorStage {
	t.Helper()
	coefficients := func(poly polynomial.PolynomialVector) [][]float64 {
		out := make([][]float64, len(poly.Value))
		for h, p := range poly.Value {
			out[h] = make([]float64, len(p.Coeffs))
			for j, c := range p.Coeffs {
				if c != nil {
					out[h][j], _ = c[0].Float64()
				}
			}
		}
		return out
	}
	l, h := coefficients(plan.low), coefficients(plan.high)
	results := make(map[string]successorStage)
	for _, stage := range checkpoints {
		stats, err := successorCheck(p, enc, dec, stage.ct, stage.level, stage.scale, func(i int) (complex128, bool) {
			row := &rows[i%terminalAttentionLanes%len(rows)]
			head, f := pairLayerCoordinates(i)
			x := math.Ldexp(float64(row.Gap[head]), -40) / float64(radii[head])
			d := sharedWeightedDifference(row, head, f)
			u, v := row.terminal.U[head], row.terminal.V[head]
			switch stage.name {
			case "difference":
				return d, true
			case "restored_mean":
				return complex(math.Ldexp(float64(u[f]+v[f]), -14), math.Ldexp(float64(u[f+complexPanelWidth]+v[f+complexPanelWidth]), -14)), true
			case "t16":
				return complex(math.Cos(16*math.Acos(x)), 0), true
			case "t32":
				return complex(math.Cos(32*math.Acos(x)), 0), true
			case "weighted_high":
				return complex(weightedProjectionCheb(h[head], x), 0) * d, true
			case "high":
				return complex(weightedProjectionCheb(h[head], x), 0), true
			default:
				return complex(weightedProjectionCheb(l[head], x), 0), true
			}
		})
		checkSignedCKKSError(t, err)
		results[stage.name] = stats
	}
	return results
}

// The projection-only pilot loads the same Q chain as the full first
// block. The bank tracks only actual consumers through Q12.
type b179Rotation struct {
	Shift  int                   `json:"shift"`
	Galois uint64                `json:"galois"`
	Q      int                   `json:"q_cap"`
	P      int                   `json:"p_cap"`
	Wire   terminalAttentionWire `json:"wire"`
	Parent string                `json:"parent_sha256,omitempty"`
}

type b179Packet struct {
	Name         string                               `json:"name"`
	Input        map[string][]terminalAttentionWire   `json:"inputs"`
	Product      map[string]terminalAttentionWire     `json:"products"`
	Dot          map[string][]dotRoundingStage        `json:"dot"`
	Projection   map[string]successorStage            `json:"projection"`
	Outputs      map[string]terminalAttentionWire     `json:"outputs"`
	Branches     map[string]map[string]successorStage `json:"branches"`
	Operations   map[string][]oddGapEvent             `json:"weighted_tail_operations"`
	Stable       bool                                 `json:"immutable_inputs_and_product"`
	Pass         map[string]bool                      `json:"pass"`
	FirstFailure map[string]string                    `json:"first_failed_gate,omitempty"`
}

type b179Receipt struct {
	Schema           string                           `json:"schema"`
	Timing           string                           `json:"timing_eligibility"`
	Go               string                           `json:"go"`
	OS               string                           `json:"os"`
	Arch             string                           `json:"arch"`
	Procs            int                              `json:"gomaxprocs"`
	GoGC             string                           `json:"gogc"`
	GoMemLimit       string                           `json:"gomemlimit"`
	Q                []uint64                         `json:"q"`
	P                []uint64                         `json:"p"`
	LogN             int                              `json:"log_n"`
	Slots            int                              `json:"slots"`
	Codec            map[string]sharedWeightedCodec   `json:"codec"`
	Fixture          map[string]string                `json:"fixture_sha256"`
	Sources          map[string]string                `json:"source_sha256"`
	Executable       string                           `json:"binary_sha256"`
	ValueScaleLog2   int                              `json:"value_scale_log2"`
	Lift             uint64                           `json:"t16_integer_lift"`
	MeanLift         uint64                           `json:"mean_integer_lift"`
	Rotations        []b179Rotation                   `json:"rotations"`
	Relin            map[string]terminalAttentionWire `json:"relinearization"`
	ArmKeyBytes      map[string]int64                 `json:"active_arm_serialized_key_bytes"`
	DotDelta         int64                            `json:"realized_cap_saving_bytes"`
	CompleteForecast int64                            `json:"full_candidate_bank_forecast_bytes"`
	Packets          []b179Packet                     `json:"packets"`
	Complete         bool                             `json:"complete"`
	Admit            bool                             `json:"admit"`
}

func TestBatch179EarlyDotScale(t *testing.T) {
	path := os.Getenv("MOLLU_B179_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B177 profile and B154/B132 operands")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("unexpected B179 process settings")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B179 receipt must use a fresh path")
	}
	var old struct {
		Q    []uint64       `json:"q"`
		P    []uint64       `json:"p"`
		Runs []pairLayerRun `json:"runs"`
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var ingress projectionIngressFixture
	fixtures := map[string]string{
		"B089": oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"B132": oddGapLoad(t, os.Getenv("MOLLU_B154_B132"), &roster),
		"B154": oddGapLoad(t, os.Getenv("MOLLU_B154_FIXTURE"), &ingress),
		"B177": oddGapLoad(t, os.Getenv("MOLLU_B179_B177"), &old),
	}
	if fixtures["B089"] != complexPanelArchiveSHA || fixtures["B132"] != complexPanelFixtureSHA ||
		fixtures["B154"] != projectionFixtureSHA || fixtures["B177"] != b179B177SHA ||
		len(old.Q) != 21 || !slices.Equal(old.P, []uint64{archive.Moduli.P}) || len(ingress.Pairs) != 32 ||
		len(roster.Population) != len(ingress.Pairs) {
		t.Fatal("changed B179 fixture or parameter basis")
	}
	projectionIngressBind(t, &ingress.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range ingress.Pairs {
		projectionIngressBind(t, &ingress.Pairs[i], roster.Population[i], archive.Selected.Radii)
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
	before := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	receipt := b179Receipt{
		Schema: "mollu/batch-179/early-dot-scale/v1", Timing: "correctness-only shared lease",
		Go: runtime.Version(), OS: runtime.GOOS, Arch: runtime.GOARCH, Procs: runtime.GOMAXPROCS(0),
		GoGC: os.Getenv("GOGC"), GoMemLimit: os.Getenv("GOMEMLIMIT"),
		Q: full.Q(), P: full.P(), LogN: full.LogN(), Slots: full.MaxSlots(),
		Fixture: fixtures, Sources: before, Executable: complexPanelFileHash(t, exe),
		ValueScaleLog2: 29, Lift: b179Lift, MeanLift: b179ValueTransfer,
		Relin: map[string]terminalAttentionWire{}, ArmKeyBytes: map[string]int64{},
	}
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		checkSignedCKKSError(t, err)
		writer := json.NewEncoder(f)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(receipt))
		checkSignedCKKSError(t, f.Close())
	})
	previous, candidate := b179ScalePlan(t, short, gate)
	receipt.Codec = map[string]sharedWeightedCodec{
		"b177_scale": sharedWeightedCodecCheck(short, previous, archive, ingress),
		"transfer":   sharedWeightedCodecCheck(short, candidate, archive, ingress),
	}
	for name, result := range receipt.Codec {
		t.Logf("%s public codec: warmup %.9g packet %.9g", name, result.WarmupError, result.PacketError)
		if !result.Passed {
			t.Fatalf("%s: %s", name, result.Failure)
		}
	}

	issuer := rlwe.NewKeyGenerator(full)
	secret := issuer.GenSecretKeyNew()
	highRelin, shortRelin := issuer.GenRelinearizationKeyNew(secret), rlwe.NewKeyGenerator(short).GenRelinearizationKeyNew(secret)
	receipt.Relin["composed"] = terminalAttentionWireRecord(t, "relinearization_q20", highRelin)
	receipt.Relin["weighted"] = terminalAttentionWireRecord(t, "relinearization_q19", shortRelin)
	var high, low []*rlwe.GaloisKey
	var highBytes, lowBytes int64
	for _, shift := range append(slices.Clone(b179DotRotations), b179HeadRotations...) {
		cap := b179Base
		if slices.Contains(b179DotRotations, shift) {
			cap = short.MaxLevel()
		}
		gal := full.GaloisElement(shift)
		parent := issuer.GenGaloisKeyNew(gal, secret, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		parentWire := terminalAttentionWireRecord(t, fmt.Sprintf("rotation_%d_q%d", shift, cap), parent)
		receipt.Rotations = append(receipt.Rotations, b179Rotation{shift, gal, parent.LevelQ(), parent.LevelP(), parentWire, ""})
		high = append(high, parent)
		highBytes += parentWire.Bytes
		if cap == short.MaxLevel() {
			child := b179RestrictRotation(t, short, parent)
			childWire := terminalAttentionWireRecord(t, fmt.Sprintf("rotation_%d_q%d", shift, child.LevelQ()), child)
			receipt.Rotations = append(receipt.Rotations, b179Rotation{shift, gal, child.LevelQ(), child.LevelP(), childWire, parentWire.SHA})
			low = append(low, child)
			lowBytes += childWire.Bytes
			receipt.DotDelta += parentWire.Bytes - childWire.Bytes
		} else {
			low = append(low, parent)
			lowBytes += parentWire.Bytes
		}
	}
	receipt.ArmKeyBytes["composed"] = highBytes + receipt.Relin["composed"].Bytes
	receipt.ArmKeyBytes["early"] = lowBytes + receipt.Relin["weighted"].Bytes
	receipt.ArmKeyBytes["late"] = highBytes + receipt.Relin["weighted"].Bytes
	for _, run := range old.Runs {
		if run.Arm == successorShared {
			receipt.CompleteForecast = run.Bank.Bytes - receipt.DotDelta
			break
		}
	}
	if receipt.DotDelta != 62916624 || receipt.CompleteForecast != 1539366526 {
		t.Fatal("unexpected realized cap-size delta or archived B177 umbrella")
	}
	composed := ckks.NewEvaluator(full, rlwe.NewMemEvaluationKeySet(highRelin, high...))
	late := ckks.NewEvaluator(short, rlwe.NewMemEvaluationKeySet(shortRelin, high...))
	early := ckks.NewEvaluator(short, rlwe.NewMemEvaluationKeySet(shortRelin, low...))
	encFull, encShort := ckks.NewEncoder(full), ckks.NewEncoder(short)
	decFull, decShort := rlwe.NewDecryptor(full, secret), rlwe.NewDecryptor(short, secret)
	composedScale := projectionIngressScale(full.Q()[b179Base:], rlwe.NewScale(2*full.Q()[b179Base+1]))
	for i, rows := range [][]projectionIngressRow{{ingress.Warmup}, ingress.Pairs} {
		packet := b179Packet{
			Name:  []string{"warmup", "packet"}[i],
			Input: map[string][]terminalAttentionWire{}, Product: map[string]terminalAttentionWire{},
			Dot: map[string][]dotRoundingStage{}, Projection: map[string]successorStage{}, Outputs: map[string]terminalAttentionWire{},
			Branches: map[string]map[string]successorStage{}, Operations: map[string][]oddGapEvent{},
			Pass: map[string]bool{}, FirstFailure: map[string]string{}, Stable: true,
		}
		receipt.Packets = append(receipt.Packets, packet)
		got := &receipt.Packets[len(receipt.Packets)-1]
		originalInput := b179Issue(t, full, secret, rows, archive.Selected.Radii, composedScale, rlwe.NewScale(1<<33), b179Base+1)
		weightedInput := b179Issue(t, short, secret, rows, archive.Selected.Radii, candidate.gapScale, rlwe.NewScale(1<<29), b179Base+2)
		for name, input := range map[string][]*rlwe.Ciphertext{"composed": originalInput, "shared_early_and_late": weightedInput} {
			for j, ct := range input {
				got.Input[name] = append(got.Input[name], terminalAttentionWireRecord(t, b179Names[j], ct))
			}
		}
		stockProduct := b179MultiplyDot(t, composed, originalInput)
		product := b179MultiplyDot(t, late, weightedInput)
		got.Product["composed"] = terminalAttentionWireRecord(t, "mul_relin", stockProduct)
		got.Product["shared_early_and_late"] = terminalAttentionWireRecord(t, "mul_relin", product)
		for _, arm := range []struct {
			name      string
			p         ckks.Parameters
			encoder   *ckks.Encoder
			decryptor *rlwe.Decryptor
			eval      *ckks.Evaluator
			input     []*rlwe.Ciphertext
			product   *rlwe.Ciphertext
			scale     rlwe.Scale
		}{
			{"composed", full, encFull, decFull, composed, originalInput, stockProduct, composedScale},
			{"early", short, encShort, decShort, early, weightedInput, product, candidate.gapScale},
			{"late", short, encShort, decShort, late, weightedInput, product, candidate.gapScale},
		} {
			gap, dot := b179FoldDot(t, arm.p, arm.encoder, arm.decryptor, arm.eval, arm.product, rows,
				archive.Selected.Radii, arm.scale, arm.name == "late")
			got.Dot[arm.name] = dot
			trace := &oddGapTrace{Evaluator: arm.eval}
			var output *rlwe.Ciphertext
			if arm.name == "composed" {
				values, err := projectionIngressValues(trace, arm.input[3], arm.input[4])
				checkSignedCKKSError(t, err)
				ev := polynomial.NewEvaluator(full, trace.Evaluator)
				ev.Evaluator.Evaluator = trace
				output, err = successorComposedProjection(full, trace, ev, gate, gap, values, b179Base)
				checkSignedCKKSError(t, err)
			} else {
				var checkpoints []weightedProjectionStage
				output, checkpoints = b179WeightedProjection(t, short, trace, candidate, gap, arm.input)
				got.Branches[arm.name] = b179BranchChecks(t, short, encShort, decShort, candidate, rows, archive.Selected.Radii, checkpoints)
				got.Operations[arm.name] = trace.events
			}
			stats, err := successorCheck(arm.p, arm.encoder, arm.decryptor, output, b179Base, arm.p.DefaultScale(), func(j int) (complex128, bool) {
				h, f := pairLayerCoordinates(j)
				ref := rows[j%terminalAttentionLanes%len(rows)].terminal.Target
				return successorPack(ref, f), h == 0
			})
			checkSignedCKKSError(t, err)
			got.Projection[arm.name] = stats
			got.Outputs[arm.name] = terminalAttentionWireRecord(t, "projected_q12", output)
			last := dot[len(dot)-1].Stats
			switch {
			case last.Checked != arm.p.MaxSlots() || last.MaxComplex > 1e-5:
				got.FirstFailure[arm.name] = "gap"
			case stats.Checked != 2048 || stats.MaxComponent > 5e-4:
				got.FirstFailure[arm.name] = "projection"
			default:
				got.Pass[arm.name] = true
			}
			t.Logf("%s %s gap %.9g projection components %.9g gate %t",
				got.Name, arm.name, last.MaxComplex, stats.MaxComponent, got.Pass[arm.name])
		}
		for name, input := range map[string][]*rlwe.Ciphertext{"composed": originalInput, "shared_early_and_late": weightedInput} {
			for j, ct := range input {
				got.Stable = got.Stable && got.Input[name][j] == terminalAttentionWireRecord(t, b179Names[j], ct)
			}
		}
		got.Stable = got.Stable && got.Product["composed"] == terminalAttentionWireRecord(t, "mul_relin", stockProduct) &&
			got.Product["shared_early_and_late"] == terminalAttentionWireRecord(t, "mul_relin", product)
	}
	receipt.Complete, receipt.Admit = true, true
	for _, packet := range receipt.Packets {
		receipt.Admit = receipt.Admit && packet.Stable && packet.Pass["early"] && packet.Pass["late"] && packet.Pass["composed"]
	}
	if !receipt.Admit {
		t.Error("B179 stop rule fired. See the retained receipt")
	}
}
