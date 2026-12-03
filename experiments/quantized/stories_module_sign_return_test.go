package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	signModuleRank  = 16
	signSmallQ      = uint64(2013265921)
	signSpecialP    = uint64(1099510054913)
	signDilation    = uint64(768)
	signOutputField = uint64(17)
	signKeyBudget   = 64493158
)

type signWitness struct {
	Tokens   [2]int      `json:"pair"`
	Gap      int64       `json:"f40"`
	Operands [3][8]int64 `json:"operands"`
}

type signInput struct {
	Requests []terminalAttentionWire `json:"requests"`
}

type signProjectionSample struct {
	SourceError    float64 `json:"source_error_turns"`
	TransferError  float64 `json:"transfer_error_turns"`
	ProjectedError float64 `json:"projected_error_turns"`
	Checked        int     `json:"checked_coefficients"`
}

type signOutputSample struct {
	SourceIndex       int                   `json:"source_coefficient"`
	SmallIndex        int                   `json:"small_coefficient"`
	Address           int                   `json:"blind_rotation_address"`
	AddressErrorTurns float64               `json:"address_error_turns"`
	InputPhaseError   float64               `json:"input_conversion_error_turns"`
	PhaseErrorTorus   float64               `json:"pbs_error_turns"`
	ReturnErrorTorus  float64               `json:"return_added_error_turns"`
	Code              int64                 `json:"signed_bgv_code"`
	Output            terminalAttentionWire `json:"output"`
}

type signTiming struct {
	Dot     int64 `json:"dot_ns"`
	Ingress int64 `json:"trace_low_switch_ns"`
	Project int64 `json:"projection_ns"`
	Extract int64 `json:"extraction_ns"`
	PBS     int64 `json:"blind_rotation_ns"`
	Return  int64 `json:"destination_return_ns"`
}

type signTrial struct {
	Source       signInput               `json:"source"`
	Phases       signProjectionSample    `json:"phase_errors"`
	PhaseOutputs []terminalAttentionWire `json:"projected_outputs"`
	Proof        []signOutputSample      `json:"signed_outputs,omitempty"`
	Run          signTiming              `json:"process_cpu"`
}

type signBlock struct {
	Keys       []terminalAttentionWire `json:"published_keys"`
	Setup      int64                   `json:"key_setup_process_cpu_ns"`
	TotalBytes int64                   `json:"total_serialized_key_bytes"`
	Weight     int                     `json:"input_block_binary_weight"`
	Warmup     signTrial               `json:"warmup"`
	Packet     signTrial               `json:"original_256"`
	Witnesses  signTrial               `json:"two_witnesses"`
}

func roundSignResidue(x int64, from, to uint64) int64 {
	hi, lo := bits.Mul64(fieldJetResidue(x, from), to)
	lo, carry := bits.Add64(lo, from/2, 0)
	value, _ := bits.Div64(hi+carry, lo, from)
	return centeredPhaseWord(value%to, to)
}

func signSubsequence(x []int64, residue, r int) []int64 {
	out := make([]int64, len(x)/r)
	for j := range out {
		out[j] = x[r*j+residue]
	}
	return out
}

func signSmallParameters(t *testing.T, logN int) ckks.Parameters {
	t.Helper()
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: logN, Q: []uint64{signSmallQ},
		P: []uint64{signSpecialP}, LogDefaultScale: 20})
	checkSignedCKKSError(t, err)
	return p
}

type signLinearSwitch struct {
	p    ckks.Parameters
	ext  *ring.BasisExtender
	bank []rlwe.VectorQP
}

func makeSignLinearSwitch(t *testing.T, p ckks.Parameters, source [][]int64, target *rlwe.SecretKey) signLinearSwitch {
	t.Helper()
	out := signLinearSwitch{p: p, ext: ring.NewBasisExtender(p.RingQ(), p.RingP())}
	for _, coefficients := range source {
		out.bank = append(out.bank, packedReturnRow(t, p, packedRaiseKey(p, coefficients), target))
	}
	return out
}

func (s signLinearSwitch) material(t *testing.T, prefix string) (out []terminalAttentionWire) {
	t.Helper()
	for i, row := range s.bank {
		out = append(out, terminalAttentionWireRecord(t, fmt.Sprintf("%s_%d", prefix, i), row))
	}
	return
}

func (s signLinearSwitch) prepare(words [][]int64) []ringqp.Poly {
	r := s.p.RingQP()
	out := make([]ringqp.Poly, len(words))
	for i, x := range words {
		out[i] = r.NewPoly()
		packedRaiseCentered(r.RingQ, x, out[i].Q)
		packedRaiseCentered(r.RingP, x, out[i].P)
	}
	return out
}

// A projected row has the wrap factor Y when its source-secret residue
// exceeds the output residue. A same-ring linear switch uses row i directly.
func (s signLinearSwitch) apply(body []int64, masks []ringqp.Poly, residue int) *rlwe.Ciphertext {
	r := s.p.RingQP()
	acc := [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}
	carry := [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}
	for b, row := range s.bank {
		j := b
		target := acc
		if residue >= 0 {
			j = residue - b
			if j < 0 {
				j += len(masks)
				target = carry
			}
		}
		for i := range target {
			r.MulCoeffsMontgomeryThenAdd(masks[j], row[i], target[i])
		}
	}
	if residue >= 0 {
		y := ringqp.Poly{Q: ingressMonomial(r.RingQ, 1), P: ingressMonomial(r.RingP, 1)}
		for i := range acc {
			r.MulCoeffsMontgomeryThenAdd(carry[i], y, acc[i])
		}
	}
	out := rlwe.NewCiphertext(s.p, 1, 0)
	for i, component := range acc {
		s.ext.ModDownQPtoQNTT(0, 0, component.Q, component.P, out.Value[i])
	}
	bodyNTT := r.RingQ.NewPoly()
	packedRaiseCentered(r.RingQ, body, bodyNTT)
	r.RingQ.Add(out.Value[0], bodyNTT, out.Value[0])
	return out
}

func (s signLinearSwitch) project(words [2][]int64, dilate bool, count int) []*rlwe.Ciphertext {
	q := gainIngress.Q0
	for _, part := range words {
		for i, x := range part {
			if dilate {
				sub := uint64(signDilation)
				hi, lo := bits.Mul64(fieldJetResidue(x, q), sub)
				_, residue := bits.Div64(hi, lo, q)
				x = centeredPhaseWord(residue, q)
			}
			part[i] = roundSignResidue(x, q, signSmallQ)
		}
	}
	slices := make([][]int64, signModuleRank)
	for r := range slices {
		slices[r] = signSubsequence(words[1], r, signModuleRank)
	}
	digits := s.prepare(slices)
	phases := make([]*rlwe.Ciphertext, count)
	for r := range phases {
		phases[r] = s.apply(signSubsequence(words[0], r, signModuleRank), digits, r)
	}
	return phases
}

func signExactQPhase(p rlwe.ParameterProvider, sk *rlwe.SecretKey, ct *rlwe.Ciphertext) []uint64 {
	r := p.GetRLWEParameters().RingQ().AtLevel(0)
	phase := rlwe.NewDecryptor(p, sk).DecryptNew(ct)
	r.INTT(phase.Value, phase.Value)
	return phase.Value.Coeffs[0]
}

func signDifference(a, b, period *big.Rat) float64 {
	x := new(big.Rat).Sub(a, b)
	x.Quo(x, period)
	n := new(big.Int).Mul(x.Num(), big.NewInt(2))
	n.Add(n, x.Denom())
	nearest := n.Div(n, new(big.Int).Lsh(new(big.Int).Set(x.Denom()), 1))
	x.Sub(x, new(big.Rat).SetInt(nearest))
	f, _ := x.Float64()
	return math.Abs(f)
}

func signProjectedPhases(t *testing.T, source [2][]int64, sourceSK []int64, phases [][]uint64,
	jobs []packedSlotJob, multiplier int64,
) (record signProjectionSample) {
	t.Helper()
	const bound = 33/(2*float64(signSmallQ)) + 16384*(float64(signSmallQ)-1)*20/(2*float64(signSpecialP)*float64(signSmallQ)) +
		230/(2*float64(signSmallQ))
	one := big.NewRat(1, 1)
	for _, job := range jobs {
		ideal := big.NewRat(job.gapWord*multiplier, 1<<46)
		fromPhase := new(big.Rat).SetFrac(packedExactPhase(source, sourceSK, job.coefficient), new(big.Int).SetUint64(gainIngress.Q0))
		fromPhase.Mul(fromPhase, big.NewRat(multiplier, 1))
		outPhase := phases[job.coefficient%signModuleRank][job.coefficient/signModuleRank]
		toPhase := big.NewRat(int64(outPhase), int64(signSmallQ))
		sourceError := signDifference(fromPhase, ideal, one)
		transfer := signDifference(fromPhase, toPhase, one)
		if sourceError > float64(multiplier)/(64*8192) || transfer > bound {
			t.Fatalf("source or projected phase contract at %d: %g, %g > %g", job.coefficient, sourceError, transfer, bound)
		}
		record.SourceError = max(record.SourceError, sourceError)
		record.TransferError = max(record.TransferError, transfer)
		record.ProjectedError = max(record.ProjectedError, signDifference(toPhase, ideal, one))
		record.Checked++
	}
	if multiplier == 1 && record.ProjectedError > 1.0/(64*8192) {
		t.Fatalf("degree-reduced full roster outside phase gate: %g", record.ProjectedError)
	}
	return
}

func extractProjectedSign(sample tfhe.LWECiphertext[uint64], words [2][]int64, pos int) {
	q := signSmallQ
	sample.Value[0] = phaseSwitchWord(fieldJetResidue(words[0][pos], q), q)
	for k := range sample.Value[1:] {
		index, sign := pos-k, int64(1)
		if index < 0 {
			index += len(words[1])
			sign = -1
		}
		sample.Value[k+1] = phaseSwitchWord(fieldJetResidue(sign*words[1][index], q), q)
	}
}

func signTargetReturn(s signLinearSwitch, input tfhe.GLWECiphertext[uint64]) *rlwe.Ciphertext {
	words := make([][]int64, len(input.Value))
	for k, poly := range input.Value {
		words[k] = make([]int64, poly.Rank())
		for i, v := range poly.Coeffs {
			words[k][i] = centeredPhaseWord(residueBridgeSwitchWord(v, signSmallQ), signSmallQ)
		}
	}
	return s.apply(words[0], s.prepare(words[1:]), -1)
}

func TestBatch178ModuleSignReturn(t *testing.T) {
	fixturePath, witnessPath, output := os.Getenv("MOLLU_B178_FIXTURE"), os.Getenv("MOLLU_B178_B173"), os.Getenv("MOLLU_B178_RECEIPT")
	if fixturePath == "" && witnessPath == "" && output == "" {
		t.Skip("requires the B154 fixture, B173 witness receipt and a new output")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" ||
		fixturePath == "" || witnessPath == "" || output == "" {
		t.Fatal("invalid Batch 178 configuration")
	}
	if _, err := os.Stat(output); !os.IsNotExist(err) {
		t.Fatal("the receipt path must not exist")
	}
	var fixture projectionIngressFixture
	var archived struct {
		Independent struct {
			Inputs [2]signWitness `json:"inputs"`
		} `json:"independent_gain_witness"`
	}
	bound := oddGapLoad(t, fixturePath, &fixture)
	witnessHash := oddGapLoad(t, witnessPath, &archived)
	if bound != projectionFixtureSHA || witnessHash != "6fb7ad266dbad3999de7934c91e901be2749892d1f9e95c45d1d3a5b7730358e" || len(fixture.Pairs) != 32 ||
		archived.Independent.Inputs[0].Gap != 4925030229640 || archived.Independent.Inputs[1].Gap != 4971018511133 ||
		archived.Independent.Inputs[0].Tokens != [2]int{448, 361} || archived.Independent.Inputs[1].Tokens != [2]int{0, 380} {
		t.Fatal("unexpected public operands")
	}
	signRows := append([]projectionIngressRow(nil), fixture.Pairs...)
	for i, w := range archived.Independent.Inputs {
		signRows[i].Tokens = w.Tokens
		signRows[i].Query[0], signRows[i].Previous[0], signRows[i].Current[0] = w.Operands[0], w.Operands[1], w.Operands[2]
		signRows[i].Gap[0] = w.Gap
	}
	source, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: []uint64{gainIngress.Q0, alignedPhaseQ1},
		P: []uint64{alignedPhaseP}, PlaintextModulus: gainIngress.T})
	checkSignedCKKSError(t, err)
	low, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 14, Q: []uint64{gainIngress.Q0}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	small, dest := signSmallParameters(t, 10), signSmallParameters(t, 9)
	bgvDest, err := bgv.NewParameters(dest.Parameters, signOutputField)
	checkSignedCKKSError(t, err)
	tfheParams := tfhe.ParamsUint2.Compile()
	rq := source.RingQ().AtLevel(0)
	labels := phaseLabels(source.N())
	g, h := uint64(1+source.N()), uint64(1+source.N()/2)
	twists := ingressMonomials{}
	for j := range twists.twists[0] {
		twists.twists[0][j] = ingressMonomial(rq, j-7)
		twists.twists[1][j] = ingressMonomial(rq, j*(1+3*source.N()/2)-7)
	}
	lut := tfhe.NewLUT(tfheParams)
	positiveWord := phaseSwitchWord(1, signOutputField)
	for i := range lut.Value[0].Coeffs {
		lut.Value[0].Coeffs[i] = positiveWord
	}
	sources := complexPanelSourceHashes(t)
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	var blocks []signBlock
	for draw := 0; draw < 4; draw++ {
		runtime.GC()
		setup := mvbCPU(t)
		keygen := rlwe.NewKeyGenerator(source)
		denseKey, sparseKey := keygen.GenSecretKeyNew(), keygen.GenSecretKeyWithHammingWeightNew(32)
		dense, _ := phaseSecret(t, rq, denseKey)
		sparse, weight := phaseSecret(t, rq, sparseKey)
		if weight != 32 {
			t.Fatal("wrong sparse source")
		}
		base, radix := 0, 21
		relin := keygen.GenRelinearizationKeyNew(denseKey)
		trace := keygen.GenGaloisKeysNew([]uint64{g, h}, denseKey, rlwe.EvaluationKeyParameters{LevelQ: &base})
		lowKey := rlwe.NewKeyGenerator(low).GenEvaluationKeyNew(packedRaiseKey(low, dense), packedRaiseKey(low, sparse),
			rlwe.EvaluationKeyParameters{BaseTwoDecomposition: &radix})
		sourceEval := bgv.NewEvaluator(source, rlwe.NewMemEvaluationKeySet(relin, trace...))
		lowEval, enc, issuer := rlwe.NewEvaluator(low, nil), bgv.NewEncoder(source), rlwe.NewEncryptor(source, denseKey)
		inputKey := tfhe.NewEncryptor(tfheParams).SecretKey.LWEKey.Copy()
		endpoint := tfhe.NewEncryptor(tfheParams)
		endpoint.SecretKey.LWEKey = inputKey
		short := make([]int64, small.N())
		receiverWeight := 0
		for i, v := range inputKey.Value {
			if v > 1 {
				t.Fatal("nonbinary input key")
			}
			short[i], receiverWeight = int64(v), receiverWeight+int(v)
		}
		if receiverWeight > 229 || len(inputKey.Value) != 687 {
			t.Fatal("input weight outside stock support")
		}
		shortKey := packedRaiseKey(small, short)
		residues := make([][]int64, signModuleRank)
		for b := range residues {
			residues[b] = signSubsequence(sparse, b, signModuleRank)
		}
		projector := makeSignLinearSwitch(t, small, residues, shortKey)
		dstKey := rlwe.NewKeyGenerator(dest).GenSecretKeyNew()
		glwe := make([][]int64, len(endpoint.SecretKey.GLWEKey.Value))
		for j, p := range endpoint.SecretKey.GLWEKey.Value {
			glwe[j] = make([]int64, len(p.Coeffs))
			for k, c := range p.Coeffs {
				glwe[j][k] = int64(c)
			}
		}
		returner := makeSignLinearSwitch(t, dest, glwe, dstKey)
		brk := endpoint.GenBlindRotateKeyParallel()
		eval := tfhe.NewEvaluator(tfheParams, tfhe.EvaluationKey[uint64]{BlindRotateKey: brk})
		block := signBlock{Setup: mvbCPU(t) - setup, Weight: receiverWeight}
		hash := sha256.New()
		n, err := brk.WriteTo(hash)
		checkSignedCKKSError(t, err)
		if n != int64(brk.ByteSize()) {
			t.Fatal("BRK byte count mismatch")
		}
		block.Keys = []terminalAttentionWire{
			terminalAttentionWireRecord(t, "bgv_relin", relin),
			terminalAttentionWireRecord(t, "low_dense_to_sparse", lowKey),
			terminalAttentionWireRecord(t, "trace_even", trace[0]), terminalAttentionWireRecord(t, "trace_outer", trace[1]),
			{Operation: "stock_uint2_brk", SHA: fmt.Sprintf("%x", hash.Sum(nil)), Bytes: n},
		}
		block.Keys = append(block.Keys, projector.material(t, "project")...)
		block.Keys = append(block.Keys, returner.material(t, "destination")...)
		for _, k := range block.Keys {
			block.TotalBytes += k.Bytes
		}
		if block.TotalBytes >= signKeyBudget {
			t.Fatalf("public bank %d exceeds B168 envelope", block.TotalBytes)
		}
		run := func(rows []projectionIngressRow, signed bool) (trial signTrial) {
			groups := phaseGroups(t, source, enc, issuer, rows, 32, labels)
			jobs, _ := packedSlotJobs(source.N(), 0, groups, labels)
			for _, group := range groups {
				for _, item := range group.Inputs {
					trial.Source.Requests = append(trial.Source.Requests, terminalAttentionWireRecord(t, "dot_operand", item))
				}
			}
			start := mvbCPU(t)
			dots := make([]*rlwe.Ciphertext, len(groups))
			for i, group := range groups {
				dots[i], err = phaseDot(sourceEval, group)
				checkSignedCKKSError(t, err)
			}
			checkpoint := mvbCPU(t)
			trial.Run.Dot = checkpoint - start
			carrier := fusedIngressDots(t, source, sourceEval, dots, g, h, twists)
			for _, component := range carrier.Value {
				rq.MulScalar(component, fieldJetResidue(-gainIngress.R/4, gainIngress.Q0), component)
			}
			protected := rlwe.NewCiphertext(low, 1, 0)
			checkSignedCKKSError(t, lowEval.ApplyEvaluationKey(carrier, lowKey, protected))
			endIngress := mvbCPU(t)
			trial.Run.Ingress = endIngress - checkpoint
			modifier, residues := int64(1), 3
			if signed {
				selected := []packedSlotJob{jobs[0], jobs[8]}
				if selected[0].coefficient != 0 || selected[1].coefficient != 432 {
					t.Fatal("wrong witness layout")
				}
				jobs, modifier, residues = selected, int64(signDilation), 1
			}
			shortCT := projector.project(packedCenteredPair(t, rq, protected), signed, residues)
			trial.Run.Project = mvbCPU(t) - endIngress
			smallPhase := make([][]uint64, len(shortCT))
			for g, ct := range shortCT {
				smallPhase[g] = signExactQPhase(small, shortKey, ct)
				trial.PhaseOutputs = append(trial.PhaseOutputs, terminalAttentionWireRecord(t, "projected_phase", ct))
			}
			trial.Phases = signProjectedPhases(t, packedCenteredPair(t, rq, protected), sparse, smallPhase, jobs, modifier)
			if !signed {
				return
			}
			shortWords := packedCenteredPair(t, small.RingQ(), shortCT[0])
			dec, encoder := rlwe.NewDecryptor(bgvDest, dstKey), bgv.NewEncoder(bgvDest)
			sample := tfhe.NewLWECiphertextCustom[uint64](len(inputKey.Value))
			acc := tfhe.NewGLWECiphertext(tfheParams)
			for j, job := range jobs {
				k := job.coefficient / signModuleRank
				since := mvbCPU(t)
				extractProjectedSign(sample, shortWords, k)
				afterExtract := mvbCPU(t)
				eval.BlindRotateTo(acc, sample, lut)
				afterPBS := mvbCPU(t)
				ct := signTargetReturn(returner, acc)
				ct.Scale = bgvDest.NewScale(signOutputField - signSmallQ%signOutputField)
				trial.Run.Extract += afterExtract - since
				trial.Run.PBS += afterPBS - afterExtract
				trial.Run.Return += mvbCPU(t) - afterPBS
				address := eval.ModSwitch(sample.Value[0])
				for i, v := range inputKey.Value {
					address += int(v) * eval.ModSwitch(sample.Value[i+1])
				}
				address %= 2 * tfheParams.LUTSize()
				want := int64(2*j - 1)
				if (address < tfheParams.LUTSize()) != (want > 0) {
					t.Fatalf("witness %d crossed its signed plateau to address %d", j, address)
				}
				torus := mvbDotPhase(sample, inputKey.Value)
				torusOutput := mvbDotPhase(acc.AsLWECiphertext(0), endpoint.SecretKey.LWELargeKey.Value)
				exact := positiveWord
				if want < 0 {
					exact = -exact
				}
				pbsError := math.Abs(math.Ldexp(float64(int64(torusOutput-exact)), -64))
				retPhase := signExactQPhase(bgvDest, dstKey, ct)[0]
				retError := math.Abs(math.Ldexp(float64(int64(phaseSwitchWord(retPhase, signSmallQ)-torusOutput)), -64))
				if pbsError+retError >= 1/(2*float64(signOutputField)) {
					t.Fatalf("signed return error %g at %d crosses the decoding cell", pbsError+retError, j)
				}
				values := make([]uint64, bgvDest.MaxSlots())
				checkSignedCKKSError(t, encoder.Decode(dec.DecryptNew(ct), values))
				code := centeredPhaseWord(values[0], signOutputField)
				if code != want {
					t.Fatalf("witness %d decoded to %d instead of %d", j, code, want)
				}
				addressError := math.Abs(math.Remainder(float64(address)/float64(2*tfheParams.LUTSize())-
					math.Ldexp(float64(torus), -64), 1))
				inputError := math.Abs(math.Ldexp(float64(int64(torus-phaseSwitchWord(smallPhase[0][k], signSmallQ))), -64))
				if addressError > 115.00000001/1024 || inputError > math.Ldexp(115, -64)+1e-18 ||
					retError > (1537.0/2+1536*20*(float64(signSmallQ)-1)/(2*float64(signSpecialP))+513.0/2)/float64(signSmallQ) {
					t.Fatal("transport or address error outside its conditional bound")
				}
				trial.Proof = append(trial.Proof, signOutputSample{
					SourceIndex: job.coefficient, SmallIndex: k, Address: address, AddressErrorTurns: addressError, InputPhaseError: inputError,
					PhaseErrorTorus: pbsError, ReturnErrorTorus: retError, Code: code, Output: terminalAttentionWireRecord(t, "signed_bgv", ct),
				})
			}
			return
		}
		block.Warmup = run(signRows, true)
		block.Packet = run(fixture.Pairs, false)
		block.Witnesses = run(signRows, true)
		blocks = append(blocks, block)
		t.Logf("B178 draw %d: keys %d B, full-256 error %g turns, signed addresses %d/%d, PBS %.3f ms/pair",
			draw, block.TotalBytes, block.Packet.Phases.ProjectedError, block.Witnesses.Proof[0].Address,
			block.Witnesses.Proof[1].Address, float64(block.Witnesses.Run.PBS)/1e6)
	}
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("source changed during the campaign")
	}
	raw := map[string]any{"schema": "mollu/batch-178/module-sign/v1", "fixture_sha256": bound,
		"b173_sha256": witnessHash, "source_sha256": sources, "binary_sha256": complexPanelFileHash(t, binary),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "timing_eligibility": "diagnostic",
		"q_source": gainIngress.Q0, "q_small": signSmallQ, "aux_p": signSpecialP, "dilation": signDilation, "output_field": signOutputField,
		"blocks": blocks}
	file, err := os.OpenFile(output, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	checkSignedCKKSError(t, err)
	j := json.NewEncoder(file)
	j.SetIndent("", "  ")
	checkSignedCKKSError(t, j.Encode(raw))
	checkSignedCKKSError(t, file.Close())
}
