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

type guardedCubicLayout struct {
	luts  [2][preparedCubicDepth]tfhe.LookUpTable[uint64]
	tiles [2]preparedCubicCT
	cuts  [2]int
}

func guardedCubicLayoutFor(params tfhe.Parameters[uint64], luts [2][preparedCubicDepth]tfhe.LookUpTable[uint64], cuts [2]int) guardedCubicLayout {
	var tiles [2]preparedCubicCT
	for j, cut := range cuts {
		clear(luts[j][cut:])
		for plane := 0; plane < cut; plane++ {
			if len(luts[j][plane].Value) != 0 {
				tiles[j][plane] = tfhe.NewGLWECiphertext(params)
			}
		}
	}
	return guardedCubicLayout{luts: luts, tiles: tiles, cuts: cuts}
}

type guardedCubicArm struct {
	Cuts          [2]int                  `json:"plane_cutoffs"`
	Rotations     int                     `json:"lookup_rotations"`
	Counts        [3]int                  `json:"external_products"`
	LookupWall    int64                   `json:"lookup_wall_ns"`
	LookupCPU     int64                   `json:"lookup_process_cpu_ns"`
	LookupAllocs  uint64                  `json:"lookup_allocated_bytes"`
	ProductWall   int64                   `json:"product_wall_ns"`
	ProductCPU    int64                   `json:"product_process_cpu_ns"`
	ProductAllocs uint64                  `json:"product_allocated_bytes"`
	Output        preparedCubicDiagnostic `json:"output"`
}

type guardedCubicObservation struct {
	Label        string                `json:"label"`
	InputSHA256  string                `json:"input_sha256"`
	GapWord      int64                 `json:"gap_word"`
	Gap          int64                 `json:"gap_integer"`
	Address      int                   `json:"coarse_address"`
	Displacement int64                 `json:"address_displacement"`
	First        int                   `json:"first_arm"`
	Issue        [3]preparedCubicIssue `json:"prepared_powers"`
	Arms         [2]guardedCubicArm    `json:"arms"`
}

type guardedCubicDraw struct {
	Draw     int                       `json:"draw"`
	KeySHA   string                    `json:"key_sha256"`
	KeyBytes int64                     `json:"serialized_key_bytes"`
	KeyGen   int64                     `json:"key_generation_wall_ns"`
	Probes   []guardedCubicObservation `json:"probes"`
}

func guardedCubicRoster(t *testing.T, fixture cubicFixture) []mvbProbe {
	t.Helper()
	table := make(map[string]mvbProbe)
	for _, probe := range fixture.Probes {
		table[probe.Label] = probe
	}
	result := []mvbProbe{{Label: "witness:5:113:0", GapWord: 126909080447}}
	for _, label := range []string{"model:259:421:2", "model:169:160:0", "model:416:457:1", "edge:-1024:1", "limit:4864"} {
		probe, exists := table[label]
		if !exists {
			t.Fatalf("missing guarded-cubic probe %s", label)
		}
		result = append(result, probe)
	}
	return result
}

func guardedCubicRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) guardedCubicDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	secret := client.SecretKey.GLWEKey.Value[0].Coeffs
	for _, bit := range secret {
		if bit > 1 {
			t.Fatal("non-binary source ring key")
		}
	}
	start := time.Now()
	bank := client.GenBlindRotateKeyParallel()
	keygen := time.Since(start).Nanoseconds()
	digest := sha256.New()
	bytes, err := bank.WriteTo(digest)
	fieldJetRequire(t, err)
	if bytes != int64(bank.ByteSize()) {
		t.Fatal("blind rotation key footprint mismatch")
	}
	result := guardedCubicDraw{Draw: draw, KeySHA: fmt.Sprintf("%x", digest.Sum(nil)), KeyBytes: bytes, KeyGen: keygen}
	eval := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	luts, full := preparedCubicTables(params, table)
	layouts := [2]guardedCubicLayout{{luts: luts, tiles: full, cuts: [2]int{6, 6}}, guardedCubicLayoutFor(params, luts, [2]int{5, 4})}
	switched := tfhe.NewLWECiphertext(params)
	encrypt := func(word int64) tfhe.LWECiphertext[uint64] {
		return client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
	}
	warmup := encrypt(roster[0].GapWord)
	warmPowers, _ := preparedCubicIssuePowers(t, client, digitLookupGap(roster[0].GapWord))
	for _, layout := range layouts {
		raisedCubicSwitch(switched.Value, warmup.Value)
		preparedCubicLookup(eval, switched, layout.luts, layout.tiles)
		preparedCubicEvaluate(eval, layout.tiles, warmPowers, true)
	}
	for j, probe := range roster {
		packet := encrypt(probe.GapWord)
		raisedCubicSwitch(switched.Value, packet.Value)
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		gap := digitLookupGap(probe.GapWord)
		_, _, clearCubic := preparedCubicClear(table, address, gap)
		powers, issued := preparedCubicIssuePowers(t, client, gap)
		first := (draw + j) % 2
		line := guardedCubicObservation{Label: probe.Label, InputSHA256: mvbDigest(packet.Value), GapWord: probe.GapWord,
			Gap: gap, Address: address, Displacement: int64(address) - (probe.GapWord >> 35), First: first, Issue: issued}
		for offset := range layouts {
			arm := (first + offset) % 2
			layout := layouts[arm]
			var before, afterLookup, afterProduct runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start := mvbCPU(t), time.Now()
			raisedCubicSwitch(switched.Value, packet.Value)
			rotations := preparedCubicLookup(eval, switched, layout.luts, layout.tiles)
			lookupWall, lookupCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&afterLookup)
			cpu, start = mvbCPU(t), time.Now()
			output, counts := preparedCubicEvaluate(eval, layout.tiles, powers, true)
			productWall, productCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&afterProduct)
			line.Arms[arm] = guardedCubicArm{Cuts: layout.cuts, Rotations: rotations, Counts: counts,
				LookupWall: lookupWall, LookupCPU: lookupCPU, LookupAllocs: afterLookup.TotalAlloc - before.TotalAlloc,
				ProductWall: productWall, ProductCPU: productCPU, ProductAllocs: afterProduct.TotalAlloc - afterLookup.TotalAlloc,
				Output: preparedCubicRead(output[2], secret, clearCubic[2])}
		}
		result.Probes = append(result.Probes, line)
	}
	return result
}

func TestBatch117GuardedCubic(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B117_FIXTURE"), os.Getenv("MOLLU_B117_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 117 receipt")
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
	table := cubicFold(t, fixture)
	roster := guardedCubicRoster(t, fixture)
	var draws [2]guardedCubicDraw
	for i := range draws {
		t.Logf("guarded even-output cubic draw %d", i)
		draws[i] = guardedCubicRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := map[string]string{}
	for _, name := range []string{"stories_guarded_cubic_test.go", "stories_prepared_cubic_test.go", "stories_asymmetric_digit_product_test.go",
		"stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(exe)
	fieldJetRequire(t, err)
	receipt := map[string]any{"schema": "mollu/batch-117/guarded-cubic/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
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
