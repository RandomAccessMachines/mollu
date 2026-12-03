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
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type projectionIngressRow struct {
	Tokens   [2]int      `json:"tokens"`
	Query    [8][8]int64 `json:"query_f20"`
	Previous [8][8]int64 `json:"previous_key_f20"`
	Current  [8][8]int64 `json:"current_key_f20"`
	Gap      [8]int64    `json:"new_gap_f40"`
	terminal terminalAttentionPair
}

type projectionIngressFixture struct {
	Schema     string                 `json:"schema"`
	ArchiveSHA string                 `json:"b089_sha256"`
	RosterSHA  string                 `json:"b132_sha256"`
	Checkpoint string                 `json:"checkpoint_sha256"`
	Warmup     projectionIngressRow   `json:"warmup"`
	Pairs      []projectionIngressRow `json:"pairs"`
}

const (
	projectionPrepared   = "prepared"
	projectionComposed   = "composed"
	projectionStride     = terminalAttentionLanes * oddGapHeads
	projectionFixtureSHA = "a32d08f998e35e368405b1afb7ae37aa8bad6ae88768c0f2c64c1db44203f47b"
)

type projectionIngressPacket struct {
	featurePacketResult
	Gap          featurePanelResult `json:"gap_diagnostic"`
	FoldedHeads  int                `json:"declared_head_coordinate"`
	MaxComponent float64            `json:"max_component_error"`
	DotCPU       int64              `json:"dot_process_cpu_ns"`
	ValueCPU     int64              `json:"value_process_cpu_ns"`
	TailCPU      int64              `json:"tail_process_cpu_ns"`
	Count        int                `json:"checked_output_scalars"`
	InputStable  bool               `json:"input_unchanged"`
}

type projectionIngressArm struct {
	Name   string                  `json:"arm"`
	Warmup projectionIngressPacket `json:"warmup"`
	Packet projectionIngressPacket `json:"packet"`
}

type projectionIngressBlock struct {
	Keys    terminalAttentionWire   `json:"deployed_common_key_bank"`
	Relin   terminalAttentionWire   `json:"relin_key"`
	Galois  []terminalAttentionWire `json:"galois_keys"`
	KeyCPU  int64                   `json:"key_generation_process_cpu_ns"`
	KeyWall int64                   `json:"key_generation_wall_ns"`
	Arms    []projectionIngressArm  `json:"arms"`
}

func projectionIngressScale(q []uint64, target rlwe.Scale) rlwe.Scale {
	product := new(big.Int).SetUint64(target.Uint64())
	for level := 3; level <= 7; level++ {
		power := new(big.Int).Exp(new(big.Int).SetUint64(q[level]), big.NewInt(1<<(level-3)), nil)
		product.Mul(product, power)
	}
	scale := new(big.Float).SetPrec(256).SetInt(product)
	for i := 0; i < 5; i++ {
		scale.Sqrt(scale)
	}
	return rlwe.NewScale(scale)
}

func projectionIngressBind(t *testing.T, row *projectionIngressRow, expected terminalAttentionPair, radii []int) {
	t.Helper()
	if row.Tokens != expected.Tokens {
		t.Fatalf("projection pair %v does not match %v", row.Tokens, expected.Tokens)
	}
	row.terminal = expected
	for h := range row.Query {
		var dot int64
		for i, q := range row.Query[h] {
			k0, k1 := row.Previous[h][i], row.Current[h][i]
			if q <= -1<<27 || q >= 1<<27 || k0 <= -1<<27 || k0 >= 1<<27 || k1 <= -1<<27 || k1 >= 1<<27 {
				t.Fatal("F20 operand outside signed dot bound")
			}
			dot += q * (k0 - k1)
		}
		if dot != row.Gap[h] || dot < -int64(radii[h])<<40 || dot > int64(radii[h])<<40 {
			t.Fatalf("pair %v head %d gap %d != %d or outside polynomial domain", row.Tokens, h, dot, row.Gap[h])
		}
	}
}

func projectionIngressPrepare(t *testing.T, p ckks.Parameters, arm string, rows []projectionIngressRow, radii []int,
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
		if arm == projectionComposed {
			query[i] = math.Ldexp(float64(row.Query[h][f%8]), -20) / float64(radii[h])
			k0[i] = math.Ldexp(float64(row.Previous[h][f%8]), -20)
			k1[i] = math.Ldexp(float64(row.Current[h][f%8]), -20)
		} else {
			query[i] = math.Ldexp(float64(row.Gap[h]), -40) / float64(radii[h])
		}
		encode := func(m [attentionFeatures]int64) complex128 {
			return complex(math.Ldexp(float64(m[f]), -13), math.Ldexp(float64(m[f+complexPanelWidth]), -13))
		}
		u[i], v[i] = encode(row.terminal.U[h]), encode(row.terminal.V[h])
		if arm == projectionPrepared {
			u[i], v[i] = u[i]-v[i], (u[i]+v[i])*0.5
		}
	}
	valScale := rlwe.NewScale(uint64(1 << 33))
	if arm == projectionComposed {
		keyScale := rlwe.NewScale(p.Q()[8])
		return []string{"query", "previous_key", "current_key", "previous_value", "current_value"}, []*rlwe.Ciphertext{
			ready(query, 8, gapScale), ready(k0, 8, keyScale), ready(k1, 8, keyScale), ready(u, 1, valScale), ready(v, 1, valScale),
		}
	}
	return []string{"gap", "difference", "mean"}, []*rlwe.Ciphertext{
		ready(query, 7, gapScale), ready(u, 1, valScale), ready(v, 0, p.DefaultScale()),
	}
}

func projectionIngressMeta(p ckks.Parameters, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) error {
	if ct.Level() != level || ct.Degree() != 1 || !ct.Scale.InDelta(scale, 100) || !ct.IsBatched || !ct.IsNTT ||
		ct.IsMontgomery || ct.LogDimensions != p.LogMaxDimensions() {
		return fmt.Errorf("invalid projection ciphertext metadata at expected level %d", level)
	}
	return nil
}

func projectionIngressFold(trace *oddGapTrace, ct *rlwe.Ciphertext, rotations []int) error {
	for _, shift := range rotations {
		event := oddGapStart(fmt.Sprintf("rotate_%d", shift), ct, nil)
		rotated, err := trace.RotateNew(ct, shift)
		if err = trace.end(event, rotated, err); err != nil {
			return err
		}
		if err := trace.Add(ct, rotated, ct); err != nil {
			return err
		}
	}
	return nil
}

func projectionIngressDot(trace *oddGapTrace, query, previous, current *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	difference, err := trace.SubNew(previous, current)
	if err != nil {
		return nil, err
	}
	dot, err := trace.MulRelinNew(query, difference)
	if err != nil {
		return nil, err
	}
	if err = trace.Rescale(dot, dot); err != nil {
		return nil, err
	}
	return dot, projectionIngressFold(trace, dot, []int{256, 512, 1024})
}

func projectionIngressValues(trace *oddGapTrace, u, v *rlwe.Ciphertext) (featurePanelInput, error) {
	diff, err := trace.SubNew(u, v)
	if err != nil {
		return featurePanelInput{}, err
	}
	mean, err := trace.AddNew(u, v)
	if err != nil {
		return featurePanelInput{}, err
	}
	mean.Scale = mean.Scale.Mul(rlwe.NewScale(2))
	trace.DropLevel(mean, 1)
	return featurePanelInput{difference: diff, mean: mean}, nil
}

func projectionIngressTail(trace *oddGapTrace, eval *polynomial.Evaluator, vector polynomial.PolynomialVector,
	p ckks.Parameters, gateScale rlwe.Scale, gap *rlwe.Ciphertext, values featurePanelInput,
) (*rlwe.Ciphertext, error) {
	gate, err := eval.Evaluate(gap, vector, gateScale)
	if err != nil {
		return nil, err
	}
	if err = projectionIngressMeta(p, gate, 1, gateScale); err != nil {
		return nil, err
	}
	ct, err := trace.MulRelinNew(gate, values.difference)
	if err != nil {
		return nil, err
	}
	if err = trace.Rescale(ct, ct); err != nil {
		return nil, err
	}
	if err = trace.Add(ct, values.mean, ct); err != nil {
		return nil, err
	}
	return ct, projectionIngressFold(trace, ct, []int{32, 64, 128})
}

func projectionIngressDecoded(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, decryptor *rlwe.Decryptor,
	ct *rlwe.Ciphertext, level int, scale rlwe.Scale, expected func(i int) (complex128, bool),
) (featurePanelResult, float64, error) {
	t.Helper()
	name := "gap"
	if level == 0 {
		name = "projected_head_zero"
	}
	result := featurePanelResult{Wire: terminalAttentionWireRecord(t, name, ct), Level: ct.Level(), Degree: ct.Degree(), LogScale: ct.Scale.Log2()}
	if err := projectionIngressMeta(p, ct, level, scale); err != nil {
		return result, 0, err
	}
	decoded := make([]complex128, p.MaxSlots())
	if err := encoder.Decode(decryptor.DecryptNew(ct), decoded); err != nil {
		return result, 0, err
	}
	var component float64
	for i, v := range decoded {
		exact, selected := expected(i)
		d := v - exact
		e := cmplx.Abs(d)
		if math.IsNaN(e) || math.IsInf(e, 0) {
			return result, 0, fmt.Errorf("non-finite value at level %d slot %d", level, i)
		}
		if selected {
			component = max(component, math.Abs(real(d)), math.Abs(imag(d)))
			if result.Slots == 0 || e > result.MaxError {
				result.MaxError, result.Worst = e, attentionSlotWitness{i, [2]float64{real(v), imag(v)}, e}
			}
			result.Slots++
		}
	}
	return result, component, nil
}

func projectionIngressMeasure(t *testing.T, p ckks.Parameters, arm string, rows []projectionIngressRow, archive oddGapArchive,
	encoder *ckks.Encoder, encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor, trace *oddGapTrace,
	eval *polynomial.Evaluator, vector polynomial.PolynomialVector, gapScale, gateScale rlwe.Scale,
) projectionIngressPacket {
	t.Helper()
	var r projectionIngressPacket
	prepCPU, prepStart := mvbCPU(t), time.Now()
	names, input := projectionIngressPrepare(t, p, arm, rows, archive.Selected.Radii, encoder, encryptor, gapScale)
	r.PrepWall, r.PrepCPU = time.Since(prepStart).Nanoseconds(), mvbCPU(t)-prepCPU
	for i, ct := range input {
		r.Prepared = append(r.Prepared, terminalAttentionWireRecord(t, names[i], ct))
	}
	trace.events = nil
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startCPU, start := mvbCPU(t), time.Now()
	gap, values := input[0], featurePanelInput{difference: input[1], mean: input[2]}
	var err error
	if arm == projectionComposed {
		gap, err = projectionIngressDot(trace, input[0], input[1], input[2])
		r.DotCPU = mvbCPU(t) - startCPU
		if err == nil {
			valueCPU := mvbCPU(t)
			values, err = projectionIngressValues(trace, input[3], input[4])
			r.ValueCPU = mvbCPU(t) - valueCPU
		}
	}
	var output *rlwe.Ciphertext
	if err == nil {
		tailCPU := mvbCPU(t)
		output, err = projectionIngressTail(trace, eval, vector, p, gateScale, gap, values)
		r.TailCPU = mvbCPU(t) - tailCPU
	}
	r.Wall, r.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-startCPU
	runtime.ReadMemStats(&after)
	r.Alloc, r.GC, r.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
	r.InputStable = true
	for i, ct := range input {
		r.InputStable = r.InputStable && r.Prepared[i] == terminalAttentionWireRecord(t, names[i], ct)
	}
	if err != nil {
		r.Failure = err.Error()
		return r
	}
	r.Gap, _, err = projectionIngressDecoded(t, p, encoder, decryptor, gap, 7, gapScale, func(i int) (complex128, bool) {
		row := &rows[(i%terminalAttentionLanes)%len(rows)]
		h := i / terminalAttentionLanes % oddGapHeads
		return complex(math.Ldexp(float64(row.Gap[h]), -40)/float64(archive.Selected.Radii[h]), 0), true
	})
	if err != nil || r.Gap.Slots != p.MaxSlots() || r.Gap.MaxError > 1e-5 {
		r.Failure = fmt.Sprintf("gap failed at slot %d with error %.9g: %v", r.Gap.Worst.Slot, r.Gap.MaxError, err)
		return r
	}
	var diagnostic featurePanelResult
	diagnostic, r.MaxComponent, err = projectionIngressDecoded(t, p, encoder, decryptor, output, 0, p.DefaultScale(), func(i int) (complex128, bool) {
		row := &rows[(i%terminalAttentionLanes)%len(rows)]
		f := i / projectionStride
		return complex(row.terminal.Target[f], row.terminal.Target[complexPanelWidth+f]), i/terminalAttentionLanes%oddGapHeads == 0
	})
	r.Outputs, r.Count = []featurePanelResult{diagnostic}, 2*diagnostic.Slots
	if err != nil || r.Count != terminalAttentionLanes*attentionFeatures || r.MaxComponent > archive.Gate || !r.InputStable {
		r.Failure = fmt.Sprintf("projected output or immutable input failed with error %.9g: %v", r.MaxComponent, err)
		return r
	}
	r.Pass = true
	return r
}

func TestBatch154ProjectionIngress(t *testing.T) {
	archivePath, rosterPath, fixturePath := os.Getenv("MOLLU_B154_B089"), os.Getenv("MOLLU_B154_B132"), os.Getenv("MOLLU_B154_FIXTURE")
	mode, receiptPath := os.Getenv("MOLLU_B154_MODE"), os.Getenv("MOLLU_B154_RECEIPT")
	if archivePath == "" && rosterPath == "" && fixturePath == "" && mode == "" && receiptPath == "" {
		t.Skip("requires the B154 public projection fixture and benchmark configuration")
	}
	if archivePath == "" || rosterPath == "" || fixturePath == "" || receiptPath == "" || (mode != "pilot" && mode != "diagnostic") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong B154 experiment configuration")
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var fixture projectionIngressFixture
	archiveHash := oddGapLoad(t, archivePath, &archive)
	rosterHash := oddGapLoad(t, rosterPath, &roster)
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if archiveHash != complexPanelArchiveSHA || rosterHash != complexPanelFixtureSHA || fixtureHash != projectionFixtureSHA || fixture.ArchiveSHA != archiveHash || fixture.RosterSHA != rosterHash ||
		fixture.Schema != "mollu/batch-154/projection-fixture/v1" || len(fixture.Pairs) != terminalAttentionLanes || len(roster.Population) != len(fixture.Pairs) ||
		archive.Gate != 1.0/2000 || fixture.Checkpoint != "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696" {
		t.Fatal("B154 experiment needs the original B089/B132 archives and bound public projections")
	}
	projectionIngressBind(t, &fixture.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range fixture.Pairs {
		projectionIngressBind(t, &fixture.Pairs[i], roster.Population[i], archive.Selected.Radii)
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, RingType: ring.Standard,
		Q: archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+2], P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	if p.MaxSlots() != projectionStride*complexPanelWidth || p.MaxLevel() != 8 || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("invalid composed-prefix geometry")
	}
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < p.MaxSlots(); i++ {
		h := i / terminalAttentionLanes % oddGapHeads
		vector.Mapping[h] = append(vector.Mapping[h], i)
	}
	gateScale := rlwe.NewScale(2 * p.Q()[1])
	gapScale := projectionIngressScale(p.Q(), gateScale)
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	compiledHash := complexPanelFileHash(t, exe)
	orders := [][2]string{{projectionPrepared, projectionComposed}, {projectionComposed, projectionPrepared},
		{projectionPrepared, projectionComposed}, {projectionComposed, projectionPrepared}}
	if mode == "pilot" {
		orders = orders[:1]
	}
	draws := make([]projectionIngressBlock, len(orders))
	success := true
	for index, order := range orders {
		block := &draws[index]
		startCPU, startWall := mvbCPU(t), time.Now()
		generator := rlwe.NewKeyGenerator(p)
		secret := generator.GenSecretKeyNew()
		relin := generator.GenRelinearizationKeyNew(secret)
		var rotations []*rlwe.GaloisKey
		for i, offset := range []int{32, 64, 128, 256, 512, 1024} {
			cap := 0
			if i >= 3 {
				cap = 7
			}
			rotations = append(rotations, generator.GenGaloisKeyNew(p.GaloisElement(offset), secret, rlwe.EvaluationKeyParameters{LevelQ: &cap}))
			if rotations[i].LevelQ() != cap || rotations[i].LevelP() != 0 {
				t.Fatal("wrong rotation key cap")
			}
		}
		if relin.LevelQ() != 8 || relin.LevelP() != 0 {
			t.Fatal("wrong composed relinearization key cap")
		}
		block.KeyWall, block.KeyCPU = time.Since(startWall).Nanoseconds(), mvbCPU(t)-startCPU
		bank := rlwe.NewMemEvaluationKeySet(relin, rotations...)
		block.Keys = terminalAttentionWireRecord(t, "shared_full_bank", bank)
		block.Relin = terminalAttentionWireRecord(t, "relin_q8", relin)
		for i, offset := range []int{32, 64, 128, 256, 512, 1024} {
			block.Galois = append(block.Galois, terminalAttentionWireRecord(t, fmt.Sprintf("rotate_%d", offset), rotations[i]))
		}
		encoder, encryptor, decryptor := ckks.NewEncoder(p), rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
		for _, arm := range order {
			runtime.GC()
			trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
			eval := polynomial.NewEvaluator(p, trace.Evaluator)
			eval.Evaluator.Evaluator = trace
			warm := projectionIngressMeasure(t, p, arm, []projectionIngressRow{fixture.Warmup}, archive, encoder, encryptor, decryptor, trace, eval, vector, gapScale, gateScale)
			packet := projectionIngressMeasure(t, p, arm, fixture.Pairs, archive, encoder, encryptor, decryptor, trace, eval, vector, gapScale, gateScale)
			block.Arms = append(block.Arms, projectionIngressArm{arm, warm, packet})
			success = success && warm.Pass && packet.Pass
			t.Logf("key %d %s online %.3f ms, output %.6g, gap %.6g, warmup=%q, packet=%q", index+1, arm, float64(packet.CPU)/1e6,
				packet.MaxComponent, packet.Gap.MaxError, warm.Failure, packet.Failure)
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && compiledHash == complexPanelFileHash(t, exe)
	out, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-154/projection-ingress/v1", "mode": mode, "archive_sha256": archiveHash, "roster_sha256": rosterHash,
		"fixture_sha256": fixtureHash, "source_sha256": sources, "binary_sha256": compiledHash, "unchanged_during_execution": unchanged,
		"q": p.Q(), "p": p.P(), "log_n": p.LogN(), "slots": p.MaxSlots(), "gap_log_scale": gapScale.Log2(), "gate_log_scale": gateScale.Log2(),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"order": orders, "draws": draws, "output_gate": success,
	}))
	checkSignedCKKSError(t, out.Close())
	if !success || !unchanged {
		t.Error("failed B154 stage check, output accuracy, or source stability")
	}
}
