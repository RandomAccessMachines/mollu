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

const preparedCubicBits = 10
const preparedCubicDepth = 6

type preparedCubicCT [preparedCubicDepth]tfhe.GLWECiphertext[uint64]
type preparedCubicPowers [3][]tfhe.FFTGGSWCiphertext[uint64]

func preparedCubicScale(row [4]int64) [4]int64 {
	return [4]int64{row[0] << 27, row[1] << 18, row[2] << 9, row[3]}
}

func preparedCubicTables(params tfhe.Parameters[uint64], table [cubicCells][4]int64) (
	luts [2][preparedCubicDepth]tfhe.LookUpTable[uint64], result [2]preparedCubicCT,
) {
	for tile := range luts {
		for plane := range luts[tile] {
			if tile == 0 && plane == 0 {
				continue // Both public scaled coefficients are divisible by 2^10.
			}
			luts[tile][plane] = tfhe.NewLUT(params)
			result[tile][plane] = tfhe.NewGLWECiphertext(params)
			for i := 0; i < cubicCoarseN; i++ {
				row := preparedCubicScale(table[i/cubicCellWidth])
				for lane := 0; lane < 2; lane++ {
					luts[tile][plane].Value[0].Coeffs[2*i+lane] = digitLookupEncode(row[2*tile+lane], preparedCubicBits, plane)
				}
			}
		}
	}
	return
}

func preparedCubicLookup(e *tfhe.Evaluator[uint64], input tfhe.LWECiphertext[uint64],
	luts [2][preparedCubicDepth]tfhe.LookUpTable[uint64], result [2]preparedCubicCT,
) int {
	rotations := 0
	for tile := range luts {
		for plane, lut := range luts[tile] {
			if len(lut.Value) != 0 {
				e.BlindRotateTo(result[tile][plane], input, lut)
				rotations++
			}
		}
	}
	return rotations
}

type preparedCubicIssue struct {
	Word   int64   `json:"word"`
	Digits []int64 `json:"balanced_digits"`
	Bytes  int     `json:"serialized_bytes"`
	SHA256 string  `json:"sha256"`
	WallNS int64   `json:"issue_wall_ns"`
	CPU    int64   `json:"issue_process_cpu_ns"`
}

func preparedCubicIssuePowers(t *testing.T, issuer *tfhe.Encryptor[uint64], gap int64) (preparedCubicPowers, [3]preparedCubicIssue) {
	t.Helper()
	var out preparedCubicPowers
	var receipts [3]preparedCubicIssue
	pt := tfhe.NewGLWEPlaintext(issuer.Params)
	word := int64(1)
	widths := [3]int{2, 3, 5}
	for power := range out {
		word *= gap
		row := preparedCubicIssue{Word: word, Digits: make([]int64, widths[power])}
		remaining := word
		for j := range row.Digits {
			lowHigh := digitExternalGapDigits(remaining, preparedCubicBits)
			row.Digits[j], remaining = lowHigh[0], lowHigh[1]
		}
		if remaining != 0 {
			t.Fatal("gap power overflows the prepared digit shape")
		}
		out[power] = make([]tfhe.FFTGGSWCiphertext[uint64], len(row.Digits))
		cpu, start := mvbCPU(t), time.Now()
		for j, digit := range row.Digits {
			pt.Value.Coeffs[0] = uint64(digit)
			out[power][j] = issuer.EncryptFFTGGSWPoly(pt.Value, issuer.Params.BlindRotateParams())
		}
		row.WallNS, row.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
		digest := sha256.New()
		for _, digit := range out[power] {
			written, err := digit.WriteTo(digest)
			fieldJetRequire(t, err)
			if int(written) != digit.ByteSize() {
				t.Fatal("unexpected prepared power serialization size")
			}
			row.Bytes += int(written)
		}
		row.SHA256 = fmt.Sprintf("%x", digest.Sum(nil))
		receipts[power] = row
	}
	return out, receipts
}

// A positive public B shift carries only one upper-radix correction and
// projects overshoots to zero. Do not branch on the encrypted digit values.
func preparedCubicExternal(e *tfhe.Evaluator[uint64], input preparedCubicCT, digits []tfhe.FFTGGSWCiphertext[uint64]) (preparedCubicCT, int) {
	var out preparedCubicCT
	var top tfhe.GLWECiphertext[uint64]
	products := 0
	for j, digit := range digits {
		for i := 0; i+j < len(out); i++ {
			if len(input[i].Value) == 0 {
				continue
			}
			if len(out[i+j].Value) == 0 {
				out[i+j] = tfhe.NewGLWECiphertext(e.Params)
			}
			if j > 0 && i+j == len(out)-1 {
				if len(top.Value) == 0 {
					top = tfhe.NewGLWECiphertext(e.Params)
				}
				e.ExternalProdGLWETo(top, digit, input[i])
				e.ScalarMulAddGLWETo(out[i+j], top, 2)
			} else {
				e.ExternalProdAddGLWETo(out[i+j], digit, input[i])
			}
			products++
		}
	}
	return out, products
}

func preparedCubicMove(e *tfhe.Evaluator[uint64], input preparedCubicCT) (out preparedCubicCT) {
	for j, ct := range input {
		if len(ct.Value) != 0 {
			out[j] = e.MonomialMulGLWE(ct, -1)
		}
	}
	return
}

func preparedCubicAdd(e *tfhe.Evaluator[uint64], output *preparedCubicCT, extra preparedCubicCT) {
	for j, ct := range extra {
		if len(ct.Value) == 0 {
			continue
		}
		if len(output[j].Value) == 0 {
			output[j] = ct.Copy()
		} else {
			e.AddGLWETo(output[j], output[j], ct)
		}
	}
}

func preparedCubicEvaluate(e *tfhe.Evaluator[uint64], tiles [2]preparedCubicCT, powers preparedCubicPowers,
	parallel bool,
) (stages [3]preparedCubicCT, counts [3]int) {
	if parallel {
		low, n := preparedCubicExternal(e, tiles[0], powers[0])
		counts[0] = n
		stages[0] = preparedCubicMove(e, low)
		preparedCubicAdd(e, &stages[0], tiles[0])
		stages[1], counts[1] = preparedCubicExternal(e, tiles[1], powers[1])
		preparedCubicAdd(e, &stages[1], stages[0])
		high, n := preparedCubicExternal(e, tiles[1], powers[2])
		counts[2] = n
		stages[2] = preparedCubicMove(e, high)
		preparedCubicAdd(e, &stages[2], stages[1])
	} else {
		stages[0], counts[0] = preparedCubicExternal(e, preparedCubicMove(e, tiles[1]), powers[0])
		preparedCubicAdd(e, &stages[0], tiles[1])
		stages[1], counts[1] = preparedCubicExternal(e, stages[0], powers[0])
		preparedCubicAdd(e, &stages[1], preparedCubicMove(e, tiles[0]))
		stages[2], counts[2] = preparedCubicExternal(e, stages[1], powers[0])
		preparedCubicAdd(e, &stages[2], tiles[0])
	}
	return
}

func preparedCubicClear(table [cubicCells][4]int64, address int, gap int64,
) (tiles [2][]int64, horner [3][]int64, parallel [3][]int64) {
	for j := range tiles {
		tiles[j] = make([]int64, raisedCubicDegree)
	}
	for i := 0; i < raisedCubicDegree; i += 2 {
		position := (address + i/2) & (2*cubicCoarseN - 1)
		row := preparedCubicScale(table[(position&(cubicCoarseN-1))/cubicCellWidth])
		if position >= cubicCoarseN {
			for j := range row {
				row[j] = -row[j]
			}
		}
		tiles[0][i], tiles[0][i+1] = row[0], row[1]
		tiles[1][i], tiles[1][i+1] = row[2], row[3]
	}
	for stage := range horner {
		horner[stage] = make([]int64, raisedCubicDegree)
		parallel[stage] = make([]int64, raisedCubicDegree)
	}
	for i := range tiles[0] {
		shift := func(p []int64) int64 {
			if i+1 < len(p) {
				return p[i+1]
			}
			return -p[0]
		}
		horner[0][i] = gap*shift(tiles[1]) + tiles[1][i]
		horner[1][i] = gap*horner[0][i] + shift(tiles[0])
		horner[2][i] = gap*horner[1][i] + tiles[0][i]
		parallel[0][i] = tiles[0][i] + gap*shift(tiles[0])
		parallel[1][i] = parallel[0][i] + gap*gap*tiles[1][i]
		parallel[2][i] = parallel[1][i] + gap*gap*gap*shift(tiles[1])
	}
	return
}

type preparedCubicDiagnostic struct {
	AtZero         int64             `json:"expected_at_zero"`
	SelectedPhases [6]int64          `json:"selected_torus_phases"`
	Residual       digitLookupPrefix `json:"lift_residual"`
	EvenMismatches int               `json:"even_coefficient_mismatches"`
}

func preparedCubicRead(ct preparedCubicCT, secret []uint64, expected []int64) preparedCubicDiagnostic {
	observation := preparedCubicDiagnostic{AtZero: expected[0]}
	phases := make([][]uint64, len(ct))
	zero := make([]uint64, len(secret))
	for j, c := range ct {
		phases[j] = zero
		if len(c.Value) != 0 {
			phases[j] = digitLookupBinaryPhase(c, secret)
		}
		observation.SelectedPhases[j] = int64(phases[j][0])
	}
	observation.Residual = digitLookupReadPrefix(phases, expected, preparedCubicBits, len(ct), 1)
	decoded := digitExternalDecode(phases, len(secret), preparedCubicBits)
	for i := 0; i < len(decoded); i += 2 {
		if decoded[i] != expected[i] {
			observation.EvenMismatches++
		}
	}
	return observation
}

type preparedCubicArm struct {
	Name   string                     `json:"name"`
	Counts [3]int                     `json:"external_products"`
	Stages [3]preparedCubicDiagnostic `json:"stages"`
	WallNS int64                      `json:"product_wall_ns"`
	CPU    int64                      `json:"product_process_cpu_ns"`
	Allocs uint64                     `json:"product_allocated_bytes"`
}

type preparedCubicObservation struct {
	Label        string                     `json:"label"`
	InputSHA256  string                     `json:"input_sha256"`
	GapWord      int64                      `json:"gap_word"`
	Gap          int64                      `json:"gap_integer"`
	Address      int                        `json:"coarse_address"`
	Displacement int64                      `json:"address_displacement"`
	First        int                        `json:"first_arm"`
	Issue        [3]preparedCubicIssue      `json:"prepared_powers"`
	Inputs       [2]preparedCubicDiagnostic `json:"tiles"`
	Rotations    int                        `json:"lookup_rotations"`
	LookupWall   int64                      `json:"lookup_wall_ns"`
	LookupCPU    int64                      `json:"lookup_process_cpu_ns"`
	LookupAllocs uint64                     `json:"lookup_allocated_bytes"`
	Arms         [2]preparedCubicArm        `json:"arms"`
}

type preparedCubicDraw struct {
	Index   int                        `json:"draw"`
	KeySHA  string                     `json:"key_sha256"`
	KeySize int64                      `json:"serialized_key_bytes"`
	Probes  []preparedCubicObservation `json:"probes"`
}

func preparedCubicRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) preparedCubicDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	secret := client.SecretKey.GLWEKey.Value[0].Coeffs
	bank := client.GenBlindRotateKeyParallel()
	hash := sha256.New()
	keySize, err := bank.WriteTo(hash)
	fieldJetRequire(t, err)
	if keySize != int64(bank.ByteSize()) {
		t.Fatal("wrong blind-rotation key size")
	}
	receipt := preparedCubicDraw{Index: draw, KeySHA: fmt.Sprintf("%x", hash.Sum(nil)), KeySize: keySize}
	eval := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	luts, tiles := preparedCubicTables(params, table)
	switched := tfhe.NewLWECiphertext(params)
	packet := func(word int64) tfhe.LWECiphertext[uint64] {
		return client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
	}
	raisedCubicSwitch(switched.Value, packet(roster[0].GapWord).Value)
	preparedCubicLookup(eval, switched, luts, tiles)
	warmup, _ := preparedCubicIssuePowers(t, client, digitLookupGap(roster[0].GapWord))
	preparedCubicEvaluate(eval, tiles, warmup, false)
	preparedCubicEvaluate(eval, tiles, warmup, true)
	for index, probe := range roster {
		input := packet(probe.GapWord)
		gap := digitLookupGap(probe.GapWord)
		powers, issuance := preparedCubicIssuePowers(t, client, gap)
		first := (draw + index) % 2
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, start := mvbCPU(t), time.Now()
		raisedCubicSwitch(switched.Value, input.Value)
		rotations := preparedCubicLookup(eval, switched, luts, tiles)
		observation := preparedCubicObservation{Label: probe.Label, InputSHA256: mvbDigest(input.Value), GapWord: probe.GapWord,
			Gap: gap, First: first, Issue: issuance, Rotations: rotations, LookupWall: time.Since(start).Nanoseconds(), LookupCPU: mvbCPU(t) - cpu}
		runtime.ReadMemStats(&after)
		observation.LookupAllocs = after.TotalAlloc - before.TotalAlloc
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		observation.Address, observation.Displacement = address, int64(address)-(probe.GapWord>>35)
		clearTiles, clearHorner, clearParallel := preparedCubicClear(table, address, gap)
		for i := range clearHorner[2] {
			if clearHorner[2][i] != clearParallel[2][i] {
				t.Fatal("full cubic schedules differ on clear coefficients")
			}
		}
		for i := range tiles {
			observation.Inputs[i] = preparedCubicRead(tiles[i], secret, clearTiles[i])
		}
		for offset := 0; offset < 2; offset++ {
			arm := (first + offset) % 2
			runtime.ReadMemStats(&before)
			cpu, start = mvbCPU(t), time.Now()
			outputs, counts := preparedCubicEvaluate(eval, tiles, powers, arm == 1)
			reading := preparedCubicArm{Name: [2]string{"horner", "prepared_powers"}[arm], Counts: counts,
				WallNS: time.Since(start).Nanoseconds(), CPU: mvbCPU(t) - cpu}
			runtime.ReadMemStats(&after)
			reading.Allocs = after.TotalAlloc - before.TotalAlloc
			for s := range outputs {
				if arm == 0 {
					reading.Stages[s] = preparedCubicRead(outputs[s], secret, clearHorner[s])
				} else {
					reading.Stages[s] = preparedCubicRead(outputs[s], secret, clearParallel[s])
				}
			}
			observation.Arms[arm] = reading
		}
		receipt.Probes = append(receipt.Probes, observation)
	}
	return receipt
}

func TestBatch116PreparedCubic(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B116_FIXTURE"), os.Getenv("MOLLU_B116_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 116 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(data, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" ||
		fixture.Origin != -77 || fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("wrong Batch 102 fixture")
	}
	all := digitLookupRoster(t, fixture)
	roster := []mvbProbe{all[0], all[3], all[5], all[6]}
	table := cubicFold(t, fixture)
	var draws [2]preparedCubicDraw
	for i := range draws {
		t.Logf("prepared full cubic draw %d", i)
		draws[i] = preparedCubicRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := map[string]string{}
	for _, name := range []string{"stories_prepared_cubic_test.go", "stories_asymmetric_digit_product_test.go", "stories_digit_lookup_test.go",
		"stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(exe)
	fieldJetRequire(t, err)
	receipt := map[string]any{"schema": "mollu/batch-116/prepared-cubic/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "sources_sha256": hashes, "draws": draws,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0), "source_degree": raisedCubicDegree,
		"source_profile": "b106/d3", "target_modulus_bits": digitLookupModulusBits, "base_bits": preparedCubicBits}
	file, err := os.OpenFile(output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(receipt))
	fieldJetRequire(t, file.Close())
}
