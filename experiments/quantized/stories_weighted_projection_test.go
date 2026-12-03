package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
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

const projectionWeighted = "weighted_split"

type weightedProjectionPlan struct {
	low, high                    polynomial.PolynomialVector
	gapScale, lowScale, t32Scale rlwe.Scale
}

type weightedProjectionStage struct {
	name  string
	ct    *rlwe.Ciphertext
	level int
	scale rlwe.Scale
}

type weightedProjectionPacket struct {
	projectionIngressPacket
	Stages map[string]featurePanelResult `json:"stage_diagnostics,omitempty"`
}

type weightedProjectionArm struct {
	Name       string                   `json:"arm"`
	Q          []uint64                 `json:"q"`
	InputCaps  []int                    `json:"input_caps"`
	SwitchCaps []int                    `json:"switch_caps"`
	KeyModel   []int64                  `json:"key_coefficient_bytes"`
	Keys       terminalAttentionWire    `json:"key_bank"`
	Relin      terminalAttentionWire    `json:"relinearization_key"`
	Galois     []terminalAttentionWire  `json:"galois_keys"`
	KeyCPU     int64                    `json:"key_issuance_process_cpu_ns"`
	KeyWall    int64                    `json:"key_issuance_wall_ns"`
	Warmup     weightedProjectionPacket `json:"warmup"`
	Packet     weightedProjectionPacket `json:"packet"`
}

// After five squarings of the Q6 gap, T32 has the prescribed scale at Q1.
func weightedProjectionGapScale(q []uint64, t32Scale rlwe.Scale) rlwe.Scale {
	product := new(big.Int).SetUint64(t32Scale.Uint64())
	for level := 2; level <= 6; level++ {
		power := new(big.Int).Exp(new(big.Int).SetUint64(q[level]), big.NewInt(1<<(level-2)), nil)
		product.Mul(product, power)
	}
	scale := new(big.Float).SetPrec(256).SetInt(product)
	for i := 0; i < 5; i++ {
		scale.Sqrt(scale)
	}
	return rlwe.NewScale(scale)
}

func weightedProjectionPolynomials(t *testing.T, original polynomial.PolynomialVector) (polynomial.PolynomialVector, polynomial.PolynomialVector) {
	t.Helper()
	low, high := make([]bignum.Polynomial, len(original.Value)), make([]bignum.Polynomial, len(original.Value))
	for head, poly := range original.Value {
		coeffs := make([]*big.Float, len(poly.Coeffs))
		for j, c := range poly.Coeffs {
			coeffs[j] = new(big.Float).SetPrec(256).Set(c[0])
		}
		lift := bignum.NewPolynomial(bignum.Chebyshev, coeffs, &poly.Interval)
		lift.IsOdd, lift.IsEven = true, false
		high[head], low[head] = lift.Factorize(32)
	}
	l, err := polynomial.NewPolynomialVector(low, original.Mapping)
	checkSignedCKKSError(t, err)
	h, err := polynomial.NewPolynomialVector(high, original.Mapping)
	checkSignedCKKSError(t, err)
	if l.Depth() != 5 || h.Depth() != 4 {
		t.Fatal("weighted P47 branch depths changed")
	}
	return l, h
}

// The B154 issuer hardcodes full-prefix caps. The same slots and public
// F20/F13 operands are issued directly at the two weighted-prefix caps.
func weightedProjectionPrepare(t *testing.T, p ckks.Parameters, rows []projectionIngressRow, radii []int,
	encoder *ckks.Encoder, encryptor *rlwe.Encryptor, gapScale rlwe.Scale,
) ([]string, []*rlwe.Ciphertext) {
	t.Helper()
	ready := func(values any, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	query, k0, k1 := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
	u, v := make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
	for i := range query {
		row := &rows[(i%terminalAttentionLanes)%len(rows)]
		h, f := i/terminalAttentionLanes%oddGapHeads, i/projectionStride
		query[i] = math.Ldexp(float64(row.Query[h][f%8]), -20) / float64(radii[h])
		k0[i] = math.Ldexp(float64(row.Previous[h][f%8]), -20)
		k1[i] = math.Ldexp(float64(row.Current[h][f%8]), -20)
		encode := func(m [attentionFeatures]int64) complex128 {
			return complex(math.Ldexp(float64(m[f]), -13), math.Ldexp(float64(m[f+complexPanelWidth]), -13))
		}
		u[i], v[i] = encode(row.terminal.U[h]), encode(row.terminal.V[h])
	}
	keyScale, valScale := rlwe.NewScale(p.Q()[7]), rlwe.NewScale(uint64(1<<33))
	return []string{"query", "previous_key", "current_key", "previous_value", "current_value"}, []*rlwe.Ciphertext{
		ready(query, 7, gapScale), ready(k0, 7, keyScale), ready(k1, 7, keyScale), ready(u, 2, valScale), ready(v, 2, valScale),
	}
}

func weightedProjectionTail(trace *oddGapTrace, eval *polynomial.Evaluator, plan weightedProjectionPlan,
	p ckks.Parameters, gap *rlwe.Ciphertext, values featurePanelInput, stages *[]weightedProjectionStage,
) (*rlwe.Ciphertext, error) {
	stage := func(name string, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) error {
		if err := projectionIngressMeta(p, ct, level, scale); err != nil {
			return fmt.Errorf("%s level=%d scale=%.12g: %w", name, ct.Level(), ct.Scale.Log2(), err)
		}
		if stages != nil {
			*stages = append(*stages, weightedProjectionStage{name, ct, level, scale})
		}
		return nil
	}
	if err := stage("gap", gap, 6, plan.gapScale); err != nil {
		return nil, err
	}
	basis := commonpoly.NewPowerBasis(gap, bignum.Chebyshev)
	if err := basis.GenPower(32, false, trace); err != nil {
		return nil, fmt.Errorf("T32: %w", err)
	}
	t32 := basis.Value[32]
	if err := stage("t32", t32, 1, plan.t32Scale); err != nil {
		return nil, err
	}
	mergeScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[1]))
	highScale := mergeScale.Mul(rlwe.NewScale(p.Q()[2])).Div(values.difference.Scale.Mul(t32.Scale))
	high, err := eval.EvaluateFromPowerBasis(basis, plan.high, highScale)
	if err != nil {
		return nil, fmt.Errorf("H15: %w", err)
	}
	if err := stage("high", high, 2, highScale); err != nil {
		return nil, err
	}
	weightedHigh, err := trace.MulRelinNew(high, values.difference)
	if err != nil {
		return nil, fmt.Errorf("D*H15: %w", err)
	}
	if err := trace.Rescale(weightedHigh, weightedHigh); err != nil {
		return nil, fmt.Errorf("D*H15 rescale: %w", err)
	}
	if err := stage("weighted_high", weightedHigh, 1, mergeScale.Div(t32.Scale)); err != nil {
		return nil, err
	}
	low, err := eval.EvaluateFromPowerBasis(basis, plan.low, plan.lowScale)
	if err != nil {
		return nil, fmt.Errorf("L31: %w", err)
	}
	if err := stage("low", low, 1, plan.lowScale); err != nil {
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
	if l.Level() != 1 || h.Level() != 1 || l.Degree() != 2 || h.Degree() != 2 ||
		!l.Scale.InDelta(mergeScale, 100) || !h.Scale.InDelta(mergeScale, 100) {
		return nil, fmt.Errorf("Q1 merge mismatch: L%d/%.12g and L%d/%.12g", l.Level(), l.Scale.Log2(), h.Level(), h.Scale.Log2())
	}
	// Remove only the sub-2^-100 mismatch of the two floating scale tags.
	l.Scale, h.Scale = mergeScale, mergeScale
	if err := trace.Add(l, h, l); err != nil {
		return nil, fmt.Errorf("Q1 merge: %w", err)
	}
	if err := trace.Relinearize(l, l); err != nil {
		return nil, fmt.Errorf("shared merge relinearization: %w", err)
	}
	if err := trace.Rescale(l, l); err != nil {
		return nil, fmt.Errorf("shared merge rescale: %w", err)
	}
	if err := trace.Add(l, values.mean, l); err != nil {
		return nil, fmt.Errorf("add public-coordinate mean: %w", err)
	}
	return l, projectionIngressFold(trace, l, []int{32, 64, 128})
}

func weightedProjectionCheb(coefficients []float64, x float64) float64 {
	prev, next, y := 1.0, x, coefficients[0]
	for _, c := range coefficients[1:] {
		y += c * next
		prev, next = next, 2*x*next-prev
	}
	return y
}

func weightedProjectionMeasure(t *testing.T, p ckks.Parameters, plan weightedProjectionPlan, rows []projectionIngressRow, archive oddGapArchive,
	encoder *ckks.Encoder, encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor, trace *oddGapTrace, keepStages bool,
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
	if keepStages {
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
		if values, err = projectionIngressValues(trace, input[3], input[4]); err == nil {
			trace.DropLevel(values.mean, values.mean.Level())
		}
		r.ValueCPU = mvbCPU(t) - valueCPU
		if err == nil {
			tailCPU := mvbCPU(t)
			output, err = weightedProjectionTail(trace, eval, plan, p, gap, values, capture)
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
	inputSlot := func(i int) (*projectionIngressRow, int, int, float64) {
		row := &rows[(i%terminalAttentionLanes)%len(rows)]
		h, f := i/terminalAttentionLanes%oddGapHeads, i/projectionStride
		x := math.Ldexp(float64(row.Gap[h]), -40) / float64(archive.Selected.Radii[h])
		return row, h, f, x
	}
	if gap != nil {
		var gapErr error
		r.Gap, _, gapErr = projectionIngressDecoded(t, p, encoder, decryptor, gap, 6, plan.gapScale, func(i int) (complex128, bool) {
			_, _, _, x := inputSlot(i)
			return complex(x, 0), true
		})
		if gapErr != nil || r.Gap.Slots != p.MaxSlots() || r.Gap.MaxError > 1e-5 {
			r.Failure = fmt.Sprintf("gap failed at slot %d with error %.9g: %v", r.Gap.Worst.Slot, r.Gap.MaxError, gapErr)
			return r
		}
	}
	for _, stage := range stages {
		if stage.name == "gap" {
			continue
		}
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
		reference := func(i int) (complex128, bool) {
			row, h, f, x := inputSlot(i)
			if stage.name == "t32" {
				return complex(math.Cos(32*math.Acos(x)), 0), true
			}
			y := complex(weightedProjectionCheb(coeffs[h], x), 0)
			if stage.name == "weighted_high" {
				u, v := row.terminal.U[h], row.terminal.V[h]
				y *= complex(math.Ldexp(float64(u[f]-v[f]), -13), math.Ldexp(float64(u[f+complexPanelWidth]-v[f+complexPanelWidth]), -13))
			}
			return y, true
		}
		observation, _, diagErr := projectionIngressDecoded(t, p, encoder, decryptor, stage.ct, stage.level, stage.scale, reference)
		observation.Wire.Operation = stage.name
		if r.Stages == nil {
			r.Stages = make(map[string]featurePanelResult)
		}
		r.Stages[stage.name] = observation
		if diagErr != nil || observation.Slots != p.MaxSlots() {
			r.Failure = fmt.Sprintf("%s diagnostic: %v", stage.name, diagErr)
			return r
		}
	}
	if err != nil {
		r.Failure = err.Error()
		return r
	}
	var diagnostic featurePanelResult
	diagnostic, r.MaxComponent, err = projectionIngressDecoded(t, p, encoder, decryptor, output, 0, p.DefaultScale(), func(i int) (complex128, bool) {
		row, h, f, _ := inputSlot(i)
		return complex(row.terminal.Target[f], row.terminal.Target[complexPanelWidth+f]), h == 0
	})
	r.Outputs, r.Count = []featurePanelResult{diagnostic}, 2*diagnostic.Slots
	if err != nil || r.Count != terminalAttentionLanes*attentionFeatures || r.MaxComponent > archive.Gate || !r.InputStable {
		r.Failure = fmt.Sprintf("projected output or immutable input failed with error %.9g: %v", r.MaxComponent, err)
		return r
	}
	r.Pass = true
	return r
}

func weightedProjectionBank(t *testing.T, p ckks.Parameters, secret *rlwe.SecretKey, common []*rlwe.GaloisKey,
	r *weightedProjectionArm,
) *rlwe.MemEvaluationKeySet {
	t.Helper()
	startCPU, start := mvbCPU(t), time.Now()
	gen := rlwe.NewKeyGenerator(p)
	cap := p.MaxLevel()
	relin := gen.GenRelinearizationKeyNew(secret)
	rotations := append([]*rlwe.GaloisKey(nil), common...)
	for _, offset := range []int{256, 512, 1024} {
		prefix := cap - 1
		rotations = append(rotations, gen.GenGaloisKeyNew(p.GaloisElement(offset), secret, rlwe.EvaluationKeyParameters{LevelQ: &prefix}))
	}
	r.KeyCPU, r.KeyWall = mvbCPU(t)-startCPU, time.Since(start).Nanoseconds()
	bank := rlwe.NewMemEvaluationKeySet(relin, rotations...)
	r.Keys, r.Relin = terminalAttentionWireRecord(t, "arm_key_bank", bank), terminalAttentionWireRecord(t, "relinearization", relin)
	if relin.LevelQ() != cap || relin.LevelP() != 0 {
		t.Fatal("weighted experiment requires actual relinearization cap")
	}
	r.SwitchCaps, r.KeyModel = []int{relin.LevelQ()}, []int64{int64(2 * p.N() * 8 * (cap + 1) * (cap + 2))}
	for i, offset := range []int{32, 64, 128, 256, 512, 1024} {
		want := 0
		if i >= 3 {
			want = cap - 1
		}
		gk := rotations[i]
		if gk.LevelQ() != want || gk.LevelP() != 0 || gk.GaloisElement != p.GaloisElement(offset) {
			t.Fatalf("wrong rotation or cap at shift %d", offset)
		}
		r.SwitchCaps = append(r.SwitchCaps, want)
		r.KeyModel = append(r.KeyModel, int64(2*p.N()*8*(want+1)*(want+2)))
		r.Galois = append(r.Galois, terminalAttentionWireRecord(t, fmt.Sprintf("rotate_%d", offset), gk))
	}
	return bank
}

func TestBatch167WeightedProjection(t *testing.T) {
	archivePath, rosterPath, fixturePath := os.Getenv("MOLLU_B167_B089"), os.Getenv("MOLLU_B167_B132"), os.Getenv("MOLLU_B167_FIXTURE")
	mode, receiptPath := os.Getenv("MOLLU_B167_MODE"), os.Getenv("MOLLU_B167_RECEIPT")
	if archivePath == "" && rosterPath == "" && fixturePath == "" && mode == "" && receiptPath == "" {
		t.Skip("requires the B154 fixture and fresh B167 receipt path")
	}
	if archivePath == "" || rosterPath == "" || fixturePath == "" || receiptPath == "" || (mode != "pilot" && mode != "diagnostic") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong weighted experiment configuration")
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
		t.Fatal("weighted experiment requires the bound B154/B089/B132 projection contract")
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
			t.Fatal("invalid weighted projection geometry")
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
	l, h := weightedProjectionPolynomials(t, vector)
	gate := rlwe.NewScale(2 * q[1])
	plan := weightedProjectionPlan{low: l, high: h, gapScale: weightedProjectionGapScale(q[:8], capped.DefaultScale()), lowScale: gate, t32Scale: capped.DefaultScale()}
	orders := [][]string{{projectionComposed, projectionWeighted}, {projectionWeighted, projectionComposed},
		{projectionComposed, projectionWeighted}, {projectionWeighted, projectionComposed}}
	if mode == "pilot" {
		orders = [][]string{{projectionWeighted}}
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	binaryHash := complexPanelFileHash(t, exe)
	draws := make([][]weightedProjectionArm, len(orders))
	passed := true
	for draw, order := range orders {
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
			if arm == projectionWeighted {
				p, inputCaps = capped, []int{7, 7, 7, 2, 2}
			}
			r := weightedProjectionArm{Name: arm, Q: p.Q(), InputCaps: inputCaps}
			bank := weightedProjectionBank(t, p, secret, common, &r)
			enc, encryptor, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
			measure := func(rows []projectionIngressRow) weightedProjectionPacket {
				trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
				if arm == projectionWeighted {
					return weightedProjectionMeasure(t, p, plan, rows, archive, enc, encryptor, dec, trace, mode == "pilot")
				}
				eval := polynomial.NewEvaluator(p, trace.Evaluator)
				eval.Evaluator.Evaluator = trace
				return weightedProjectionPacket{projectionIngressPacket: projectionIngressMeasure(t, p, arm, rows, archive,
					enc, encryptor, dec, trace, eval, vector, projectionIngressScale(q, gate), gate)}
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
		"schema": "mollu/batch-167/weighted-projection/v1", "mode": mode, "timing_eligibility": "diagnostic",
		"archive_sha256": archiveHash, "roster_sha256": rosterHash, "fixture_sha256": fixtureHash,
		"source_sha256": sources, "binary_sha256": binaryHash, "unchanged_during_execution": unchanged,
		"p": full.P(), "log_n": full.LogN(), "slots": full.MaxSlots(), "gap_log_scale": plan.gapScale.Log2(),
		"t32_log_scale": plan.t32Scale.Log2(), "output_level": 0, "output_log_scale": full.DefaultScale().Log2(), "accuracy_gate": archive.Gate,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"order": orders, "draws": draws, "output_gate": passed,
	}))
	checkSignedCKKSError(t, out.Close())
	if !passed || !unchanged {
		t.Error("failed weighted-projection accuracy, metadata or source stability")
	}
}
