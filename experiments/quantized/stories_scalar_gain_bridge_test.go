package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	bridgeCells   = 32768
	bridgeRadius  = 19 << 10
	bridgeTableID = "ce8950222b725ab944da27ea32d4f248db71fea25cd4583351e06b12f9867aab"
)

type bridgeProbe struct {
	Label      string `json:"job_name"`
	Row        int    `json:"roster_row"`
	Head       int    `json:"head"`
	Tokens     [2]int `json:"tokens"`
	Word       int64  `json:"exact_gap_f40"`
	Phase      uint64 `json:"input_phase_64"`
	RawAddress int    `json:"realized_rotation_address"`
	Logical    int64  `json:"logical_gain_index_f10"`
	MinIndex   int64  `json:"admitted_min_index_f10"`
	MaxIndex   int64  `json:"admitted_max_index_f10"`
	LimitPass  bool   `json:"admitted_address"`
	Expected   int64  `json:"gain_at_realized_address"`
	GainPass   bool   `json:"gain_within_envelope"`
	PhaseOut   uint64 `json:"pbs_output_phase"`
	Residual   int64  `json:"pbs_centered_torus_residual"`
	Returned   uint64 `json:"returned_bgv_coefficient"`
	ReturnPass bool   `json:"exact_local_bgv_return"`
	ExtractCPU int64  `json:"extraction_process_cpu_ns"`
	PBSCPU     int64  `json:"pbs_process_cpu_ns"`
	ReturnCPU  int64  `json:"return_process_cpu_ns"`
	TotalCPU   int64  `json:"online_process_cpu_ns"`
	TotalWall  int64  `json:"online_wall_ns"`
	Alloc      uint64 `json:"online_allocated_bytes"`
}

type bridgeArm struct {
	BaseLog int                   `json:"base_log2"`
	Digits  int                   `json:"digits"`
	Key     residueBridgeKey      `json:"blind_rotation_key"`
	Relin   terminalAttentionWire `json:"source_relinearization_key"`
	KeyCPU  int64                 `json:"bootstrap_and_source_key_cpu_ns"`
	Warmup  bridgeProbe           `json:"warmup"`
	Probes  []bridgeProbe         `json:"probes"`
}

type bridgeJob struct {
	Label string
	Row   int
	Head  int
}

func bridgeJobs(f projectionIngressFixture) [4]bridgeJob {
	targets := [4]int64{-1 << 52, -1 << 40, 1 << 40, 1 << 52}
	labels := [4]string{"minimum", "near_minus_one", "near_plus_one", "maximum"}
	var jobs [4]bridgeJob
	for j, target := range targets {
		best := uint64(1 << 62)
		for i, r := range f.Pairs {
			for h, w := range r.Gap {
				v := target - w
				if v < 0 {
					v = -v
				}
				if uint64(v) < best {
					best, jobs[j] = uint64(v), bridgeJob{labels[j], i, h}
				}
			}
		}
	}
	return jobs
}

func bridgeBinarySecret(t *testing.T, p bgv.Parameters, coeff []uint64) *rlwe.SecretKey {
	t.Helper()
	if len(coeff) != p.N() {
		t.Fatal("wrong cross-representation secret length")
	}
	sk := rlwe.NewSecretKey(p)
	for i, s := range coeff {
		if s > 1 {
			t.Fatal("secret is outside the frozen binary support")
		}
		for j := range sk.Value.Q.Coeffs {
			sk.Value.Q.Coeffs[j][i] = s
		}
		for j := range sk.Value.P.Coeffs {
			sk.Value.P.Coeffs[j][i] = s
		}
	}
	p.RingQP().NTT(sk.Value, sk.Value)
	p.RingQP().MForm(sk.Value, sk.Value)
	return sk
}

func bridgeWord(x int64) uint64 {
	if x < 0 {
		return -phaseSwitchWord(uint64(-x), roundFreeT)
	}
	return phaseSwitchWord(uint64(x), roundFreeT)
}

func bridgeGain(table []int64, index int64) int64 {
	return table[int(max(-bridgeRadius, min(bridgeRadius, index)))+bridgeRadius]
}

func bridgeAtAddress(table []int64, address int) int64 {
	negate := address >= bridgeCells
	word := bridgeGain(table, int64(address%bridgeCells-bridgeCells/2))
	if negate {
		return -word
	}
	return word
}

func bridgeReturn(p bgv.Parameters, in tfhe.GLWECiphertext[uint64]) *rlwe.Ciphertext {
	q, field := p.Q()[0], p.PlaintextModulus()
	ct := bgv.NewCiphertext(p, 1, 0)
	ct.IsNTT, ct.IsBatched = false, false
	ct.Scale = p.NewScale(field - q%field)
	for j, poly := range in.Value {
		for k, v := range poly.Coeffs {
			ct.Value[j].Coeffs[0][k] = residueBridgeSwitchWord(v, q)
		}
	}
	return ct
}

func bridgeRun(t *testing.T, fixture projectionIngressFixture, gains []int64, gadget [2]int) bridgeArm {
	t.Helper()
	const sourceN = 1024
	literal := mvbParameters()
	literal.LWEDimension, literal.PolyRank, literal.LUTSize, literal.BlockSize = sourceN, raisedCubicDegree, bridgeCells, 1
	literal.BlindRotateParams.Base, literal.BlindRotateParams.Level = 1<<gadget[0], gadget[1]
	params := literal.Compile()
	keyCPU := mvbCPU(t)
	issuer := tfhe.NewEncryptor(params)
	bank := issuer.GenBlindRotateKeyParallel()
	profile := phaseProfiles[2]
	source, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 10, Q: []uint64{profile.Q0, alignedPhaseQ1},
		P: []uint64{alignedPhaseP}, PlaintextModulus: profile.T})
	fieldJetRequire(t, err)
	sourceSK := bridgeBinarySecret(t, source, issuer.SecretKey.LWEKey.Value)
	relin := rlwe.NewKeyGenerator(source).GenRelinearizationKeyNew(sourceSK)
	result := bridgeArm{BaseLog: gadget[0], Digits: gadget[1], KeyCPU: mvbCPU(t) - keyCPU,
		Relin: terminalAttentionWireRecord(t, "source_relinearization", relin)}
	hash := sha256.New()
	bankLen, err := bank.WriteTo(hash)
	fieldJetRequire(t, err)
	if bankLen != int64(bank.ByteSize()) {
		t.Fatal("wrong native LUT key byte count")
	}
	result.Key = residueBridgeKey{Name: "blind_rotation", Bytes: bankLen, SHA256: fmt.Sprintf("%x", hash.Sum(nil))}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	lut := tfhe.NewLUT(params)
	for i := 0; i < bridgeCells; i++ {
		lut.Value[i%len(lut.Value)].Coeffs[i/len(lut.Value)] = bridgeWord(bridgeAtAddress(gains, i))
	}
	enc, encryptor := bgv.NewEncoder(source), rlwe.NewEncryptor(source, sourceSK)
	eval := bgv.NewEvaluator(source, rlwe.NewMemEvaluationKeySet(relin))
	dst, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 11, Q: []uint64{2305843009211596801}, PlaintextModulus: roundFreeT})
	fieldJetRequire(t, err)
	dstSK := bridgeBinarySecret(t, dst, issuer.SecretKey.GLWEKey.Value[0].Coeffs)
	dec, outEnc := rlwe.NewDecryptor(dst, dstSK), bgv.NewEncoder(dst)
	rq := source.RingQ().AtLevel(0)
	labels := phaseLabels(sourceN)
	acc := tfhe.NewGLWECiphertext(params)
	values := make([]uint64, dst.N())
	extracted := tfhe.NewLWECiphertextCustom[uint64](sourceN)
	probe := func(row projectionIngressRow, job bridgeJob) bridgeProbe {
		group := phaseGroups(t, source, enc, encryptor, []projectionIngressRow{row}, 1, labels)[0]
		gap, err := phaseDot(eval, group)
		fieldJetRequire(t, err)
		shared := phaseToTorus(rq, gap, profile.Q0-uint64(profile.R))
		index, word := 16*labels[job.Head]+7, group.Targets[job.Head]
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, wall := mvbCPU(t), time.Now()
		extracted.Value[0] = shared[0][index] + (1 << 62)
		for j := 0; j < sourceN; j++ {
			if j <= index {
				extracted.Value[j+1] = shared[1][index-j]
			} else {
				extracted.Value[j+1] = -shared[1][sourceN+index-j]
			}
		}
		afterExtract := mvbCPU(t)
		br.BlindRotateTo(acc, extracted, lut)
		afterPBS := mvbCPU(t)
		ct := bridgeReturn(dst, acc)
		endCPU, wallNS := mvbCPU(t), time.Since(wall).Nanoseconds()
		runtime.ReadMemStats(&after)
		fieldJetRequire(t, outEnc.Decode(dec.DecryptNew(ct), values))
		returnWord := values[0]
		addr := br.ModSwitch(extracted.Value[0])
		for i, s := range issuer.SecretKey.LWEKey.Value {
			addr += int(s) * br.ModSwitch(extracted.Value[i+1])
		}
		addr %= 2 * bridgeCells
		logical := (addr+bridgeCells/2)%(2*bridgeCells) - bridgeCells
		phase := mvbDotPhase(extracted, issuer.SecretKey.LWEKey.Value) - (1 << 62)
		sample := acc.AsLWECiphertext(0)
		resultPhase := mvbDotPhase(sample, issuer.SecretKey.LWELargeKey.Value)
		want := bridgeAtAddress(gains, addr)
		lo, hi := binLocalRound(word-(1<<29), 30), binLocalRound(word+(1<<29), 30)
		return bridgeProbe{Label: job.Label, Row: job.Row, Head: job.Head, Tokens: row.Tokens,
			Word: word, Phase: phase, RawAddress: addr, Logical: int64(logical), MinIndex: lo, MaxIndex: hi,
			LimitPass: int64(logical) >= lo && int64(logical) <= hi, Expected: want,
			GainPass: want >= bridgeGain(gains, lo) && want <= bridgeGain(gains, hi),
			PhaseOut: resultPhase, Residual: int64(resultPhase - bridgeWord(want)), Returned: returnWord,
			ReturnPass: returnWord == fieldJetResidue(want, roundFreeT), ExtractCPU: afterExtract - cpu, PBSCPU: afterPBS - afterExtract,
			ReturnCPU: endCPU - afterPBS, TotalCPU: endCPU - cpu, TotalWall: wallNS, Alloc: after.TotalAlloc - before.TotalAlloc}
	}
	result.Warmup = probe(fixture.Warmup, bridgeJob{"warmup", -1, 0})
	for _, job := range bridgeJobs(fixture) {
		x := probe(fixture.Pairs[job.Row], job)
		result.Probes = append(result.Probes, x)
		t.Logf("base %d/%d %s %.3f ms, index %d in [%d,%d]=%t, gain gate=%t, exact return=%t, torus residual=%d", gadget[0], gadget[1], job.Label,
			float64(x.TotalCPU)/1e6, x.Logical, x.MinIndex, x.MaxIndex, x.LimitPass, x.GainPass, x.ReturnPass, x.Residual)
	}
	return result
}

func TestBatch161ScalarGainBridge(t *testing.T) {
	fixturePath, gainPath, receiptPath := os.Getenv("MOLLU_B161_FIXTURE"), os.Getenv("MOLLU_B161_GAIN"), os.Getenv("MOLLU_B161_RECEIPT")
	if fixturePath == "" && gainPath == "" && receiptPath == "" {
		t.Skip("requires the B154 roster, exact B158 table and a new B161 receipt path")
	}
	if fixturePath == "" || gainPath == "" || receiptPath == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B161 probe configuration")
	}
	var fixture projectionIngressFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	raw, err := os.ReadFile(gainPath)
	fieldJetRequire(t, err)
	tableHash := fmt.Sprintf("%x", sha256.Sum256(raw))
	if fixtureHash != projectionFixtureSHA || tableHash != bridgeTableID || len(raw) != (2*bridgeRadius+1)*4 || len(fixture.Pairs) != 32 {
		t.Fatal("incompatible gain table or roster binding")
	}
	table := make([]int64, len(raw)/4)
	for i := range table {
		table[i] = int64(int32(binary.LittleEndian.Uint32(raw[4*i:])))
	}
	source := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	compiled := complexPanelFileHash(t, exe)
	orders := [2][2]int{{11, 4}, {8, 6}}
	var result [2]bridgeArm
	for i, g := range orders {
		runtime.GC()
		result[i] = bridgeRun(t, fixture, table, g)
	}
	stable := maps.Equal(source, complexPanelSourceHashes(t)) && compiled == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{"schema": "mollu/batch-161/scalar-gain-bridge/v1", "fixture_sha256": fixtureHash,
		"gain_table_sha256_i32le": tableHash, "source_sha256": source, "binary_sha256": compiled, "stable": stable,
		"argv": os.Args, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "source_n": 1024, "glwe_n": raisedCubicDegree,
		"lut_cells": bridgeCells, "output_field": roundFreeT, "source_profile": phaseProfiles[2], "timing_eligibility": "diagnostic", "arms": result}))
	fieldJetRequire(t, file.Close())
	if !stable {
		t.Fatal("scalar bridge package changed during execution")
	}
}
