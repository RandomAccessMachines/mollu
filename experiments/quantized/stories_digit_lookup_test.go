package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

const digitLookupModulusBits = 59

func digitLookupDepth(baseBits int) int {
	return (digitLookupModulusBits + baseBits - 1) / baseBits
}

func digitLookupDenominatorBits(baseBits, plane int) int {
	return min(digitLookupModulusBits, baseBits*(plane+1))
}

func digitLookupDiagonalBits(baseBits, plane int) int {
	return digitLookupDenominatorBits(baseBits, plane) - baseBits*plane
}

func digitLookupGuardPlanes(baseBits int) int {
	if baseBits == 15 {
		return 3
	}
	return 4
}

func digitLookupEncode(word int64, baseBits, plane int) uint64 {
	return uint64(word) << (64 - digitLookupDenominatorBits(baseBits, plane))
}

func digitLookupGap(word int64) int64 {
	const unit int64 = 1 << 31
	lower, remainder := word>>31, word&(unit-1)
	if remainder > unit/2 || (remainder == unit/2 && lower&1 == 1) {
		return lower + 1
	}
	return lower
}

type digitLookupLayout struct {
	BaseBits int                        `json:"base_bits"`
	Layout   string                     `json:"layout"`
	Width    int                        `json:"lanes_per_rotation"`
	Planes   int                        `json:"full_planes"`
	Luts     []tfhe.LookUpTable[uint64] `json:"-"`
}

func digitLookupTables(params tfhe.Parameters[uint64], table [cubicCells][4]int64, baseBits, width int) digitLookupLayout {
	depth := digitLookupDepth(baseBits)
	luts := make([]tfhe.LookUpTable[uint64], (depth+width-1)/width)
	for i := range luts {
		luts[i] = tfhe.NewLUT(params)
	}
	for i := 0; i < cubicCoarseN; i++ {
		word := table[i/cubicCellWidth][3]
		for plane := 0; plane < depth; plane++ {
			luts[plane/width].Value[0].Coeffs[2*i+plane%width] = digitLookupEncode(word, baseBits, plane)
		}
	}
	name := "clean"
	if width == 2 {
		name = "interleaved"
	}
	return digitLookupLayout{BaseBits: baseBits, Layout: name, Width: width, Planes: depth, Luts: luts}
}

func digitLookupRotate(br *tfhe.Evaluator[uint64], switched tfhe.LWECiphertext[uint64], layout digitLookupLayout, out []tfhe.GLWECiphertext[uint64]) {
	for i, lut := range layout.Luts {
		first := i * layout.Width
		br.BlindRotateTo(out[first], switched, lut)
		if layout.Width == 2 && first+1 < len(out) {
			br.MonomialMulGLWETo(out[first+1], out[first], -1)
		}
	}
}

func digitLookupBinaryPhase(ct tfhe.GLWECiphertext[uint64], secret []uint64) []uint64 {
	phase := slices.Clone(ct.Value[0].Coeffs)
	mask := ct.Value[1].Coeffs
	for j, bit := range secret {
		if bit == 0 {
			continue
		}
		cut := len(phase) - j
		for i, value := range mask[:cut] {
			phase[j+i] += value
		}
		for i, value := range mask[cut:] {
			phase[i] -= value
		}
	}
	return phase
}

func digitLookupRotatedValue(lut []uint64, index int) uint64 {
	n := len(lut)
	position := index & (2*n - 1)
	if position >= n {
		return -lut[position-n]
	}
	return lut[position]
}

func digitLookupExpected(table [cubicCells][4]int64, address, coefficient int) int64 {
	if coefficient%2 != 0 {
		return 0
	}
	position := (address + coefficient/2) & (2*cubicCoarseN - 1)
	if position >= cubicCoarseN {
		return -table[(position-cubicCoarseN)/cubicCellWidth][3]
	}
	return table[position/cubicCellWidth][3]
}

// All lifted inputs here are integers in 2^-64 units, including errors.
func digitLookupRounded(value *big.Int, half *big.Int) int64 {
	var shifted big.Int
	return shifted.Rsh(shifted.Add(value, half), 64).Int64()
}

type digitLookupPrefix struct {
	Planes                int    `json:"planes"`
	Rotations             int    `json:"rotations"`
	WordAtZero            int64  `json:"decoded_word_at_zero"`
	WrongCoefficients     int    `json:"wrong_ring_coefficients"`
	CellsOutside          int    `json:"digit_cells_at_or_beyond_half"`
	ZeroCellsOutside      int    `json:"coefficient_zero_cells_at_or_beyond_half"`
	PeakCellNumerator     string `json:"peak_cell_numerator"`
	ZeroPeakCellNumerator string `json:"coefficient_zero_peak_cell_numerator"`
}

func digitLookupReadPrefix(phases [][]uint64, words []int64, baseBits, keep, width int) digitLookupPrefix {
	const modulusMask = 1<<digitLookupModulusBits - 1
	depth := len(phases)
	half := new(big.Int).Lsh(big.NewInt(1), 63)
	var maximum, zeroMaximum, digit, residual, delta, absolute, previous, previousDelta big.Int
	result := digitLookupPrefix{Planes: keep, Rotations: (keep + width - 1) / width}
	for i, word := range words {
		previous.SetInt64(0)
		previousDelta.SetInt64(0)
		var decoded uint64
		for plane := 0; plane < depth; plane++ {
			scale := uint(digitLookupDiagonalBits(baseBits, plane))
			if plane < keep {
				value := phases[plane][i]
				digit.SetInt64(int64(value))
				digit.Sub(digit.Lsh(&digit, scale), &previous)
				decoded += uint64(digitLookupRounded(&digit, half)) << (plane * baseBits)
				previous.SetInt64(int64(value))
				delta.SetInt64(int64(value - digitLookupEncode(word, baseBits, plane)))
				residual.Sub(residual.Lsh(&delta, scale), &previousDelta)
				previousDelta.Set(&delta)
			} else if plane == keep {
				decoded += uint64(digitLookupRounded(digit.Neg(&previous), half)) << (plane * baseBits)
				// The omitted plane leaves -word/B^keep in this digit.
				delta.SetInt64(word)
				delta.Lsh(&delta, uint(64-digitLookupDenominatorBits(baseBits, plane-1)))
				residual.Neg(residual.Add(&delta, &previousDelta))
			} else {
				residual.SetInt64(0)
			}
			absolute.Abs(&residual)
			if absolute.Cmp(&maximum) > 0 {
				maximum.Set(&absolute)
			}
			if i == 0 && absolute.Cmp(&zeroMaximum) > 0 {
				zeroMaximum.Set(&absolute)
			}
			if absolute.Cmp(half) >= 0 {
				result.CellsOutside++
				if i == 0 {
					result.ZeroCellsOutside++
				}
			}
		}
		if decoded&modulusMask != uint64(word)&modulusMask {
			result.WrongCoefficients++
		}
		if i == 0 {
			result.WordAtZero = int64((decoded&modulusMask)<<(64-digitLookupModulusBits)) >> (64 - digitLookupModulusBits)
		}
	}
	result.PeakCellNumerator = maximum.String()
	result.ZeroPeakCellNumerator = zeroMaximum.String()
	return result
}

type digitLookupReading struct {
	BaseBits           int                 `json:"base_bits"`
	Layout             string              `json:"layout"`
	Rotations          int                 `json:"full_rotations"`
	WallNS             int64               `json:"lookup_wall_ns"`
	CPUTimeNS          int64               `json:"lookup_process_cpu_ns"`
	AllocatedBytes     uint64              `json:"lookup_allocated_bytes"`
	ZeroErrors         []int64             `json:"coefficient_zero_torus_errors"`
	PeakErrors         []uint64            `json:"peak_native_torus_errors"`
	Prefixes           []digitLookupPrefix `json:"prefixes"`
	ProductDiagnostics []any               `json:"product_diagnostics,omitempty"`
}

type digitLookupProbe struct {
	mvbProbe
	InputSHA256  string               `json:"input_sha256"`
	AddressWord  int                  `json:"coarse_address"`
	Nominal      int64                `json:"nominal_address"`
	Displacement int64                `json:"address_displacement"`
	GapInteger   int64                `json:"gap_integer"`
	Coefficient  int64                `json:"coefficient_a3"`
	FirstArm     int                  `json:"first_arm"`
	Readings     []digitLookupReading `json:"readings"`
}

type digitLookupDraw struct {
	Draw            int                `json:"draw"`
	KeySHA256       string             `json:"key_sha256"`
	KeyBytes        int64              `json:"serialized_key_bytes"`
	KeyGenerationNS int64              `json:"key_generation_wall_ns"`
	Probes          []digitLookupProbe `json:"probes"`
}

func digitLookupRoster(t *testing.T, fixture cubicFixture) []mvbProbe {
	t.Helper()
	archived := map[string]mvbProbe{}
	for _, probe := range fixture.Probes {
		archived[probe.Label] = probe
	}
	result := []mvbProbe{{Label: "witness:5:113:0", GapWord: 126909080447}}
	for _, label := range []string{"model:259:421:0", "model:259:421:1", "model:273:426:5", "edge:-272:1", "edge:272:-1", "limit:-4864", "limit:4864"} {
		probe, exists := archived[label]
		if !exists {
			t.Fatalf("missing frozen lookup probe %s", label)
		}
		result = append(result, probe)
	}
	return result
}

func digitLookupAbsoluteWord(word int64) uint64 {
	if word < 0 {
		return -uint64(word)
	}
	return uint64(word)
}

func digitLookupReadPlanes(t *testing.T, out []tfhe.GLWECiphertext[uint64], layout digitLookupLayout,
	address int, secret []uint64, words []int64) (zero []int64, peak []uint64, prefixes []digitLookupPrefix) {
	t.Helper()
	phases := make([][]uint64, len(out))
	for plane, ct := range out {
		phase := digitLookupBinaryPhase(ct, secret)
		phases[plane] = phase
		sample := ct.AsLWECiphertext(0)
		if phase[0] != mvbDotPhase(sample, secret) {
			t.Fatal("ring extraction and exact coefficient-zero phase differ")
		}
		lut := layout.Luts[plane/layout.Width].Value[0].Coeffs
		offset := 2*address + plane%layout.Width
		var largest uint64
		for i, value := range phase {
			word := digitLookupRotatedValue(lut, i+offset)
			if (layout.Width == 1 || i == 0) && word != digitLookupEncode(words[i], layout.BaseBits, plane) {
				t.Fatal("signed rotation and independent target disagree")
			}
			error := int64(value - word)
			largest = max(largest, digitLookupAbsoluteWord(error))
			if i == 0 {
				zero = append(zero, error)
			}
		}
		peak = append(peak, largest)
	}
	for _, keep := range []int{1, 2, digitLookupGuardPlanes(layout.BaseBits), layout.Planes} {
		prefixes = append(prefixes, digitLookupReadPrefix(phases, words, layout.BaseBits, keep, layout.Width))
	}
	return zero, peak, prefixes
}

type digitLookupProductHook func(t *testing.T, baseBits int, layout string, label string, reachedLaneWord, gapWord int64,
	coefficient, gap []tfhe.GLWECiphertext[uint64], secret []uint64) any

func digitLookupProductProbes(t *testing.T, product digitLookupProductHook, layout digitLookupLayout, label string, word, gap int64,
	source []tfhe.GLWECiphertext[uint64], client *tfhe.Encryptor[uint64]) []any {
	t.Helper()
	if product == nil || layout.Width != 1 || (label != "witness:5:113:0" && label != "model:273:426:5") {
		return nil
	}
	gapPlanes := make([]tfhe.GLWECiphertext[uint64], layout.Planes)
	for j := range gapPlanes {
		plaintext := tfhe.NewGLWEPlaintext(client.Params)
		plaintext.Value.Coeffs[0] = digitLookupEncode(gap, layout.BaseBits, j)
		gapPlanes[j] = client.EncryptGLWEPlaintext(plaintext)
	}
	var observations []any
	guard := digitLookupGuardPlanes(layout.BaseBits)
	for _, shape := range [][2]int{{1, 1}, {2, 2}, {2, layout.Planes}, {guard, guard}, {layout.Planes, layout.Planes}} {
		observations = append(observations, product(t, layout.BaseBits, layout.Layout, label, word, gap,
			source[:shape[0]], gapPlanes[:shape[1]], client.SecretKey.GLWEKey.Value[0].Coeffs))
	}
	return observations
}

func digitLookupRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64, product digitLookupProductHook) digitLookupDraw {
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
		t.Fatal("blind-rotation key size mismatch")
	}
	result := digitLookupDraw{Draw: draw, KeySHA256: fmt.Sprintf("%x", digest.Sum(nil)), KeyBytes: bytes, KeyGenerationNS: keygen}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	layouts := []digitLookupLayout{
		digitLookupTables(params, table, 15, 1), digitLookupTables(params, table, 15, 2),
		digitLookupTables(params, table, 10, 1), digitLookupTables(params, table, 10, 2),
	}
	outputs := make([][]tfhe.GLWECiphertext[uint64], len(layouts))
	for i, layout := range layouts {
		outputs[i] = make([]tfhe.GLWECiphertext[uint64], layout.Planes)
		for j := range outputs[i] {
			outputs[i][j] = tfhe.NewGLWECiphertext(params)
		}
	}
	switched := tfhe.NewLWECiphertext(params)
	packet := func(probe mvbProbe) tfhe.LWECiphertext[uint64] {
		return client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(probe.GapWord)})
	}
	for i, layout := range layouts {
		raisedCubicSwitch(switched.Value, packet(roster[0]).Value)
		digitLookupRotate(br, switched, layout, outputs[i])
	}
	for j, probe := range roster {
		input := packet(probe)
		raisedCubicSwitch(switched.Value, input.Value)
		for _, word := range switched.Value {
			if br.ModSwitch(word) != 2*int(word>>53) {
				t.Fatal("lookup input left the even address lattice")
			}
		}
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		words := make([]int64, params.PolyRank())
		for i := range words {
			words[i] = digitLookupExpected(table, address, i)
		}
		nominal := probe.GapWord >> 35
		first := (draw + j) % len(layouts)
		observation := digitLookupProbe{mvbProbe: probe, InputSHA256: mvbDigest(input.Value), AddressWord: address, Nominal: nominal,
			Displacement: int64(address) - nominal, GapInteger: digitLookupGap(probe.GapWord), Coefficient: words[0], FirstArm: first,
			Readings: make([]digitLookupReading, len(layouts))}
		for offset := range layouts {
			i := (first + offset) % len(layouts)
			layout := layouts[i]
			out := outputs[i]
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			start := time.Now()
			raisedCubicSwitch(switched.Value, input.Value)
			digitLookupRotate(br, switched, layout, out)
			wall := time.Since(start).Nanoseconds()
			cpu = mvbCPU(t) - cpu
			runtime.ReadMemStats(&after)
			zero, peak, prefixes := digitLookupReadPlanes(t, out, layout, address, secret, words)
			observation.Readings[i] = digitLookupReading{BaseBits: layout.BaseBits, Layout: layout.Layout, Rotations: len(layout.Luts),
				WallNS: wall, CPUTimeNS: cpu, AllocatedBytes: after.TotalAlloc - before.TotalAlloc, ZeroErrors: zero, PeakErrors: peak,
				Prefixes: prefixes, ProductDiagnostics: digitLookupProductProbes(t, product, layout, probe.Label, words[0], observation.GapInteger, out, client)}
		}
		result.Probes = append(result.Probes, observation)
	}
	return result
}

func runDigitLookupCampaign(t *testing.T, product digitLookupProductHook) {
	t.Helper()
	fixturePath, output := os.Getenv("MOLLU_B111_FIXTURE"), os.Getenv("MOLLU_B111_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 111 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(data, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" ||
		fixture.Origin != -77 || fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} ||
		len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatalf("invalid Batch 102 fixture: %v", err)
	}
	table := cubicFold(t, fixture)
	roster := digitLookupRoster(t, fixture)
	var draws [2]digitLookupDraw
	for i := range draws {
		t.Logf("digit-coordinate lookup draw %d", i)
		draws[i] = digitLookupRun(t, i, roster, table, product)
		runtime.GC()
	}
	hashes := make(map[string]string)
	for _, name := range []string{"stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	executable, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(executable)
	fieldJetRequire(t, err)
	receipt := map[string]any{
		"schema": "mollu/batch-111/digit-lookup/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "sources_sha256": hashes, "draws": draws,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0), "source_degree": raisedCubicDegree,
		"source_profile": "b106/d3", "target_modulus_bits": digitLookupModulusBits,
		"timing_scope": "round address, rotate accumulator per LUT, make odd interleaved coordinates constant",
	}
	file, err := os.OpenFile(output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(receipt))
	fieldJetRequire(t, file.Close())
}

func TestBatch111DigitLookup(t *testing.T) {
	runDigitLookupCampaign(t, nil)
}

func TestBatch111DigitEncoding(t *testing.T) {
	for _, baseBits := range []int{10, 15} {
		depth := digitLookupDepth(baseBits)
		for _, word := range []int64{-2648, -1024, -512, -1, 0, 1, 511, 512, 1024, 2648} {
			phases := make([][]uint64, depth)
			for i := range phases {
				phases[i] = []uint64{digitLookupEncode(word, baseBits, i)}
			}
			full := digitLookupReadPrefix(phases, []int64{word}, baseBits, depth, 1)
			if full.WordAtZero != word || full.WrongCoefficients != 0 || full.PeakCellNumerator != "0" {
				t.Fatalf("radix %d word %d: %+v", baseBits, word, full)
			}
		}
	}
	for input, want := range map[int64]int64{0: 0, 1 << 30: 0, -(1 << 30): 0, 3 << 30: 2, -(3 << 30): -2, 126909080447: 59} {
		if got := digitLookupGap(input); got != want {
			t.Fatalf("gap word %d rounded to %d, want %d", input, got, want)
		}
	}
	one := digitLookupReadPrefix([][]uint64{{digitLookupEncode(-2648, 10, 0)}, nil, nil, nil, nil, nil}, []int64{-2648}, 10, 1, 1)
	if one.WordAtZero != 424 || one.WrongCoefficients != 1 || one.ZeroCellsOutside != 1 {
		t.Fatalf("one-plane trim should fail with a base-sized carry: %+v", one)
	}
}
