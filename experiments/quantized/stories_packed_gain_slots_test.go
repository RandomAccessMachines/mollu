package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/structs"
)

const packedRealShift = 512

type packedSlotJob struct {
	coefficient, halfSlot, outputSlot int
	gapWord                           int64
}

type packedCarryStats struct {
	Weight      int     `json:"secret_weight"`
	All         int64   `json:"absolute_carry_peak"`
	Selected    int64   `json:"selected_absolute_carry_peak"`
	MaxGapError float64 `json:"maximum_selected_gap_error"`
}

type packedSlotPacket struct {
	Input           []terminalAttentionWire `json:"input"`
	Output          terminalAttentionWire   `json:"output"`
	InputStable     bool                    `json:"input_stable"`
	Selected        int                     `json:"selected"`
	DistinctHalves  [2]int                  `json:"selected_per_half"`
	MergedTolerance float64                 `json:"merged_phase_tolerance"`
	Dense           packedCarryStats        `json:"dense_raise"`
	Sparse          packedCarryStats        `json:"sparse_raise"`
	ReturnError     float64                 `json:"max_return_phase_error_turns"`
	SplitError      float64                 `json:"max_split_error_turns"`
	MergedError     float64                 `json:"max_merged_error_turns"`
	OutsideError    float64                 `json:"max_unselected_slot_magnitude"`
	IssueCPU        int64                   `json:"input_issuance_process_cpu_ns"`
	DotCPU          int64                   `json:"bgv_dot_process_cpu_ns"`
	TraceCPU        int64                   `json:"aligned_trace_process_cpu_ns"`
	LowSwitchCPU    int64                   `json:"low_switch_process_cpu_ns"`
	ReturnCPU       int64                   `json:"center_and_return_process_cpu_ns"`
	DFTCPU          int64                   `json:"split_coeff_to_slots_process_cpu_ns"`
	MergeCPU        int64                   `json:"mask_and_merge_process_cpu_ns"`
	OnlineCPU       int64                   `json:"online_process_cpu_ns"`
	Wall            int64                   `json:"online_wall_ns"`
	Alloc           uint64                  `json:"online_allocated_bytes"`
	GC              uint32                  `json:"online_gc_cycles"`
	Level           int                     `json:"output_level"`
	Scale           float64                 `json:"output_log_scale"`
	Pass            bool                    `json:"gate"`
}

type packedSlotBlock struct {
	Keys              []terminalAttentionWire `json:"published_material"`
	SetUpCPU          int64                   `json:"setup_process_cpu_ns"`
	EncodedMergeBytes int                     `json:"prepared_merge_mask_bytes"`
	Warmup            packedSlotPacket        `json:"warmup"`
	Packet            packedSlotPacket        `json:"packet"`
}

func packedRaiseCentered(r *ring.Ring, words []int64, out ring.Poly) {
	for i, sub := range r.SubRings {
		for j, word := range words {
			out.Coeffs[i][j] = fieldJetResidue(word, sub.Modulus)
		}
	}
	r.NTT(out, out)
}

func packedRaiseKey(p rlwe.ParameterProvider, coeffs []int64) *rlwe.SecretKey {
	s := rlwe.NewSecretKey(p)
	r := p.GetRLWEParameters().RingQP()
	packedRaiseCentered(r.RingQ, coeffs, s.Value.Q)
	if r.RingP != nil {
		packedRaiseCentered(r.RingP, coeffs, s.Value.P)
	}
	r.MForm(s.Value, s.Value)
	return s
}

func packedCenteredPair(t *testing.T, r *ring.Ring, c *rlwe.Ciphertext) [2][]int64 {
	t.Helper()
	if r.Level() != 0 || c.Level() != 0 || c.Degree() != 1 || !c.IsNTT || c.IsMontgomery || c.IsBatched {
		t.Fatal("bad coefficient packet metadata for signed lift")
	}
	var words [2][]int64
	coeff := r.NewPoly()
	for i, v := range c.Value {
		r.INTT(v, coeff)
		words[i] = make([]int64, r.N())
		for j, word := range coeff.Coeffs[0] {
			words[i][j] = centeredPhaseWord(word, r.SubRings[0].Modulus)
		}
	}
	return words
}

func packedExactPhase(words [2][]int64, secret []int64, position int) *big.Int {
	phase := big.NewInt(words[0][position])
	var term big.Int
	for j, sign := range secret {
		index := position - j
		if index < 0 {
			index += len(secret)
			sign = -sign
		}
		term.SetInt64(sign * words[1][index])
		phase.Add(phase, &term)
	}
	return phase
}

func packedCarrierDiagnostics(t *testing.T, p bgv.Parameters, packet *rlwe.Ciphertext,
	key *rlwe.SecretKey, secret []int64, weight int, jobs []packedSlotJob,
) (result packedCarryStats, exact []*big.Int) {
	t.Helper()
	result.Weight = weight
	r := p.RingQ()
	q, q1 := p.Q()[0], p.Q()[1]
	qBig := new(big.Int).SetUint64(q)
	inverse := new(big.Int).ModInverse(qBig, new(big.Int).SetUint64(q1)).Uint64()
	words := packedCenteredPair(t, r.AtLevel(0), packet)
	output := rlwe.NewCiphertext(p, 1, 1)
	for j, v := range output.Value {
		packedRaiseCentered(r, words[j], v)
	}
	plain := rlwe.NewDecryptor(p, key).DecryptNew(output)
	r.INTT(plain.Value, plain.Value)
	carry := make([]int64, p.N())
	for i, z := range plain.Value.Coeffs[0] {
		r0 := centeredPhaseWord(z, q)
		difference := (plain.Value.Coeffs[1][i] + q1 - fieldJetResidue(r0, q1)) % q1
		carry[i] = centeredPhaseWord(ring.BRed(difference, inverse, q1, r.SubRings[1].BRedConstant), q1)
		result.All = max(result.All, carry[i], -carry[i])
	}
	if 2*result.All > int64(weight+1) {
		t.Fatal("the lifted phase violates the deterministic carry bound")
	}
	for _, job := range jobs {
		i := job.coefficient
		r0 := centeredPhaseWord(plain.Value.Coeffs[0][i], q)
		z := new(big.Int).Mul(qBig, big.NewInt(carry[i]))
		z.Add(z, big.NewInt(r0))
		if z.Cmp(packedExactPhase(words, secret, i)) != 0 {
			t.Fatal("carry disagrees with the independent signed negacyclic sum")
		}
		exact = append(exact, z)
		result.Selected = max(result.Selected, carry[i], -carry[i])
		result.MaxGapError = max(result.MaxGapError, math.Abs(64*float64(r0)/float64(q)-math.Ldexp(float64(job.gapWord), -40)))
	}
	return
}

func packedReturnRow(t *testing.T, p ckks.Parameters, sparse, dense *rlwe.SecretKey) rlwe.VectorQP {
	t.Helper()
	r := p.RingQP()
	row := rlwe.NewVectorQP(p, 2, p.MaxLevel(), 0)
	metadata := &rlwe.MetaData{CiphertextMetaData: rlwe.CiphertextMetaData{IsNTT: true, IsMontgomery: true}}
	checkSignedCKKSError(t, rlwe.NewEncryptor(p, dense).EncryptZero(rlwe.Element[ringqp.Poly]{Value: structs.Vector[ringqp.Poly](row), MetaData: metadata}))
	payload := r.RingQ.NewPoly()
	r.RingQ.MulScalar(sparse.Value.Q, p.P()[0], payload)
	r.RingQ.Add(row[0].Q, payload, row[0].Q)
	return row
}

func packedReturn(t *testing.T, p ckks.Parameters, c *rlwe.Ciphertext, row rlwe.VectorQP, eval *ckks.Evaluator) *rlwe.Ciphertext {
	t.Helper()
	r := p.RingQP()
	words := packedCenteredPair(t, r.RingQ.AtLevel(0), c)
	digit, product := r.NewPoly(), r.NewPoly()
	packedRaiseCentered(r.RingQ, words[1], digit.Q)
	packedRaiseCentered(r.RingP, words[1], digit.P)
	out := ckks.NewCiphertext(p, 1, p.MaxLevel())
	for i, value := range row {
		r.MulCoeffsMontgomery(digit, value, product)
		eval.ModDownQPtoQNTT(p.MaxLevel(), p.MaxLevelP(), product.Q, product.P, out.Value[i])
	}
	packedRaiseCentered(r.RingQ, words[0], product.Q)
	r.RingQ.Add(out.Value[0], product.Q, out.Value[0])
	return out
}

func packedSlotJobs(n, shift int, groups []phaseGroup, labels []int) ([]packedSlotJob, [2]int) {
	slots := n / 2
	logSlots := bits.Len(uint(slots)) - 1
	jobs, split := []packedSlotJob{}, [2]int{}
	for g, group := range groups {
		for j, word := range group.Targets {
			coefficient := 16*labels[j] + g
			half, lane := coefficient/slots, coefficient%slots
			halfSlot := int(bits.Reverse64(uint64(lane)) >> (64 - logSlots))
			jobs = append(jobs, packedSlotJob{coefficient, halfSlot, (halfSlot + half*shift) % slots, word})
			split[half]++
		}
	}
	return jobs, split
}

func packedShift(n int, jobs []packedSlotJob) int {
	for shift := packedRealShift / (16384 / n); shift < n/2; shift++ {
		seen := make(map[int]bool, len(jobs))
		for _, job := range jobs {
			seen[(job.halfSlot+job.coefficient/(n/2)*shift)%(n/2)] = true
		}
		if len(seen) == len(jobs) {
			return shift
		}
	}
	return 0
}

func packedCKKSProfile(t *testing.T, logN, levels int) ckks.Parameters {
	t.Helper()
	gen := ring.NewNTTFriendlyPrimesGenerator(40, 2<<14)
	q, err := gen.NextDownstreamPrimes(levels)
	checkSignedCKKSError(t, err)
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: logN, Q: append([]uint64{gainIngress.Q0}, q...),
		P: []uint64{alignedPhaseP}, LogDefaultScale: 39})
	checkSignedCKKSError(t, err)
	return p
}

func packedCTS(p ckks.Parameters) dft.MatrixLiteral {
	scale := new(big.Float).SetPrec(128).Quo(big.NewFloat(p.DefaultScale().Float64()), new(big.Float).SetUint64(p.Q()[0]))
	return dft.MatrixLiteral{Type: dft.HomomorphicEncode, Format: dft.SplitRealAndImag, LogSlots: p.LogMaxSlots(),
		LevelQ: p.MaxLevel(), LevelP: 0, Levels: []int{1, 1, 1}, Scaling: scale}
}

func packedCaps(p ckks.Parameters, m dft.Matrix, shift int) map[uint64]int {
	caps := make(map[uint64]int)
	level, i := m.LevelQ, 0
	for _, count := range m.Levels {
		for range count {
			for _, key := range m.Matrices[i].GaloisElements(p) {
				if key != 1 {
					caps[key] = max(caps[key], level)
				}
			}
			i++
		}
		level -= p.LevelsConsumedPerRescaling()
	}
	for _, k := range []uint64{p.GaloisElementForComplexConjugation(), p.GaloisElement(-shift)} {
		if k != 1 {
			caps[k] = max(caps[k], level)
		}
	}
	return caps
}

func packedMasks(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, level int, jobs []packedSlotJob) [2]*rlwe.Plaintext {
	t.Helper()
	var masks [2]*rlwe.Plaintext
	for i := range masks {
		values := make([]float64, p.MaxSlots())
		for _, job := range jobs {
			if job.coefficient/p.MaxSlots() == i {
				values[job.outputSlot] = 1
			}
		}
		masks[i] = ckks.NewPlaintext(p, level)
		masks[i].Scale = rlwe.NewScale(p.Q()[level])
		checkSignedCKKSError(t, encoder.Encode(values, masks[i]))
	}
	return masks
}

func packedMerge(t *testing.T, ev *ckks.Evaluator, realCT, imagCT *rlwe.Ciphertext, shift int, masks [2]*rlwe.Plaintext) *rlwe.Ciphertext {
	t.Helper()
	a, err := ev.MulNew(realCT, masks[0])
	checkSignedCKKSError(t, err)
	b, err := ev.RotateNew(imagCT, -shift)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Mul(b, masks[1], b))
	checkSignedCKKSError(t, ev.Add(a, b, a))
	checkSignedCKKSError(t, ev.Rescale(a, a))
	return a
}

func packedSlotErrors(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, dec *rlwe.Decryptor,
	raised, realCT, imagCT, merged *rlwe.Ciphertext, jobs []packedSlotJob, exact []*big.Int,
) (returnError, splitError, mergedError, outsideError float64) {
	t.Helper()
	decode := func(c *rlwe.Ciphertext) []complex128 {
		x := make([]complex128, p.MaxSlots())
		checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(c), x))
		return x
	}
	read := [2][]complex128{decode(realCT), decode(imagCT)}
	output := decode(merged)
	seen := make([]bool, p.MaxSlots())
	q := new(big.Int).SetUint64(p.Q()[0])
	returnPoly := dec.DecryptNew(raised).Value
	rq := p.RingQ().AtLevel(raised.Level())
	rq.INTT(returnPoly, returnPoly)
	returnStorage := make([]big.Int, p.N())
	returnWords := make([]*big.Int, p.N())
	for i := range returnWords {
		returnWords[i] = &returnStorage[i]
	}
	rq.PolyToBigintCentered(returnPoly, 1, returnWords)
	for k, job := range jobs {
		phase, _ := new(big.Rat).SetFrac(exact[k], q).Float64()
		residual := new(big.Int).Sub(returnWords[job.coefficient], exact[k])
		turns, _ := new(big.Rat).SetFrac(residual, q).Float64()
		returnError = max(returnError, math.Abs(turns))
		if seen[job.outputSlot] {
			t.Fatal("duplicate final slot")
		}
		seen[job.outputSlot] = true
		splitError = max(splitError, cmplx.Abs(read[job.coefficient/p.MaxSlots()][job.halfSlot]-complex(phase, 0)))
		mergedError = max(mergedError, cmplx.Abs(output[job.outputSlot]-complex(phase, 0)))
	}
	for i, z := range output {
		if !seen[i] {
			outsideError = max(outsideError, cmplx.Abs(z))
		}
	}
	return
}

func packedSlotSize(p ckks.Parameters, caps map[uint64]int) int {
	// Galois metadata, gadget base, and outer row vector use four words.
	// Each row stores a digit vector and a two-component vector. Each
	// component has two polynomial headers and Q plus one P limbs.
	total := 0
	for _, level := range caps {
		rows := level + 1
		rowBytes := 16 + 2*(16+(rows+1)*(p.N()*8+8))
		total += 32 + rows*rowBytes
	}
	return total
}

func TestPackedCenteredLiftRepresentatives(t *testing.T) {
	p := packedCKKSProfile(t, 10, 1)
	q, q1 := p.Q()[0], p.Q()[1]
	low := p.RingQ().AtLevel(0)
	c := rlwe.NewCiphertext(p, 1, 0)
	c.IsBatched = false
	for _, v := range c.Value {
		copy(v.Coeffs[0], []uint64{0, q / 2, q/2 + 1, q - 1})
		low.NTT(v, v)
	}
	words := packedCenteredPair(t, low, c)
	for _, component := range words {
		if !slices.Equal(component[:4], []int64{0, int64(q / 2), -int64(q / 2), -1}) {
			t.Fatal("incorrect centered representative at the odd modulus midpoint")
		}
		out := p.RingQ().NewPoly()
		packedRaiseCentered(p.RingQ(), component, out)
		p.RingQ().INTT(out, out)
		if !slices.Equal(out.Coeffs[1][:4], []uint64{0, (q / 2) % q1, q1 - (q/2)%q1, q1 - 1}) {
			t.Fatal("incorrect signed representative in second limb")
		}
	}
}

func TestBatch165PackedGainSlots(t *testing.T) {
	fixturePath, receipt, mode := os.Getenv("MOLLU_B165_FIXTURE"), os.Getenv("MOLLU_B165_RECEIPT"), os.Getenv("MOLLU_B165_MODE")
	if fixturePath == "" && receipt == "" && mode == "" {
		t.Skip("requires the common B154 projection fixture and a fresh receipt path")
	}
	if fixturePath == "" || receipt == "" || (mode != "small" && mode != "diagnostic") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong packed-slot trial configuration")
	}
	var fixture projectionIngressFixture
	bound := oddGapLoad(t, fixturePath, &fixture)
	if bound != projectionFixtureSHA || len(fixture.Pairs) != 32 {
		t.Fatal("unbound B165 fixture")
	}
	logN, lanes, count := 14, 32, 4
	if mode == "small" {
		logN, lanes, count = 10, 6, 1
	}
	source, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logN, Q: []uint64{gainIngress.Q0, alignedPhaseQ1},
		P: []uint64{alignedPhaseP}, PlaintextModulus: gainIngress.T})
	checkSignedCKKSError(t, err)
	low, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: logN, Q: []uint64{gainIngress.Q0}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	p := packedCKKSProfile(t, logN, 4)
	dftSpec := packedCTS(p)
	labels := phaseLabels(p.N())
	jobCounts := make([]phaseGroup, (8*lanes+len(labels)-1)/len(labels))
	for i := range jobCounts {
		jobCounts[i].Targets = make([]int64, min(len(labels), 8*lanes-i*len(labels)))
	}
	geometry, halves := packedSlotJobs(p.N(), 0, jobCounts, labels)
	shift := packedShift(p.N(), geometry)
	if shift <= 0 {
		t.Fatal("no disjoint merge shift")
	}
	geometry, _ = packedSlotJobs(p.N(), shift, jobCounts, labels)
	encoder := ckks.NewEncoder(p)
	matrixStart := mvbCPU(t)
	matrix, err := dft.NewMatrixFromLiteral(p, dftSpec, encoder)
	checkSignedCKKSError(t, err)
	masks := packedMasks(t, p, encoder, p.MaxLevel()-dftSpec.Depth(true), geometry)
	matrixCPU := mvbCPU(t) - matrixStart
	preparedDiagonalBytes := 0
	for _, factor := range matrix.Matrices {
		for _, diagonal := range factor.Vec {
			preparedDiagonalBytes += diagonal.BinarySize()
		}
	}
	caps := packedCaps(p, matrix, shift)
	deep := packedCKKSProfile(t, logN, 20)
	deepCaps := make(map[uint64]int, len(caps))
	for id, level := range caps {
		deepCaps[id] = level + deep.MaxLevel() - p.MaxLevel()
	}
	deepBytes := packedSlotSize(deep, deepCaps)
	monomials := ingressMonomials{}
	rq := source.RingQ().AtLevel(0)
	for j := range monomials.splices {
		monomials.twists[0][j] = ingressMonomial(rq, j-7)
		monomials.twists[1][j] = ingressMonomial(rq, j*(1+3*source.N()/2)-7)
	}
	g, h := uint64(1+source.N()), uint64(1+source.N()/2)
	fileName := "stories_packed_gain_slots_test.go"
	snapshot := func() map[string]string {
		hashes := complexPanelSourceHashes(t)
		for _, name := range []string{fileName, "stories_aligned_torus_test.go", "stories_packed_gain_ingress_test.go"} {
			hashes[name] = complexPanelFileHash(t, name)
		}
		return hashes
	}
	beforeSource := snapshot()
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	binaryHash := complexPanelFileHash(t, binary)
	blocks := make([]packedSlotBlock, count)
	for keyDraw := range blocks {
		runtime.GC()
		block := &blocks[keyDraw]
		prep := mvbCPU(t)
		sourceKG := rlwe.NewKeyGenerator(source)
		sourceSK, sparseSK := sourceKG.GenSecretKeyNew(), sourceKG.GenSecretKeyWithHammingWeightNew(32)
		denseCoeff, denseWeight := phaseSecret(t, rq, sourceSK)
		sparseCoeff, sparseWeight := phaseSecret(t, rq, sparseSK)
		base := 0
		relin := sourceKG.GenRelinearizationKeyNew(sourceSK)
		traceKeys := sourceKG.GenGaloisKeysNew([]uint64{g, h}, sourceSK, rlwe.EvaluationKeyParameters{LevelQ: &base})
		sourceEval := bgv.NewEvaluator(source, rlwe.NewMemEvaluationKeySet(relin, traceKeys...))
		decomp := 21
		lowKS := rlwe.NewKeyGenerator(low).GenEvaluationKeyNew(packedRaiseKey(low, denseCoeff), packedRaiseKey(low, sparseCoeff),
			rlwe.EvaluationKeyParameters{BaseTwoDecomposition: &decomp})
		lowEval := rlwe.NewEvaluator(low, nil)
		denseCKKS := packedRaiseKey(p, denseCoeff)
		highRow := packedReturnRow(t, p, packedRaiseKey(p, sparseCoeff), denseCKKS)
		keys := make([]*rlwe.GaloisKey, 0, len(caps))
		kg := rlwe.NewKeyGenerator(p)
		for _, id := range slices.Sorted(maps.Keys(caps)) {
			level := caps[id]
			keys = append(keys, kg.GenGaloisKeyNew(id, denseCKKS, rlwe.EvaluationKeyParameters{LevelQ: &level}))
		}
		eval := ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(nil, keys...))
		dftEval := dft.NewEvaluator(p, eval)
		block.SetUpCPU = mvbCPU(t) - prep
		block.Keys = []terminalAttentionWire{terminalAttentionWireRecord(t, "bgv_relin", relin),
			terminalAttentionWireRecord(t, "low_dense_to_sparse_q0", lowKS), terminalAttentionWireRecord(t, "one_row_sparse_to_dense_qp", highRow)}
		for i, key := range traceKeys {
			block.Keys = append(block.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("bgv_trace_%d", i), key))
		}
		keyBytes := 0
		for _, key := range keys {
			keyBytes += key.BinarySize()
			block.Keys = append(block.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("ckks_galois_%d_q%d", key.GaloisElement, key.LevelQ()), key))
		}
		block.EncodedMergeBytes = masks[0].BinarySize() + masks[1].BinarySize()
		if predicted := packedSlotSize(p, caps); keyBytes != predicted {
			t.Fatalf("key size prediction mismatch actual %d predicted %d", keyBytes, predicted)
		}
		issuer := rlwe.NewEncryptor(source, sourceSK)
		sourceEncoder := bgv.NewEncoder(source)
		decryptor := rlwe.NewDecryptor(p, denseCKKS)
		run := func(rows []projectionIngressRow) packedSlotPacket {
			packet := packedSlotPacket{DistinctHalves: halves, MergedTolerance: 1e-6, InputStable: true}
			cpu := mvbCPU(t)
			groups := phaseGroups(t, source, sourceEncoder, issuer, rows, lanes, labels)
			packet.IssueCPU = mvbCPU(t) - cpu
			jobs, _ := packedSlotJobs(p.N(), shift, groups, labels)
			packet.Selected = len(jobs)
			for _, group := range groups {
				for _, input := range group.Inputs {
					packet.Input = append(packet.Input, terminalAttentionWireRecord(t, "dot_operand", input))
				}
			}
			var prev, next runtime.MemStats
			runtime.ReadMemStats(&prev)
			begin, wall := mvbCPU(t), time.Now()
			dots := make([]*rlwe.Ciphertext, len(groups))
			for j, group := range groups {
				dots[j], err = phaseDot(sourceEval, group)
				checkSignedCKKSError(t, err)
			}
			checkpoint := mvbCPU(t)
			packet.DotCPU = checkpoint - begin
			aligned := fusedIngressDots(t, source, sourceEval, dots, g, h, monomials)
			for _, component := range aligned.Value {
				rq.MulScalar(component, fieldJetResidue(-gainIngress.R/4, gainIngress.Q0), component)
			}
			packet.TraceCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			sparsePacket := rlwe.NewCiphertext(low, 1, 0)
			checkSignedCKKSError(t, lowEval.ApplyEvaluationKey(aligned, lowKS, sparsePacket))
			packet.LowSwitchCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			raised := packedReturn(t, p, sparsePacket, highRow, eval)
			packet.ReturnCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			realCT, imagCT, err := dftEval.CoeffsToSlotsNew(raised, matrix)
			checkSignedCKKSError(t, err)
			packet.DFTCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			merged := packedMerge(t, eval, realCT, imagCT, shift, masks)
			packet.MergeCPU = mvbCPU(t) - checkpoint
			packet.OnlineCPU, packet.Wall = mvbCPU(t)-begin, time.Since(wall).Nanoseconds()
			runtime.ReadMemStats(&next)
			packet.Alloc, packet.GC = next.TotalAlloc-prev.TotalAlloc, next.NumGC-prev.NumGC
			packet.Dense, _ = packedCarrierDiagnostics(t, source, aligned, sourceSK, denseCoeff, denseWeight, jobs)
			var exact []*big.Int
			packet.Sparse, exact = packedCarrierDiagnostics(t, source, sparsePacket, sparseSK, sparseCoeff, sparseWeight, jobs)
			packet.ReturnError, packet.SplitError, packet.MergedError, packet.OutsideError = packedSlotErrors(t, p, encoder, decryptor, raised, realCT, imagCT, merged, jobs, exact)
			packet.Output = terminalAttentionWireRecord(t, "masked_lifted_slots", merged)
			packet.Level, packet.Scale = merged.Level(), merged.Scale.Log2()
			for i, group := range groups {
				for j, input := range group.Inputs {
					packet.InputStable = packet.InputStable && packet.Input[3*i+j] == terminalAttentionWireRecord(t, "dot_operand", input)
				}
			}
			packet.Pass = packet.InputStable && packet.Selected == 8*lanes && packet.Sparse.MaxGapError <= 1.0/8192 &&
				packet.Level == p.MaxLevel()-dftSpec.Depth(true)-1 && merged.Scale.InDelta(p.DefaultScale(), 63) &&
				packet.ReturnError <= packet.MergedTolerance && packet.SplitError <= packet.MergedTolerance &&
				packet.MergedError <= packet.MergedTolerance && packet.OutsideError <= packet.MergedTolerance
			return packet
		}
		block.Warmup, block.Packet = run([]projectionIngressRow{fixture.Warmup}), run(fixture.Pairs[:lanes])
		t.Logf("draw=%d gate=%v carry=%d→%d return=%.3g split=%.3g merge=%.3g outside=%.3g dft=%.3f total=%.3f ms",
			keyDraw, block.Packet.Pass, block.Packet.Dense.All, block.Packet.Sparse.All, block.Packet.ReturnError,
			block.Packet.SplitError, block.Packet.MergedError, block.Packet.OutsideError, float64(block.Packet.DFTCPU)/1e6, float64(block.Packet.OnlineCPU)/1e6)
	}
	stable := maps.Equal(beforeSource, snapshot()) && binaryHash == complexPanelFileHash(t, binary)
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	report := json.NewEncoder(out)
	report.SetIndent("", "  ")
	checkSignedCKKSError(t, report.Encode(map[string]any{"schema": "mollu/batch-165/packed-gain-slots/v1", "mode": mode,
		"log_n": logN, "lanes": lanes, "phase_profile": gainIngress, "q": p.Q(), "p": p.P(), "deep_q": deep.Q(),
		"matrix_preparation_process_cpu_ns": matrixCPU, "prepared_diagonal_serialized_size_model": preparedDiagonalBytes,
		"dft_levels": dftSpec.Levels, "galois_caps": caps,
		"deep_galois_caps": deepCaps, "deep_galois_serialized_bytes_model": deepBytes,
		"sparse_weight": 32, "low_base_two": 21, "merge_shift": shift, "fixture_sha256": bound, "source_sha256": beforeSource,
		"binary_sha256": binaryHash, "stable": stable, "argv": os.Args, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"timing_eligibility": "diagnostic", "draws": blocks}))
	checkSignedCKKSError(t, out.Close())
	if !stable {
		t.Fatal("unstable source or binary")
	}
	for _, block := range blocks {
		if !block.Warmup.Pass || !block.Packet.Pass {
			t.Fatal("packed phase or layout gate failed; rejected receipt preserved")
		}
	}
}
