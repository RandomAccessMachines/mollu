package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	commonpoly "github.com/tuneinsight/lattigo/v6/circuits/common/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const sharedWeightedArm = "shared_weighted"
const sharedWeightedScaleRaise uint64 = 64
const sharedWeightedCodeGate = 5e-5

type sharedWeightedPair struct {
	left, right commonpoly.PolynomialVector
	scale       rlwe.Scale
}

type sharedWeightedPlan struct {
	weightedProjectionPlan
	pairs     [3]sharedWeightedPair // low L15, high L15, H15
	scale, q3 rlwe.Scale
	base      int
}

func sharedWeightedScale(q []uint64, base int) (input, power rlwe.Scale) {
	power = rlwe.NewScale(q[base+2]).Div(rlwe.NewScale(sharedWeightedScaleRaise * sharedWeightedScaleRaise))
	product := new(big.Float).SetPrec(256).Set(&power.Value)
	for offset := 3; offset <= 6; offset++ {
		e := new(big.Int).Exp(new(big.Int).SetUint64(q[base+offset]), big.NewInt(1<<(offset-3)), nil)
		product.Mul(product, new(big.Float).SetPrec(256).SetInt(e))
	}
	for i := 0; i < 4; i++ {
		product.Sqrt(product)
	}
	return rlwe.NewScale(product), power
}

func makeSharedWeightedPlan(t *testing.T, p ckks.Parameters, original polynomial.PolynomialVector) sharedWeightedPlan {
	t.Helper()
	return makeSharedWeightedPlanAt(t, p, original, 0)
}

func makeSharedWeightedPlanAt(t *testing.T, p ckks.Parameters, original polynomial.PolynomialVector, base int) sharedWeightedPlan {
	t.Helper()
	if base < 0 || base > p.MaxLevel()-7 || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("invalid shared weighted output base or rescale profile")
	}
	l, h := weightedProjectionPolynomials(t, original)
	q := p.Q()
	gapScale, powerScale := sharedWeightedScale(q, base)
	gateScale := rlwe.NewScale(2 * q[base+1])
	q2, q3 := rlwe.NewScale(q[base+2]), rlwe.NewScale(q[base+3])
	lo := gateScale.Mul(q2)
	hi := lo.Div(powerScale)
	lhi, llo := commonpoly.PolynomialVector(l).Factorize(16)
	plan := sharedWeightedPlan{
		weightedProjectionPlan: weightedProjectionPlan{low: l, high: h, gapScale: gapScale, lowScale: gateScale, t32Scale: powerScale},
		scale:                  powerScale, q3: q3, base: base,
	}
	for i, pv := range []commonpoly.PolynomialVector{llo, lhi, commonpoly.PolynomialVector(h)} {
		right, left := pv.Factorize(8)
		s := hi
		if i == 0 {
			s = lo
		}
		if left.Value[0].Degree() != 7 || right.Value[0].Degree() != 7 || !left.IsOdd() || !right.IsOdd() {
			t.Fatal("invalid shared weighted baby block")
		}
		plan.pairs[i] = sharedWeightedPair{left, right, s}
	}
	return plan
}

func sharedWeightedPairEval(trace *oddGapTrace, eval *polynomial.Evaluator, basis commonpoly.PowerBasis,
	pair sharedWeightedPair, q3 rlwe.Scale, level int,
) (*rlwe.Ciphertext, error) {
	t8 := basis.Value[8]
	mergeScale := pair.scale.Mul(q3)
	left, err := eval.EvaluatePolynomialVectorFromPowerBasis(level, pair.left, basis, mergeScale)
	if err != nil {
		return nil, fmt.Errorf("prepare left baby: %w", err)
	}
	right, err := eval.EvaluatePolynomialVectorFromPowerBasis(level, pair.right, basis, mergeScale.Div(t8.Scale))
	if err != nil {
		return nil, fmt.Errorf("prepare right baby: %w", err)
	}
	if left.Level() != level || right.Level() != level || left.Degree() != 1 || right.Degree() != 1 || !left.Scale.InDelta(mergeScale, 100) {
		return nil, fmt.Errorf("invalid Q%d baby levels or left scale", level)
	}
	out, err := trace.MulNew(right, t8)
	if err != nil {
		return nil, fmt.Errorf("T8 giant: %w", err)
	}
	if out.Level() != level || !out.Scale.InDelta(mergeScale, 100) {
		return nil, fmt.Errorf("invalid T8 giant Q%d merge scale", level)
	}
	left.Scale, out.Scale = mergeScale, mergeScale
	if err := trace.Add(left, out, out); err != nil {
		return nil, fmt.Errorf("T8 merge: %w", err)
	}
	if err := trace.Rescale(out, out); err != nil {
		return nil, fmt.Errorf("T8 rescale: %w", err)
	}
	return out, nil
}

func sharedWeightedValues(trace *oddGapTrace, u, v *rlwe.Ciphertext, base int) (featurePanelInput, error) {
	if u.Level() != base+2 || v.Level() != base+2 {
		return featurePanelInput{}, fmt.Errorf("value inputs require Q%d", base+2)
	}
	values, err := projectionIngressValues(trace, u, v)
	if err == nil {
		trace.DropLevel(values.mean, values.mean.Level()-base)
	}
	return values, err
}

func sharedWeightedTail(trace *oddGapTrace, eval *polynomial.Evaluator, p ckks.Parameters, plan sharedWeightedPlan,
	gap *rlwe.Ciphertext, values featurePanelInput, stages *[]weightedProjectionStage,
) (*rlwe.Ciphertext, error) {
	base := plan.base
	first, second, third := base+1, base+2, base+3
	stage := func(name string, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) error {
		if err := projectionIngressMeta(p, ct, level, scale); err != nil {
			return fmt.Errorf("%s L%d/%.12g: %w", name, ct.Level(), ct.Scale.Log2(), err)
		}
		if stages != nil {
			*stages = append(*stages, weightedProjectionStage{name, ct, level, scale})
		}
		return nil
	}
	if err := projectionIngressMeta(p, gap, base+6, plan.gapScale); err != nil {
		return nil, fmt.Errorf("gap: %w", err)
	}
	if err := projectionIngressMeta(p, values.difference, second, rlwe.NewScale(uint64(1<<33))); err != nil {
		return nil, fmt.Errorf("value difference: %w", err)
	}
	if err := projectionIngressMeta(p, values.mean, base, p.DefaultScale()); err != nil {
		return nil, fmt.Errorf("value mean: %w", err)
	}
	basis := commonpoly.NewPowerBasis(gap, bignum.Chebyshev)
	for _, power := range []int{16, 7, 5} {
		if err := basis.GenPower(power, false, trace); err != nil {
			return nil, fmt.Errorf("generate T%d: %w", power, err)
		}
	}
	if len(basis.Value) != 8 {
		return nil, fmt.Errorf("unexpected power basis size %d", len(basis.Value))
	}
	if err := stage("t16", basis.Value[16], second, plan.scale); err != nil {
		return nil, err
	}
	event := oddGapStart("t16_integer_scale_raise", basis.Value[16], nil)
	raised, err := trace.Evaluator.MulNew(basis.Value[16], sharedWeightedScaleRaise)
	if err != nil {
		return nil, fmt.Errorf("raise T16 representative: %w", err)
	}
	raised.Scale = raised.Scale.Mul(rlwe.NewScale(sharedWeightedScaleRaise))
	if err := trace.end(event, raised, nil); err != nil {
		return nil, err
	}
	t32, err := trace.MulRelinNew(raised, raised)
	if err != nil {
		return nil, fmt.Errorf("T32 square: %w", err)
	}
	if err := trace.Add(t32, t32, t32); err != nil {
		return nil, fmt.Errorf("T32 double: %w", err)
	}
	if err := trace.Add(t32, -1, t32); err != nil {
		return nil, fmt.Errorf("T32 constant: %w", err)
	}
	if err := trace.Rescale(t32, t32); err != nil {
		return nil, fmt.Errorf("T32 rescale: %w", err)
	}
	if err := stage("t32", t32, first, plan.scale); err != nil {
		return nil, err
	}
	high, err := sharedWeightedPairEval(trace, eval, basis, plan.pairs[2], plan.q3, third)
	if err != nil {
		return nil, fmt.Errorf("H15: %w", err)
	}
	if err := trace.Relinearize(high, high); err != nil {
		return nil, fmt.Errorf("H15 relinearize: %w", err)
	}
	if err := stage("high", high, second, plan.pairs[2].scale); err != nil {
		return nil, err
	}
	weightedHigh, err := trace.MulRelinNew(high, values.difference)
	if err != nil {
		return nil, fmt.Errorf("D*H15: %w", err)
	}
	if err := trace.Rescale(weightedHigh, weightedHigh); err != nil {
		return nil, fmt.Errorf("D*H15 rescale: %w", err)
	}
	mergeScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[first]))
	if err := stage("weighted_high", weightedHigh, first, mergeScale.Div(t32.Scale)); err != nil {
		return nil, err
	}
	left, err := sharedWeightedPairEval(trace, eval, basis, plan.pairs[0], plan.q3, third)
	if err != nil {
		return nil, fmt.Errorf("Llo15: %w", err)
	}
	right, err := sharedWeightedPairEval(trace, eval, basis, plan.pairs[1], plan.q3, third)
	if err != nil {
		return nil, fmt.Errorf("Lhi15: %w", err)
	}
	if err := trace.Relinearize(right, right); err != nil {
		return nil, fmt.Errorf("Lhi15 relinearize: %w", err)
	}
	low, err := trace.MulNew(basis.Value[16], right)
	if err != nil {
		return nil, fmt.Errorf("T16*Lhi15: %w", err)
	}
	if low.Level() != second || low.Degree() != 2 || left.Level() != second || left.Degree() != 2 || !low.Scale.InDelta(left.Scale, 100) {
		return nil, fmt.Errorf("invalid T16 Q%d merge", second)
	}
	low.Scale = left.Scale
	if err := trace.Add(left, low, low); err != nil {
		return nil, fmt.Errorf("L31 add: %w", err)
	}
	if err := trace.Rescale(low, low); err != nil {
		return nil, fmt.Errorf("L31 rescale: %w", err)
	}
	if err := trace.Relinearize(low, low); err != nil {
		return nil, fmt.Errorf("L31 relinearize: %w", err)
	}
	if err := stage("low", low, first, plan.lowScale); err != nil {
		return nil, err
	}
	l, err := trace.MulNew(low, values.difference)
	if err != nil {
		return nil, fmt.Errorf("D*L31: %w", err)
	}
	h, err := trace.MulNew(t32, weightedHigh)
	if err != nil {
		return nil, fmt.Errorf("T32*(D*H15): %w", err)
	}
	if l.Level() != first || h.Level() != first || l.Degree() != 2 || h.Degree() != 2 ||
		!l.Scale.InDelta(mergeScale, 100) || !h.Scale.InDelta(mergeScale, 100) {
		return nil, fmt.Errorf("invalid Q%d weighted merge", first)
	}
	l.Scale, h.Scale = mergeScale, mergeScale
	if err := trace.Add(l, h, l); err != nil {
		return nil, fmt.Errorf("Q%d weighted merge: %w", first, err)
	}
	if err := trace.Relinearize(l, l); err != nil {
		return nil, fmt.Errorf("Q%d shared relinearization: %w", first, err)
	}
	if err := trace.Rescale(l, l); err != nil {
		return nil, fmt.Errorf("Q%d shared rescale: %w", first, err)
	}
	if err := trace.Add(l, values.mean, l); err != nil {
		return nil, fmt.Errorf("projected mean: %w", err)
	}
	return l, projectionIngressFold(trace, l, []int{32, 64, 128})
}

type sharedWeightedCodec struct {
	BabyLogScales [6][4]float64 `json:"baby_coefficient_log2_scales"`
	CoeffError    [6][4]float64 `json:"max_complex_coefficient_error"`
	WarmupError   float64       `json:"warmup_max_scalar_codec_delta"`
	PacketError   float64       `json:"packet_max_scalar_codec_delta"`
	WarmupModel   float64       `json:"warmup_max_scalar_error_to_model"`
	PacketModel   float64       `json:"packet_max_scalar_error_to_model"`
	Passed        bool          `json:"codec_gate"`
	Failure       string        `json:"codec_failure,omitempty"`
}

func sharedWeightedPublicPowers(p ckks.Parameters, gapScale rlwe.Scale, base int) map[int]rlwe.Scale {
	q := p.Q()
	scales := map[int]rlwe.Scale{1: gapScale}
	levels := map[int]int{1: base + 6}
	for _, n := range []int{2, 4, 8, 16, 3, 5, 7} {
		a, b := commonpoly.SplitDegree(n)
		level := min(levels[a], levels[b])
		scales[n] = scales[a].Mul(scales[b]).Div(rlwe.NewScale(q[level]))
		levels[n] = level - 1
	}
	return scales
}

func sharedWeightedSlot(rows []projectionIngressRow, archive oddGapArchive, i int) (*projectionIngressRow, int, int, float64) {
	row := &rows[(i%terminalAttentionLanes)%len(rows)]
	h, f := i/terminalAttentionLanes%oddGapHeads, i/projectionStride
	return row, h, f, math.Ldexp(float64(row.Gap[h]), -40) / float64(archive.Selected.Radii[h])
}

func sharedWeightedDifference(row *projectionIngressRow, h, f int) complex128 {
	u, v := row.terminal.U[h], row.terminal.V[h]
	return complex(math.Ldexp(float64(u[f]-v[f]), -13), math.Ldexp(float64(u[f+complexPanelWidth]-v[f+complexPanelWidth]), -13))
}

func sharedWeightedCodecCheck(p ckks.Parameters, plan sharedWeightedPlan, archive oddGapArchive, fixture projectionIngressFixture) sharedWeightedCodec {
	var receipt sharedWeightedCodec
	enc := ckks.NewEncoder(p)
	getter := polynomial.NewEvaluator(p, ckks.NewEvaluator(p, nil)).CoefficientGetter
	scales := sharedWeightedPublicPowers(p, plan.gapScale, plan.base)
	var coefficient [6][4][]complex128
	for i, pair := range plan.pairs {
		merge := pair.scale.Mul(plan.q3)
		for j, baby := range []commonpoly.PolynomialVector{pair.left, pair.right} {
			s := merge
			if j == 1 {
				s = s.Div(scales[8])
			}
			index := 2*i + j
			for k := range coefficient[index] {
				power := 2*k + 1
				v := getter.GetVectorCoefficient(baby, power)
				pt := ckks.NewPlaintext(p, plan.base+3)
				pt.Scale = s.Div(scales[power])
				receipt.BabyLogScales[index][k] = pt.Scale.Log2()
				if err := enc.Encode(v, pt); err != nil {
					receipt.Failure = err.Error()
					return receipt
				}
				coefficient[index][k] = make([]complex128, p.MaxSlots())
				if err := enc.Decode(pt, coefficient[index][k]); err != nil {
					receipt.Failure = err.Error()
					return receipt
				}
				for slot, x := range coefficient[index][k] {
					ref := 0.0
					if v[slot] != nil {
						ref, _ = v[slot][0].Float64()
					}
					e := cmplx.Abs(x - complex(ref, 0))
					if math.IsNaN(e) || math.IsInf(e, 0) {
						receipt.Failure = fmt.Sprintf("nonfinite encoded coefficient in baby %d power %d", index, power)
						return receipt
					}
					receipt.CoeffError[index][k] = max(receipt.CoeffError[index][k], e)
				}
			}
		}
	}
	clear := func(rows []projectionIngressRow) (maxCodec, maxModel float64) {
		for f := 0; f < complexPanelWidth; f++ {
			for lane := 0; lane < terminalAttentionLanes; lane++ {
				var diff, exact complex128
				for h := 0; h < oddGapHeads; h++ {
					i := f*projectionStride + h*terminalAttentionLanes + lane
					row, _, _, x := sharedWeightedSlot(rows, archive, i)
					var powers [33]float64
					powers[0], powers[1] = 1, x
					for n := 2; n < len(powers); n++ {
						powers[n] = 2*x*powers[n-1] - powers[n-2]
					}
					var b [6]complex128
					for j := range b {
						for k, c := range coefficient[j] {
							b[j] += c[i] * complex(powers[2*k+1], 0)
						}
					}
					t8, t16, t32 := complex(powers[8], 0), complex(powers[16], 0), complex(powers[32], 0)
					coded := b[0] + t8*b[1] + t16*(b[2]+t8*b[3]) + t32*(b[4]+t8*b[5])
					y := complex(weightedProjectionCheb(archive.Selected.Coefficients[h], x), 0)
					d := sharedWeightedDifference(row, h, f)
					u, v := row.terminal.U[h], row.terminal.V[h]
					average := complex(math.Ldexp(float64(u[f]+v[f]), -14), math.Ldexp(float64(u[f+complexPanelWidth]+v[f+complexPanelWidth]), -14))
					diff += d * (coded - y)
					exact += average + d*y
				}
				row := rows[lane%len(rows)]
				model := exact + diff - complex(row.terminal.Target[f], row.terminal.Target[f+complexPanelWidth])
				maxCodec = max(maxCodec, math.Abs(real(diff)), math.Abs(imag(diff)))
				maxModel = max(maxModel, math.Abs(real(model)), math.Abs(imag(model)))
			}
		}
		return
	}
	receipt.WarmupError, receipt.WarmupModel = clear([]projectionIngressRow{fixture.Warmup})
	receipt.PacketError, receipt.PacketModel = clear(fixture.Pairs)
	receipt.Passed = receipt.WarmupError <= sharedWeightedCodeGate && receipt.PacketError <= sharedWeightedCodeGate &&
		receipt.WarmupModel <= archive.Gate && receipt.PacketModel <= archive.Gate
	if !receipt.Passed {
		receipt.Failure = "public coefficient codec exceeds the frozen gate"
	}
	return receipt
}

func measureSharedWeightedProjection(t *testing.T, p ckks.Parameters, plan sharedWeightedPlan, rows []projectionIngressRow, archive oddGapArchive,
	encoder *ckks.Encoder, encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor, trace *oddGapTrace, diagnostic bool,
) weightedProjectionPacket {
	t.Helper()
	var r weightedProjectionPacket
	prepCPU, prepStart := mvbCPU(t), time.Now()
	names, input := weightedProjectionPrepare(t, p, rows, archive.Selected.Radii, encoder, encryptor, plan.gapScale)
	r.PrepWall, r.PrepCPU = time.Since(prepStart).Nanoseconds(), mvbCPU(t)-prepCPU
	for i, ct := range input {
		r.Prepared = append(r.Prepared, terminalAttentionWireRecord(t, names[i], ct))
	}
	eval := polynomial.NewEvaluator(p, trace.Evaluator)
	eval.Evaluator.Evaluator = trace
	var stages []weightedProjectionStage
	var capture *[]weightedProjectionStage
	if diagnostic {
		capture = &stages
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startCPU, start := mvbCPU(t), time.Now()
	gap, err := projectionIngressDot(trace, input[0], input[1], input[2])
	r.DotCPU = mvbCPU(t) - startCPU
	var output *rlwe.Ciphertext
	if err == nil {
		valueCPU := mvbCPU(t)
		var values featurePanelInput
		values, err = sharedWeightedValues(trace, input[3], input[4], plan.base)
		r.ValueCPU = mvbCPU(t) - valueCPU
		if err == nil {
			tailCPU := mvbCPU(t)
			output, err = sharedWeightedTail(trace, eval, p, plan, gap, values, capture)
			r.TailCPU = mvbCPU(t) - tailCPU
		}
	}
	r.Wall, r.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-startCPU
	runtime.ReadMemStats(&after)
	r.Alloc, r.GC, r.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
	r.InputStable = true
	for i, ct := range input {
		r.InputStable = r.InputStable && r.Prepared[i] == terminalAttentionWireRecord(t, names[i], ct)
	}
	if gap != nil {
		var gapErr error
		r.Gap, _, gapErr = projectionIngressDecoded(t, p, encoder, decryptor, gap, 6, plan.gapScale, func(i int) (complex128, bool) {
			_, _, _, x := sharedWeightedSlot(rows, archive, i)
			return complex(x, 0), true
		})
		if gapErr != nil || r.Gap.Slots != p.MaxSlots() || r.Gap.MaxError > 1e-5 {
			r.Failure = fmt.Sprintf("gap failed at slot %d with error %.9g: %v", r.Gap.Worst.Slot, r.Gap.MaxError, gapErr)
			return r
		}
	}
	for _, stage := range stages {
		poly := plan.high
		if stage.name == "low" {
			poly = plan.low
		}
		coeffs := make([][]float64, len(poly.Value))
		for head, p := range poly.Value {
			coeffs[head] = make([]float64, len(p.Coeffs))
			for j, c := range p.Coeffs {
				if c != nil {
					coeffs[head][j], _ = c[0].Float64()
				}
			}
		}
		ref := func(i int) (complex128, bool) {
			row, h, f, x := sharedWeightedSlot(rows, archive, i)
			switch stage.name {
			case "t16":
				return complex(math.Cos(16*math.Acos(x)), 0), true
			case "t32":
				return complex(math.Cos(32*math.Acos(x)), 0), true
			case "weighted_high":
				return complex(weightedProjectionCheb(coeffs[h], x), 0) * sharedWeightedDifference(row, h, f), true
			default:
				return complex(weightedProjectionCheb(coeffs[h], x), 0), true
			}
		}
		o, _, stageErr := projectionIngressDecoded(t, p, encoder, decryptor, stage.ct, stage.level, stage.scale, ref)
		o.Wire.Operation = stage.name
		if r.Stages == nil {
			r.Stages = make(map[string]featurePanelResult)
		}
		r.Stages[stage.name] = o
		if stageErr != nil || o.Slots != p.MaxSlots() {
			r.Failure = fmt.Sprintf("%s diagnostic: %v", stage.name, stageErr)
			return r
		}
	}
	if err != nil {
		r.Failure = err.Error()
		return r
	}
	products, coefficient, scaleRaises := 0, 0, 0
	for _, op := range r.Ops {
		if op.RightLevel != nil && (op.Method == "mul_raw" || op.Method == "mul_relin") {
			products++
		}
		switch op.Method {
		case "coefficient_mul_then_add":
			coefficient++
		case "t16_integer_scale_raise":
			scaleRaises++
		}
	}
	if products != 16 || coefficient != 24 || scaleRaises != 1 {
		r.Failure = fmt.Sprintf("unexpected shared trace: %d products, %d coefficient terms, %d scale raises", products, coefficient, scaleRaises)
		return r
	}
	var decoded featurePanelResult
	decoded, r.MaxComponent, err = projectionIngressDecoded(t, p, encoder, decryptor, output, 0, p.DefaultScale(), func(i int) (complex128, bool) {
		row, h, f, _ := sharedWeightedSlot(rows, archive, i)
		return complex(row.terminal.Target[f], row.terminal.Target[complexPanelWidth+f]), h == 0
	})
	r.Outputs, r.Count = []featurePanelResult{decoded}, 2*decoded.Slots
	if err != nil || r.Count != terminalAttentionLanes*attentionFeatures || r.MaxComponent > archive.Gate || !r.InputStable {
		r.Failure = fmt.Sprintf("projected output or immutable input failed with error %.9g: %v", r.MaxComponent, err)
		return r
	}
	r.Pass = true
	return r
}

func TestBatch168SharedWeightedProjection(t *testing.T) {
	archivePath, rosterPath, fixturePath := os.Getenv("MOLLU_B168_B089"), os.Getenv("MOLLU_B168_B132"), os.Getenv("MOLLU_B168_FIXTURE")
	mode, receiptPath := os.Getenv("MOLLU_B168_MODE"), os.Getenv("MOLLU_B168_RECEIPT")
	if archivePath == "" && rosterPath == "" && fixturePath == "" && mode == "" && receiptPath == "" {
		t.Skip("requires the B154 fixture and fresh B168 receipt path")
	}
	if archivePath == "" || rosterPath == "" || fixturePath == "" || receiptPath == "" || (mode != "pilot" && mode != "diagnostic") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong B168 experiment configuration")
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var fixture projectionIngressFixture
	archiveHash := oddGapLoad(t, archivePath, &archive)
	rosterHash := oddGapLoad(t, rosterPath, &roster)
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if archiveHash != complexPanelArchiveSHA || rosterHash != complexPanelFixtureSHA || fixtureHash != projectionFixtureSHA || fixture.ArchiveSHA != archiveHash ||
		fixture.RosterSHA != rosterHash || fixture.Schema != "mollu/batch-154/projection-fixture/v1" || len(fixture.Pairs) != terminalAttentionLanes ||
		len(roster.Population) != len(fixture.Pairs) || archive.Gate != 1.0/2000 {
		t.Fatal("B168 requires the bound B154/B089/B132 projection contract")
	}
	projectionIngressBind(t, &fixture.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range fixture.Pairs {
		projectionIngressBind(t, &fixture.Pairs[i], roster.Population[i], archive.Selected.Radii)
	}
	q := archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+2]
	params := func(q []uint64) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, RingType: ring.Standard,
			Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		if p.MaxSlots() != projectionStride*complexPanelWidth || p.LevelsConsumedPerRescaling() != 1 {
			t.Fatal("invalid shared weighted geometry")
		}
		return p
	}
	full, capped := params(q), params(q[:8])
	vector := oddGapPolynomial(t, archive, full.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < full.MaxSlots(); i++ {
		h := i / terminalAttentionLanes % oddGapHeads
		vector.Mapping[h] = append(vector.Mapping[h], i)
	}
	plan := makeSharedWeightedPlan(t, capped, vector)
	gate := rlwe.NewScale(2 * q[1])
	composedScale := projectionIngressScale(q, gate)
	orders := [][]string{{projectionComposed, sharedWeightedArm}, {sharedWeightedArm, projectionComposed},
		{projectionComposed, sharedWeightedArm}, {sharedWeightedArm, projectionComposed}}
	if mode == "pilot" {
		orders = [][]string{{sharedWeightedArm}}
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	binaryHash := complexPanelFileHash(t, exe)
	codec := sharedWeightedCodecCheck(capped, plan, archive, fixture)
	t.Logf("codec warmup %.9g model %.9g, occupied %.9g model %.9g %s",
		codec.WarmupError, codec.WarmupModel, codec.PacketError, codec.PacketModel, codec.Failure)
	draws := make([][]weightedProjectionArm, len(orders))
	passed := codec.Passed
	for draw, order := range orders {
		if !codec.Passed {
			break
		}
		issuer := rlwe.NewKeyGenerator(full)
		secret := issuer.GenSecretKeyNew()
		var common []*rlwe.GaloisKey
		for _, d := range []int{32, 64, 128} {
			cap := 0
			common = append(common, issuer.GenGaloisKeyNew(full.GaloisElement(d), secret, rlwe.EvaluationKeyParameters{LevelQ: &cap}))
		}
		for _, arm := range order {
			runtime.GC()
			p := full
			inputCaps := []int{8, 8, 8, 1, 1}
			if arm == sharedWeightedArm {
				p, inputCaps = capped, []int{7, 7, 7, 2, 2}
			}
			r := weightedProjectionArm{Name: arm, Q: p.Q(), InputCaps: inputCaps}
			bank := weightedProjectionBank(t, p, secret, common, &r)
			enc, encryptor, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
			measure := func(rows []projectionIngressRow) weightedProjectionPacket {
				trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
				if arm == sharedWeightedArm {
					return measureSharedWeightedProjection(t, p, plan, rows, archive, enc, encryptor, dec, trace, mode == "pilot")
				}
				eval := polynomial.NewEvaluator(p, trace.Evaluator)
				eval.Evaluator.Evaluator = trace
				return weightedProjectionPacket{projectionIngressPacket: projectionIngressMeasure(t, p, arm, rows, archive,
					enc, encryptor, dec, trace, eval, vector, composedScale, gate)}
			}
			r.Warmup = measure([]projectionIngressRow{fixture.Warmup})
			r.Packet = measure(fixture.Pairs)
			draws[draw] = append(draws[draw], r)
			passed = passed && r.Warmup.Pass && r.Packet.Pass
			t.Logf("draw %d %s packets %d max error %.9g (%s), warmup %.9g (%s)", draw+1, arm,
				r.Packet.Count, r.Packet.MaxComponent, r.Packet.Failure, r.Warmup.MaxComponent, r.Warmup.Failure)
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && binaryHash == complexPanelFileHash(t, exe)
	out, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-168/shared-weighted-projection/v1", "mode": mode, "timing_eligibility": "diagnostic",
		"archive_sha256": archiveHash, "roster_sha256": rosterHash, "fixture_sha256": fixtureHash,
		"source_sha256": sources, "binary_sha256": binaryHash, "unchanged_during_execution": unchanged,
		"p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(), "gap_log_scale": plan.gapScale.Log2(),
		"giant_log_scale": plan.scale.Log2(), "integer_scale_raise": sharedWeightedScaleRaise, "codec": codec,
		"output_level": 0, "output_log_scale": full.DefaultScale().Log2(), "accuracy_gate": archive.Gate,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"order": orders, "draws": draws, "output_gate": passed,
	}))
	checkSignedCKKSError(t, out.Close())
	if !passed || !unchanged {
		t.Error("failed shared weighted codec, encrypted accuracy, metadata or source stability")
	}
}

func TestBatch171SharedWeightedOutputOffset(t *testing.T) {
	var archive oddGapArchive
	if oddGapLoad(t, "../../benchmarks/batch-089-two-token-lut.json", &archive) != complexPanelArchiveSHA {
		t.Fatal("unexpected P47 archive")
	}
	rescalePrimes := archive.Moduli.Q[featurePanelOffset : featurePanelOffset+8]
	extended := append([]uint64{rescalePrimes[0]}, archive.Moduli.Q[1:6]...)
	extended = append(extended, 120259674113)
	extended = append(extended, rescalePrimes[1:]...)
	s, power := sharedWeightedScale(rescalePrimes, 0)
	x, y := sharedWeightedScale(extended, 6)
	if s.Cmp(x) != 0 || power.Cmp(y) != 0 {
		t.Fatal("adding the successor prefix changed the projection scales")
	}

	for _, profile := range []struct {
		name string
		q    []uint64
		base int
	}{{"terminal", rescalePrimes, 0}, {"successor", extended, 6}} {
		t.Run(profile.name, func(t *testing.T) {
			p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 9, RingType: ring.Standard,
				Q: profile.q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
			checkSignedCKKSError(t, err)
			vector := oddGapPolynomial(t, archive, p.MaxSlots())
			vector.Mapping = make(map[int][]int, oddGapHeads)
			gap, d, mean := make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
			want := make([]complex128, terminalAttentionLanes)
			for i := range gap {
				h, lane := i/terminalAttentionLanes, i%terminalAttentionLanes
				vector.Mapping[h] = append(vector.Mapping[h], i)
				z := math.Ldexp(float64((h+lane)%15-7), -3)
				gap[i], d[i], mean[i] = complex(z, 0), complex(0.25, -0.125), complex(-0.0625, 0.125)
				want[lane] += mean[i] + complex(weightedProjectionCheb(archive.Selected.Coefficients[h], z), 0)*d[i]
			}
			plan := makeSharedWeightedPlanAt(t, p, vector, profile.base)
			gen := rlwe.NewKeyGenerator(p)
			sk := gen.GenSecretKeyNew()
			rlk := gen.GenRelinearizationKeyNew(sk)
			rot := make([]*rlwe.GaloisKey, 0, 3)
			for _, shift := range []int{32, 64, 128} {
				rot = append(rot, gen.GenGaloisKeyNew(p.GaloisElement(shift), sk, rlwe.EvaluationKeyParameters{LevelQ: &profile.base}))
			}
			enc, encr := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk)
			makeCT := func(v []complex128, level int, scale rlwe.Scale) *rlwe.Ciphertext {
				pt := ckks.NewPlaintext(p, level)
				pt.Scale = scale
				checkSignedCKKSError(t, enc.Encode(v, pt))
				ct, err := encr.EncryptNew(pt)
				checkSignedCKKSError(t, err)
				return ct
			}
			gapCT := makeCT(gap, profile.base+6, plan.gapScale)
			values := featurePanelInput{difference: makeCT(d, profile.base+2, rlwe.NewScale(uint64(1<<33))),
				mean: makeCT(mean, profile.base, p.DefaultScale())}
			trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(rlk, rot...))}
			eval := polynomial.NewEvaluator(p, trace.Evaluator)
			eval.Evaluator.Evaluator = trace
			out, err := sharedWeightedTail(trace, eval, p, plan, gapCT, values, nil)
			checkSignedCKKSError(t, err)
			row, _, err := projectionIngressDecoded(t, p, enc, rlwe.NewDecryptor(p, sk), out, profile.base, p.DefaultScale(), func(i int) (complex128, bool) {
				return want[i%terminalAttentionLanes], i < terminalAttentionLanes
			})
			checkSignedCKKSError(t, err)
			if row.Slots != terminalAttentionLanes || row.MaxError > 1e-3 {
				t.Fatalf("output offset %d complex error %.9g", profile.base, row.MaxError)
			}
			trace.DropLevel(values.difference, 1)
			if _, err := sharedWeightedTail(trace, eval, p, plan, gapCT, values, nil); err == nil {
				t.Fatal("accepted an input one level below its value contract")
			}
			t.Logf("Q%d shared weighted output max complex error %.9g", profile.base, row.MaxError)
		})
	}
}
