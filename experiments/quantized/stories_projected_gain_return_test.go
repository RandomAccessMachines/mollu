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
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const projectedResidues = 16

type projectedReturnPacket struct {
	packedSlotPacket
	ProjectionLayers int `json:"logical_projection_slots"`
}

type projectedReturnBlock struct {
	Keys     []terminalAttentionWire `json:"published_material"`
	SetUpCPU int64                   `json:"key_setup_process_cpu_ns"`
	Warmup   projectedReturnPacket   `json:"warmup"`
	Packet   projectedReturnPacket   `json:"packet"`
}

func projectedResidueCoefficients(out, input []int64, secretResidue int) {
	clear(out)
	for g := 0; g < 3; g++ {
		residue := g - secretResidue
		for k := 0; k < len(input); k += projectedResidues {
			j, sign := k+g*4, int64(1)
			if residue < 0 {
				j += projectedResidues
				if j >= len(input) {
					j -= len(input)
					sign = -1
				}
			}
			out[j] = sign * input[k+(residue+projectedResidues)%projectedResidues]
		}
	}
}

func projectedReturnBank(t *testing.T, p ckks.Parameters, sparse []int64, dense *rlwe.SecretKey) [projectedResidues]rlwe.VectorQP {
	t.Helper()
	var bank [projectedResidues]rlwe.VectorQP
	coefficients := make([]int64, p.N())
	for b := range bank {
		for i := 0; i < len(sparse); i += projectedResidues {
			coefficients[i] = sparse[i+b]
		}
		bank[b] = packedReturnRow(t, p, packedRaiseKey(p, coefficients), dense)
	}
	return bank
}

func projectedReturn(t *testing.T, p ckks.Parameters, input *rlwe.Ciphertext,
	bank [projectedResidues]rlwe.VectorQP, eval *ckks.Evaluator,
) *rlwe.Ciphertext {
	t.Helper()
	r := p.RingQP()
	centered := packedCenteredPair(t, r.RingQ.AtLevel(0), input)
	digit := r.NewPoly()
	acc := [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}
	coefficients := make([]int64, p.N())
	for b, row := range bank {
		projectedResidueCoefficients(coefficients, centered[1], b)
		packedRaiseCentered(r.RingQ, coefficients, digit.Q)
		packedRaiseCentered(r.RingP, coefficients, digit.P)
		for i, v := range row {
			r.MulCoeffsMontgomeryThenAdd(digit, v, acc[i])
		}
	}
	out := ckks.NewCiphertext(p, 1, p.MaxLevel())
	out.LogDimensions.Cols = p.LogMaxSlots() - 2
	for i, v := range acc {
		eval.ModDownQPtoQNTT(p.MaxLevel(), p.MaxLevelP(), v.Q, v.P, out.Value[i])
	}
	projectedResidueCoefficients(coefficients, centered[0], 0)
	packedRaiseCentered(r.RingQ, coefficients, digit.Q)
	r.RingQ.Add(out.Value[0], digit.Q, out.Value[0])
	return out
}

func projectedSlots(n int, original []packedSlotJob) []packedSlotJob {
	jobs := slices.Clone(original)
	native, logNative := n/8, bits.Len(uint(n/8))-1
	for i := range jobs {
		job := &jobs[i]
		coefficient := 4*(job.coefficient/16) + job.coefficient%16
		half, re := coefficient/native, coefficient%native
		job.halfSlot = int(bits.Reverse64(uint64(re)) >> (64 - logNative))
		job.outputSlot = half*native + job.halfSlot
	}
	return jobs
}

func projectedMask(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, level, logical int, jobs []packedSlotJob) *rlwe.Plaintext {
	t.Helper()
	values := make([]float64, logical)
	for _, job := range jobs {
		if values[job.outputSlot] != 0 {
			t.Fatal("noninjective sparse slot map")
		}
		values[job.outputSlot] = 1
	}
	pt := ckks.NewPlaintext(p, level)
	pt.LogDimensions.Cols = bits.Len(uint(logical)) - 1
	pt.Scale = rlwe.NewScale(p.Q()[level])
	checkSignedCKKSError(t, encoder.Encode(values, pt))
	return pt
}

func projectedDenseReplicas(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, dec *rlwe.Decryptor,
	raised, readout, masked *rlwe.Ciphertext, jobs []packedSlotJob, exact []*big.Int,
) (returnError, readoutError, maskedError, outsideError float64) {
	t.Helper()
	decode := func(c *rlwe.Ciphertext) []complex128 {
		pt := dec.DecryptNew(c)
		pt.LogDimensions = p.LogMaxDimensions()
		x := make([]complex128, p.MaxSlots())
		checkSignedCKKSError(t, encoder.Decode(pt, x))
		return x
	}
	split, merged := decode(readout), decode(masked)
	logical := p.N() / 4
	q := new(big.Int).SetUint64(p.Q()[0])
	rq := p.RingQ().AtLevel(raised.Level())
	phase := dec.DecryptNew(raised).Value
	rq.INTT(phase, phase)
	storage, out := make([]big.Int, p.N()), make([]*big.Int, p.N())
	for i := range out {
		out[i] = &storage[i]
	}
	rq.PolyToBigintCentered(phase, 1, out)
	selected := make([]bool, logical)
	for k, job := range jobs {
		exponent := 16*(job.coefficient/16) + 4*(job.coefficient%16)
		original, _ := new(big.Rat).SetFrac(exact[k], q).Float64()
		residual, _ := new(big.Rat).SetFrac(new(big.Int).Sub(out[exponent], exact[k]), q).Float64()
		returnError = max(returnError, math.Abs(residual))
		selected[job.outputSlot] = true
		for i := job.outputSlot; i < len(merged); i += logical {
			readoutError = max(readoutError, cmplx.Abs(split[i]-complex(original, 0)))
			maskedError = max(maskedError, cmplx.Abs(merged[i]-complex(original, 0)))
		}
	}
	for i, value := range merged {
		if !selected[i%logical] {
			outsideError = max(outsideError, cmplx.Abs(value))
		}
	}
	return
}

func TestBatch166ProjectedReturn(t *testing.T) {
	fixturePath, receipt, mode := os.Getenv("MOLLU_B166_FIXTURE"), os.Getenv("MOLLU_B166_RECEIPT"), os.Getenv("MOLLU_B166_MODE")
	if fixturePath == "" && receipt == "" && mode == "" {
		t.Skip("requires the common B154 projection fixture and a fresh receipt path")
	}
	if fixturePath == "" || receipt == "" || (mode != "small" && mode != "diagnostic") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong projected-return trial configuration")
	}
	var fixture projectionIngressFixture
	bound := oddGapLoad(t, fixturePath, &fixture)
	if bound != projectionFixtureSHA || len(fixture.Pairs) != 32 {
		t.Fatal("unbound B166 fixture")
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
	dftSpec.LogSlots -= 2
	dftSpec.Format = dft.RepackImagAsReal
	labels := phaseLabels(p.N())
	jobCounts := make([]phaseGroup, (8*lanes+len(labels)-1)/len(labels))
	for i := range jobCounts {
		jobCounts[i].Targets = make([]int64, min(len(labels), 8*lanes-i*len(labels)))
	}
	geometry, _ := packedSlotJobs(p.N(), 0, jobCounts, labels)
	geometry = projectedSlots(p.N(), geometry)
	encoder := ckks.NewEncoder(p)
	matrixStart := mvbCPU(t)
	matrix, err := dft.NewMatrixFromLiteral(p, dftSpec, encoder)
	checkSignedCKKSError(t, err)
	logical := p.N() / 4
	mask := projectedMask(t, p, encoder, p.MaxLevel()-dftSpec.Depth(true), logical, geometry)
	matrixCPU := mvbCPU(t) - matrixStart
	caps := packedCaps(p, matrix, -logical/2)
	deepCaps := make(map[uint64]int, len(caps))
	deep := packedCKKSProfile(t, logN, 20)
	for id, level := range caps {
		deepCaps[id] = level + deep.MaxLevel() - p.MaxLevel()
	}
	preparedDiagonalBytes := 0
	for _, factor := range matrix.Matrices {
		for _, diagonal := range factor.Vec {
			preparedDiagonalBytes += diagonal.BinarySize()
		}
	}
	monomials := ingressMonomials{}
	rq := source.RingQ().AtLevel(0)
	for j := range monomials.splices {
		monomials.twists[0][j] = ingressMonomial(rq, j-7)
		monomials.twists[1][j] = ingressMonomial(rq, j*(1+3*source.N()/2)-7)
	}
	g, h := uint64(1+source.N()), uint64(1+source.N()/2)
	snapshot := func() map[string]string {
		hashes := complexPanelSourceHashes(t)
		for _, name := range []string{"stories_projected_gain_return_test.go", "stories_packed_gain_slots_test.go",
			"stories_aligned_torus_test.go", "stories_packed_gain_ingress_test.go"} {
			hashes[name] = complexPanelFileHash(t, name)
		}
		return hashes
	}
	beforeSource := snapshot()
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	binaryHash := complexPanelFileHash(t, binary)
	blocks := make([]projectedReturnBlock, count)
	for keyDraw := range blocks {
		runtime.GC()
		block := &blocks[keyDraw]
		prep := mvbCPU(t)
		sourceKG := rlwe.NewKeyGenerator(source)
		sourceSK, sparseSK := sourceKG.GenSecretKeyNew(), sourceKG.GenSecretKeyWithHammingWeightNew(32)
		denseCoeff, _ := phaseSecret(t, rq, sourceSK)
		sparseCoeff, sparseWeight := phaseSecret(t, rq, sparseSK)
		base, decomp := 0, 21
		relin := sourceKG.GenRelinearizationKeyNew(sourceSK)
		traceKeys := sourceKG.GenGaloisKeysNew([]uint64{g, h}, sourceSK, rlwe.EvaluationKeyParameters{LevelQ: &base})
		sourceEval := bgv.NewEvaluator(source, rlwe.NewMemEvaluationKeySet(relin, traceKeys...))
		lowKS := rlwe.NewKeyGenerator(low).GenEvaluationKeyNew(packedRaiseKey(low, denseCoeff), packedRaiseKey(low, sparseCoeff),
			rlwe.EvaluationKeyParameters{BaseTwoDecomposition: &decomp})
		lowEval := rlwe.NewEvaluator(low, nil)
		denseCKKS := packedRaiseKey(p, denseCoeff)
		high := projectedReturnBank(t, p, sparseCoeff, denseCKKS)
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
			terminalAttentionWireRecord(t, "low_dense_to_sparse_q0", lowKS)}
		for i, key := range traceKeys {
			block.Keys = append(block.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("bgv_trace_%d", i), key))
		}
		for i, row := range high {
			block.Keys = append(block.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("sparse_residue_%d", i), row))
		}
		keyBytes := 0
		for _, key := range keys {
			keyBytes += key.BinarySize()
			block.Keys = append(block.Keys, terminalAttentionWireRecord(t, fmt.Sprintf("ckks_galois_%d_q%d", key.GaloisElement, key.LevelQ()), key))
		}
		if keyBytes != packedSlotSize(p, caps) {
			t.Fatal("bad projected Galois storage geometry")
		}
		issuer, sourceEncoder := rlwe.NewEncryptor(source, sourceSK), bgv.NewEncoder(source)
		decryptor := rlwe.NewDecryptor(p, denseCKKS)
		run := func(rows []projectionIngressRow) projectedReturnPacket {
			packet := projectedReturnPacket{ProjectionLayers: logical}
			packet.MergedTolerance, packet.InputStable = 1e-6, true
			cpu := mvbCPU(t)
			groups := phaseGroups(t, source, sourceEncoder, issuer, rows, lanes, labels)
			packet.IssueCPU = mvbCPU(t) - cpu
			jobs, halves := packedSlotJobs(p.N(), 0, groups, labels)
			jobs = projectedSlots(p.N(), jobs)
			packet.Selected, packet.DistinctHalves = len(jobs), halves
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
			raised := projectedReturn(t, p, sparsePacket, high, eval)
			packet.ReturnCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			readout, other, err := dftEval.CoeffsToSlotsNew(raised, matrix)
			checkSignedCKKSError(t, err)
			if other != nil {
				t.Fatal("sparse DFT did not repack both real halves into one ciphertext")
			}
			readout.LogDimensions = mask.LogDimensions
			packet.DFTCPU = mvbCPU(t) - checkpoint
			checkpoint = mvbCPU(t)
			masked, err := eval.MulNew(readout, mask)
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, eval.Rescale(masked, masked))
			packet.MergeCPU = mvbCPU(t) - checkpoint
			packet.OnlineCPU, packet.Wall = mvbCPU(t)-begin, time.Since(wall).Nanoseconds()
			runtime.ReadMemStats(&next)
			packet.Alloc, packet.GC = next.TotalAlloc-prev.TotalAlloc, next.NumGC-prev.NumGC
			var exact []*big.Int
			packet.Sparse, exact = packedCarrierDiagnostics(t, source, sparsePacket, sparseSK, sparseCoeff, sparseWeight, jobs)
			packet.ReturnError, packet.SplitError, packet.MergedError, packet.OutsideError = projectedDenseReplicas(t, p, encoder, decryptor, raised, readout, masked, jobs, exact)
			packet.Output = terminalAttentionWireRecord(t, "projected_masked_slots", masked)
			packet.Level, packet.Scale = masked.Level(), masked.Scale.Log2()
			for i, group := range groups {
				for j, input := range group.Inputs {
					packet.InputStable = packet.InputStable && packet.Input[3*i+j] == terminalAttentionWireRecord(t, "dot_operand", input)
				}
			}
			packet.Pass = packet.InputStable && packet.Selected == 8*lanes && packet.Sparse.MaxGapError <= 1.0/8192 &&
				packet.Level == p.MaxLevel()-dftSpec.Depth(true)-1 && masked.Scale.InDelta(p.DefaultScale(), 63) &&
				packet.ReturnError <= packet.MergedTolerance && packet.SplitError <= packet.MergedTolerance &&
				packet.MergedError <= packet.MergedTolerance && packet.OutsideError <= packet.MergedTolerance
			return packet
		}
		block.Warmup, block.Packet = run([]projectionIngressRow{fixture.Warmup}), run(fixture.Pairs[:lanes])
		t.Logf("draw=%d gate=%v carry=%d return=%.3g dft=%.3g masked=%.3g outside=%.3g return_ms=%.3f dft_ms=%.3f total_ms=%.3f",
			keyDraw, block.Packet.Pass, block.Packet.Sparse.All, block.Packet.ReturnError, block.Packet.SplitError,
			block.Packet.MergedError, block.Packet.OutsideError, float64(block.Packet.ReturnCPU)/1e6,
			float64(block.Packet.DFTCPU)/1e6, float64(block.Packet.OnlineCPU)/1e6)
	}
	stable := maps.Equal(beforeSource, snapshot()) && binaryHash == complexPanelFileHash(t, binary)
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	report := json.NewEncoder(out)
	report.SetIndent("", "  ")
	checkSignedCKKSError(t, report.Encode(map[string]any{"schema": "mollu/batch-166/projected-return/v1", "mode": mode,
		"log_n": logN, "lanes": lanes, "phase_profile": gainIngress, "q": p.Q(), "p": p.P(), "deep_q": deep.Q(),
		"dft_levels": dftSpec.Levels, "input_dft_logslots": dftSpec.LogSlots, "galois_caps": caps,
		"matrix_preparation_process_cpu_ns": matrixCPU, "prepared_diagonal_serialized_size_model": preparedDiagonalBytes,
		"prepared_mask_bytes": mask.BinarySize(), "deep_galois_caps": deepCaps,
		"deep_galois_serialized_bytes_model": packedSlotSize(deep, deepCaps), "projected_rows": projectedResidues,
		"sparse_weight": 32, "low_base_two": 21, "fixture_sha256": bound, "source_sha256": beforeSource,
		"binary_sha256": binaryHash, "stable": stable, "argv": os.Args, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"timing_eligibility": "diagnostic", "draws": blocks}))
	checkSignedCKKSError(t, out.Close())
	if !stable {
		t.Fatal("unstable source or binary")
	}
	for _, block := range blocks {
		if !block.Warmup.Pass || !block.Packet.Pass {
			t.Fatal("projected return or layout gate failed; rejected receipt preserved")
		}
	}
}
