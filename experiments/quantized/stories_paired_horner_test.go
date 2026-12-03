package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

const pairedHornerBits = 10
const pairedHornerLinearScale = 512

type pairedHornerArm struct {
	ActivePlanes int                           `json:"active_planes"`
	Layout       string                        `json:"layout"`
	Left         digitLookupLayout             `json:"-"`
	Right        digitLookupLayout             `json:"-"`
	LeftCT       []tfhe.GLWECiphertext[uint64] `json:"-"`
	RightCT      []tfhe.GLWECiphertext[uint64] `json:"-"`
}

func pairedHornerTables(params tfhe.Parameters[uint64], table [cubicCells][4]int64, keep int, paired bool) pairedHornerArm {
	newSide := func() (digitLookupLayout, []tfhe.GLWECiphertext[uint64]) {
		side := digitLookupLayout{BaseBits: pairedHornerBits, Width: 1, Planes: keep,
			Luts: make([]tfhe.LookUpTable[uint64], keep)}
		ciphertexts := make([]tfhe.GLWECiphertext[uint64], keep)
		for j := range side.Luts {
			side.Luts[j] = tfhe.NewLUT(params)
			ciphertexts[j] = tfhe.NewGLWECiphertext(params)
		}
		return side, ciphertexts
	}
	arm := pairedHornerArm{ActivePlanes: keep, Layout: "separate"}
	arm.Left, arm.LeftCT = newSide()
	if paired {
		arm.Layout = "paired"
	} else {
		arm.Right, arm.RightCT = newSide()
	}
	for i := 0; i < cubicCoarseN; i++ {
		a2, a3 := table[i/cubicCellWidth][2], table[i/cubicCellWidth][3]
		for j := 0; j < keep; j++ {
			arm.Left.Luts[j].Value[0].Coeffs[2*i] = digitLookupEncode(a2, pairedHornerBits, j)
			if paired {
				arm.Left.Luts[j].Value[0].Coeffs[2*i+1] = digitLookupEncode(a3, pairedHornerBits, j)
			} else {
				arm.Right.Luts[j].Value[0].Coeffs[2*i] = digitLookupEncode(a3, pairedHornerBits, j)
			}
		}
	}
	return arm
}

func pairedHornerLookup(br *tfhe.Evaluator[uint64], switched tfhe.LWECiphertext[uint64], arm pairedHornerArm) {
	digitLookupRotate(br, switched, arm.Left, arm.LeftCT)
	if arm.Layout == "separate" {
		digitLookupRotate(br, switched, arm.Right, arm.RightCT)
	}
}

func pairedHornerProduct(eval *tfhe.Evaluator[uint64], arm pairedHornerArm, gap digitExternalPrepared) []tfhe.GLWECiphertext[uint64] {
	in := arm.RightCT
	if arm.Layout == "paired" {
		in = arm.LeftCT
	}
	out := digitExternalProduct(eval, pairedHornerBits, in, gap.gadget)
	for j, ct := range out {
		if arm.Layout == "paired" {
			eval.MonomialMulGLWEInPlace(ct, -1)
		}
		if j < len(arm.LeftCT) {
			eval.ScalarMulAddGLWETo(ct, arm.LeftCT[j], pairedHornerLinearScale)
		}
	}
	return out
}

func pairedHornerClearPlanes(table [cubicCells][4]int64, address int) (a2, a3, paired []int64) {
	a2, a3, paired = make([]int64, raisedCubicDegree), make([]int64, raisedCubicDegree), make([]int64, raisedCubicDegree)
	for i := 0; i < raisedCubicDegree; i += 2 {
		position := (address + i/2) & (2*cubicCoarseN - 1)
		row := table[(position&(cubicCoarseN-1))/cubicCellWidth]
		sign := int64(1)
		if position >= cubicCoarseN {
			sign = -1
		}
		a2[i], a3[i] = sign*row[2], sign*row[3]
		paired[i], paired[i+1] = a2[i], a3[i]
	}
	return
}

func pairedHornerShift[T ~int64 | ~uint64](coefficients []T, i int) T {
	if i+1 < len(coefficients) {
		return coefficients[i+1]
	}
	return -coefficients[0]
}

func pairedHornerClearOutputs(a2, a3, paired []int64, gap int64) (separate, fused []int64) {
	separate, fused = make([]int64, len(a2)), make([]int64, len(a2))
	for i := range separate {
		separate[i] = pairedHornerLinearScale*a2[i] + gap*a3[i]
		fused[i] = pairedHornerLinearScale*paired[i] + gap*pairedHornerShift(paired, i)
	}
	return
}

func pairedHornerPhases(ciphertexts []tfhe.GLWECiphertext[uint64], secret []uint64) [][]uint64 {
	result := make([][]uint64, digitLookupDepth(pairedHornerBits))
	for j, ct := range ciphertexts {
		result[j] = digitLookupBinaryPhase(ct, secret)
	}
	return result
}

type pairedHornerObservation struct {
	Layout             string              `json:"layout"`
	ActivePlanes       int                 `json:"active_planes"`
	OutputPlanes       int                 `json:"output_planes"`
	LookupRotations    int                 `json:"lookup_rotations"`
	ExternalProducts   int                 `json:"external_products"`
	MonomialMoves      int                 `json:"monomial_moves"`
	LookupWallNS       int64               `json:"lookup_wall_ns"`
	LookupCPUNS        int64               `json:"lookup_process_cpu_ns"`
	ProductWallNS      int64               `json:"product_wall_ns"`
	ProductCPUNS       int64               `json:"product_process_cpu_ns"`
	LookupAllocs       uint64              `json:"lookup_allocated_bytes"`
	ProductAllocs      uint64              `json:"product_allocated_bytes"`
	Inputs             []digitLookupPrefix `json:"input_lifts"`
	Output             digitLookupPrefix   `json:"output_lift"`
	OutputEvenMisses   int                 `json:"output_even_misses"`
	OutputOddNonzero   int                 `json:"output_odd_nonzero"`
	ExpectedOddNonzero int                 `json:"expected_odd_nonzero"`
	PeakNativeTorus    []uint64            `json:"peak_native_torus_equation_errors"`
	ZeroNativeTorus    []int64             `json:"coefficient_zero_torus_equation_errors"`
}

func pairedHornerDiagnostics(t *testing.T, observation *pairedHornerObservation, arm pairedHornerArm,
	output []tfhe.GLWECiphertext[uint64], secret []uint64, gap digitExternalPrepared,
	a2, a3, paired, separate, fused []int64,
) {
	t.Helper()
	left := pairedHornerPhases(arm.LeftCT, secret)
	var input [][]uint64
	var expected []int64
	if arm.Layout == "paired" {
		input, expected = left, fused
		observation.Inputs = []digitLookupPrefix{digitLookupReadPrefix(left, paired, pairedHornerBits, arm.ActivePlanes, 1)}
	} else {
		input, expected = pairedHornerPhases(arm.RightCT, secret), separate
		observation.Inputs = []digitLookupPrefix{digitLookupReadPrefix(left, a2, pairedHornerBits, arm.ActivePlanes, 1),
			digitLookupReadPrefix(input, a3, pairedHornerBits, arm.ActivePlanes, 1)}
	}
	decodedPhases := pairedHornerPhases(output, secret)
	observation.Output = digitLookupReadPrefix(decodedPhases, expected, pairedHornerBits, len(output), 1)
	decoded := digitExternalDecode(decodedPhases[:len(output)], raisedCubicDegree, pairedHornerBits)
	for i, word := range decoded {
		if i%2 == 0 && word != separate[i] {
			observation.OutputEvenMisses++
		}
		if i%2 == 1 && word != 0 {
			observation.OutputOddNonzero++
		}
		if i%2 == 1 && expected[i] != 0 {
			observation.ExpectedOddNonzero++
		}
		if i%2 == 0 && fused[i] != separate[i] {
			t.Fatal("clear fused multiplier did not preserve the even layout")
		}
	}
	for j := range output {
		var largest uint64
		highFactor := uint64(1) << (pairedHornerBits - digitLookupDiagonalBits(pairedHornerBits, j))
		for i, value := range decodedPhases[j] {
			var ideal uint64
			multiply := func(plane []uint64) uint64 {
				if arm.Layout == "paired" {
					return pairedHornerShift(plane, i)
				}
				return plane[i]
			}
			if j < arm.ActivePlanes {
				ideal = uint64(gap.digits[0])*multiply(input[j]) + pairedHornerLinearScale*left[j][i]
			}
			if j > 0 {
				ideal += highFactor * uint64(gap.digits[1]) * multiply(input[j-1])
			}
			err := int64(value - ideal)
			largest = max(largest, digitLookupAbsoluteWord(err))
			if i == 0 {
				observation.ZeroNativeTorus = append(observation.ZeroNativeTorus, err)
			}
		}
		observation.PeakNativeTorus = append(observation.PeakNativeTorus, largest)
	}
}

type pairedHornerProbe struct {
	Label        string                     `json:"label"`
	GapWord      int64                      `json:"gap_word"`
	GapInteger   int64                      `json:"gap_integer"`
	Address      int                        `json:"coarse_address"`
	Displacement int64                      `json:"address_displacement"`
	A2           int64                      `json:"coefficient_a2"`
	A3           int64                      `json:"coefficient_a3"`
	Target       int64                      `json:"target_at_zero"`
	InputSHA256  string                     `json:"input_sha256"`
	GapSHA256    string                     `json:"prepared_gap_sha256"`
	GapBytes     int                        `json:"prepared_gap_serialized_bytes"`
	GapIssueWall int64                      `json:"prepared_gap_issue_wall_ns"`
	GapIssueCPU  int64                      `json:"prepared_gap_issue_cpu_ns"`
	FirstArm     int                        `json:"first_arm"`
	Observations [4]pairedHornerObservation `json:"observations"`
}

type pairedHornerDraw struct {
	Draw         int                 `json:"draw"`
	KeySHA256    string              `json:"key_sha256"`
	KeyBytes     int64               `json:"serialized_key_bytes"`
	KeyGenWallNS int64               `json:"key_generation_wall_ns"`
	Probes       []pairedHornerProbe `json:"probes"`
}

func pairedHornerRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) pairedHornerDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	secret := client.SecretKey.GLWEKey.Value[0].Coeffs
	for _, bit := range secret {
		if bit > 1 {
			t.Fatal("non-binary source ring key")
		}
	}
	keyStart := time.Now()
	bank := client.GenBlindRotateKeyParallel()
	keygen := time.Since(keyStart).Nanoseconds()
	digest := sha256.New()
	bytes, err := bank.WriteTo(digest)
	fieldJetRequire(t, err)
	if bytes != int64(bank.ByteSize()) {
		t.Fatal("blind rotation key size mismatch")
	}
	result := pairedHornerDraw{Draw: draw, KeySHA256: fmt.Sprintf("%x", digest.Sum(nil)), KeyBytes: bytes, KeyGenWallNS: keygen}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	switched := tfhe.NewLWECiphertext(params)
	arms := []pairedHornerArm{pairedHornerTables(params, table, 4, false), pairedHornerTables(params, table, 4, true),
		pairedHornerTables(params, table, 6, false), pairedHornerTables(params, table, 6, true)}
	newPacket := func(word int64) tfhe.LWECiphertext[uint64] {
		return client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
	}
	warmup := newPacket(roster[0].GapWord)
	warmGap := digitPrepareExternal(t, pairedHornerBits, secret, digitLookupGap(roster[0].GapWord))
	for _, arm := range arms {
		raisedCubicSwitch(switched.Value, warmup.Value)
		pairedHornerLookup(br, switched, arm)
		_ = pairedHornerProduct(br, arm, warmGap)
	}
	for j, probe := range roster {
		packet := newPacket(probe.GapWord)
		raisedCubicSwitch(switched.Value, packet.Value)
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		a2, a3, paired := pairedHornerClearPlanes(table, address)
		gapInteger := digitLookupGap(probe.GapWord)
		separate, fused := pairedHornerClearOutputs(a2, a3, paired, gapInteger)
		gap := digitPrepareExternal(t, pairedHornerBits, secret, gapInteger)
		first := (draw + j) % len(arms)
		row := pairedHornerProbe{Label: probe.Label, GapWord: probe.GapWord, GapInteger: gapInteger, Address: address,
			Displacement: int64(address) - (probe.GapWord >> 35), A2: a2[0], A3: a3[0], Target: separate[0],
			InputSHA256: mvbDigest(packet.Value), GapSHA256: gap.digest, GapBytes: gap.bytes, GapIssueWall: gap.wall,
			GapIssueCPU: gap.cpu, FirstArm: first}
		for offset := range arms {
			i := (first + offset) % len(arms)
			arm := arms[i]
			var before, afterLookup, afterProduct runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			start := time.Now()
			raisedCubicSwitch(switched.Value, packet.Value)
			pairedHornerLookup(br, switched, arm)
			lookupWall, lookupCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&afterLookup)
			cpu = mvbCPU(t)
			start = time.Now()
			output := pairedHornerProduct(br, arm, gap)
			productWall, productCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&afterProduct)
			observation := pairedHornerObservation{Layout: arm.Layout, ActivePlanes: arm.ActivePlanes, OutputPlanes: len(output),
				LookupRotations: len(arm.Left.Luts) + len(arm.Right.Luts), ExternalProducts: arm.ActivePlanes + len(output) - 1,
				LookupWallNS: lookupWall, LookupCPUNS: lookupCPU, ProductWallNS: productWall, ProductCPUNS: productCPU,
				LookupAllocs: afterLookup.TotalAlloc - before.TotalAlloc, ProductAllocs: afterProduct.TotalAlloc - afterLookup.TotalAlloc}
			if arm.Layout == "paired" {
				observation.MonomialMoves = len(output)
			}
			pairedHornerDiagnostics(t, &observation, arm, output, secret, gap, a2, a3, paired, separate, fused)
			row.Observations[i] = observation
		}
		result.Probes = append(result.Probes, row)
	}
	return result
}

func TestBatch115PairedHorner(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B115_FIXTURE"), os.Getenv("MOLLU_B115_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 115 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(data, &fixture); err != nil {
		t.Fatal(err)
	}
	if fixture.Schema != "mollu/batch-102/fixture/v1" || fixture.Origin != -77 || fixture.Scale != 1<<17 ||
		fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("invalid Batch 102 fixture")
	}
	inputs := digitLookupRoster(t, fixture)
	roster := []mvbProbe{inputs[0], inputs[3], inputs[5], inputs[6]}
	table := cubicFold(t, fixture)
	var draws [2]pairedHornerDraw
	for i := range draws {
		t.Logf("paired Horner draw %d", i)
		draws[i] = pairedHornerRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := make(map[string]string)
	for _, name := range []string{"stories_paired_horner_test.go", "stories_asymmetric_digit_product_test.go", "stories_digit_lookup_test.go",
		"stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go",
		"stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	executable, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(executable)
	fieldJetRequire(t, err)
	receipt := map[string]any{
		"schema": "mollu/batch-115/paired-horner/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "sources_sha256": hashes, "draws": draws,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0), "source_degree": raisedCubicDegree,
		"source_profile": "b106/d3", "target_modulus_bits": digitLookupModulusBits, "base_bits": pairedHornerBits,
	}
	file, err := os.OpenFile(output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(receipt))
	fieldJetRequire(t, file.Close())
}

func TestBatch115PairedHornerClear(t *testing.T) {
	a2 := []int64{31, 0, -25, 0}
	a3 := []int64{-4, 0, 7, 0}
	paired := []int64{31, -4, -25, 7}
	separate, fused := pairedHornerClearOutputs(a2, a3, paired, 9)
	if separate[0] != 15836 || separate[2] != -12737 || fused[0] != separate[0] || fused[2] != separate[2] ||
		fused[1] != -2273 || fused[3] != 3305 {
		t.Fatalf("unexpected negacyclic paired result %v versus %v", fused, separate)
	}
}
