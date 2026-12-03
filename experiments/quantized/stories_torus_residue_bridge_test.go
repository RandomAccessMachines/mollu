package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

var residueBridgePrimes = [2]uint64{786433, 5767169}

// The torus source modulus is 2^64. Both products fit in two words.
func residueBridgeSwitchWord(word, q uint64) uint64 {
	hi, lo := bits.Mul64(word, q)
	hi += lo >> 63
	if hi == q {
		return 0
	}
	return hi
}

// Invert extraction at index zero and check the other sample has that same
// mask polynomial. Only columns zero and one of its body are available.
func residueBridgeSwitchPair(samples []tfhe.LWECiphertext[uint64], q uint64, out *rlwe.Ciphertext) error {
	n := out.N()
	if len(samples) != 2 || len(samples[0].Value) != n+1 || len(samples[1].Value) != n+1 ||
		out.Degree() != 1 || out.Level() != 0 || n < 2 || out.IsNTT || out.IsMontgomery {
		return fmt.Errorf("unexpected LWE pair or destination shape")
	}
	first, second := samples[0].Value, samples[1].Value
	if second[1] != -first[n] || second[2] != first[1] {
		return fmt.Errorf("incompatible extracted mask coefficient at index zero or one")
	}
	for j := 2; j < n; j++ {
		if second[j+1] != first[j] {
			return fmt.Errorf("incompatible extracted mask coefficient at index %d", j)
		}
	}
	body, mask := out.Value[0].Coeffs[0], out.Value[1].Coeffs[0]
	clear(body)
	body[0], body[1] = residueBridgeSwitchWord(first[0], q), residueBridgeSwitchWord(second[0], q)
	mask[0] = residueBridgeSwitchWord(first[1], q)
	for j := 1; j < n; j++ {
		mask[n-j] = residueBridgeSwitchWord(-first[j+1], q)
	}
	return nil
}

type residueBridgeFieldReading struct {
	Value          uint64 `json:"value"`
	AddOne         uint64 `json:"add_one"`
	Double         uint64 `json:"double"`
	DoublePhase    uint64 `json:"double_phase"`
	SlotMismatches [3]int `json:"slot_mismatches_value_add_double"`
}

type residueBridgeLane struct {
	Word             int64                        `json:"word"`
	TorusPhase       int64                        `json:"torus_phase"`
	TransportedPhase uint64                       `json:"transported_phase"`
	IsolatedPhase    uint64                       `json:"isolated_phase"`
	Fields           [2]residueBridgeFieldReading `json:"fields"`
}

type residueBridgeProbe struct {
	Label        string               `json:"label"`
	InputSHA256  string               `json:"input_sha256"`
	Address      int                  `json:"address"`
	OnlineWallNS int64                `json:"transport_wall_ns"`
	OnlineCPUNS  int64                `json:"transport_process_cpu_ns"`
	AllocBytes   uint64               `json:"transport_allocated_bytes"`
	Lanes        [4]residueBridgeLane `json:"lanes"`
}

type residueBridgeKey struct {
	Name          string `json:"name"`
	GaloisElement uint64 `json:"galois_element,omitempty"`
	Bytes         int64  `json:"serialized_bytes"`
	SHA256        string `json:"sha256"`
}

type residueBridgeDraw struct {
	Index          int                  `json:"draw"`
	BlindRotateKey residueBridgeKey     `json:"blind_rotation_key"`
	BridgeKeys     []residueBridgeKey   `json:"bridge_keys"`
	SourceWeight   int                  `json:"source_key_weight"`
	Probes         []residueBridgeProbe `json:"probes"`
}

func residueBridgePhase(dec *rlwe.Decryptor, ringQ *ring.Ring, ct *rlwe.Ciphertext) []uint64 {
	pt := dec.DecryptNew(ct)
	if pt.IsNTT {
		ringQ.INTT(pt.Value, pt.Value)
	}
	return pt.Value.Coeffs[0]
}

func residueBridgeReadFields(t *testing.T, q, modulus uint64, wordShift uint,
	p bgv.Parameters, enc *bgv.Encoder, ev *bgv.Evaluator, dec *rlwe.Decryptor,
	ct *rlwe.Ciphertext, slots []uint64) residueBridgeFieldReading {
	t.Helper()
	// Center(p*(c0+c1*s), q) ≡ -q*lambda*m mod p in the target cell.
	torusModulus := uint64(1) << (64 - wordShift)
	if (modulus-1)%torusModulus != 0 {
		t.Fatal("field is incompatible with the dyadic source")
	}
	lambda := (modulus - 1) / torusModulus
	fieldCT := *ct
	fieldCT.MetaData = ct.MetaData.CopyNew()
	fieldCT.IsBatched = true
	fieldCT.LogDimensions = p.LogMaxDimensions()
	fieldCT.Scale = rlwe.NewScaleModT(modulus-(q%modulus*lambda)%modulus, modulus)
	add, dbl := fieldCT.CopyNew(), fieldCT.CopyNew()
	fieldJetRequire(t, ev.Add(add, uint64(1), add))
	fieldJetRequire(t, ev.Mul(dbl, uint64(2), dbl))
	var first [3]uint64
	var mismatches [3]int
	for j, testCT := range []*rlwe.Ciphertext{&fieldCT, add, dbl} {
		fieldJetRequire(t, enc.Decode(dec.DecryptNew(testCT), slots))
		first[j] = slots[0]
		for _, slot := range slots[1:] {
			if slot != first[j] {
				mismatches[j]++
			}
		}
	}
	return residueBridgeFieldReading{
		Value: first[0], AddOne: first[1], Double: first[2], SlotMismatches: mismatches,
		DoublePhase: residueBridgePhase(dec, p.RingQ(), dbl)[0],
	}
}

func residueBridgeRun(t *testing.T, index int, fixture cubicFixture, table [cubicCells][4]int64,
	destination [2]bgv.Parameters, sourceRLWE rlwe.Parameters) residueBridgeDraw {
	t.Helper()
	source := raisedCubicParameters(11, 3)
	issuer := tfhe.NewEncryptor(source)
	bank := issuer.GenBlindRotateKeyParallel()
	bankHasher := sha256.New()
	bankBytes, err := bank.WriteTo(bankHasher)
	fieldJetRequire(t, err)
	if bankBytes != int64(bank.ByteSize()) {
		t.Fatal("unexpected blind-rotation bank bytes")
	}
	result := residueBridgeDraw{Index: index,
		BlindRotateKey: residueBridgeKey{Name: "blind-rotation", Bytes: bankBytes, SHA256: fmt.Sprintf("%x", bankHasher.Sum(nil))}}
	br := tfhe.NewEvaluator(source, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	oldSecret := rlwe.NewSecretKey(sourceRLWE)
	for i, weight := range issuer.SecretKey.GLWEKey.Value[0].Coeffs {
		if weight > 1 {
			t.Fatal("unexpected imported source secret distribution")
		}
		oldSecret.Value.Q.Coeffs[0][i] = weight
		result.SourceWeight += int(weight)
	}
	sourceRLWE.RingQ().NTT(oldSecret.Value.Q, oldSecret.Value.Q)
	sourceRLWE.RingQ().MForm(oldSecret.Value.Q, oldSecret.Value.Q)
	dst := destination[0]
	keyGen := rlwe.NewKeyGenerator(dst)
	newSecret := keyGen.GenSecretKeyNew()
	up := keyGen.GenEvaluationKeyNew(oldSecret, newSecret)
	galEls := dst.GaloisElementsForTrace(0)
	trace := keyGen.GenGaloisKeysNew(galEls, newSecret)
	writeKey := func(key residueBridgeKey, expected int, write func(io.Writer) (int64, error)) {
		digest := sha256.New()
		written, err := write(digest)
		fieldJetRequire(t, err)
		key.Bytes = written
		if key.Bytes != int64(expected) {
			t.Fatal("unexpected bridge key byte count")
		}
		key.SHA256 = fmt.Sprintf("%x", digest.Sum(nil))
		result.BridgeKeys = append(result.BridgeKeys, key)
	}
	writeKey(residueBridgeKey{Name: "ring-switch"}, up.BinarySize(), up.WriteTo)
	for i, key := range trace {
		writeKey(residueBridgeKey{Name: "trace", GaloisElement: galEls[i]}, key.BinarySize(), key.WriteTo)
	}
	eval := rlwe.NewEvaluator(dst, rlwe.NewMemEvaluationKeySet(nil, trace...))
	dec := rlwe.NewDecryptor(dst, newSecret)
	q := dst.Q()[0]
	stride := dst.N() / sourceRLWE.N()
	var fieldEval [2]*bgv.Evaluator
	var fieldEnc [2]*bgv.Encoder
	for i, params := range destination {
		fieldEval[i] = bgv.NewEvaluator(params, nil, true)
		fieldEnc[i] = bgv.NewEncoder(params)
	}
	lut := [2]tfhe.LookUpTable[uint64]{tfhe.NewLUT(source), tfhe.NewLUT(source)}
	for i := 0; i < cubicCoarseN; i++ {
		for k, value := range table[i/cubicCellWidth] {
			lut[k/2].Value[0].Coeffs[2*i+k%2] = uint64(value) << fixture.Shifts[k]
		}
	}
	switched := tfhe.NewLWECiphertext(source)
	accumulator := tfhe.NewGLWECiphertext(source)
	var samples [4]tfhe.LWECiphertext[uint64]
	for i := range samples {
		samples[i] = tfhe.NewLWECiphertextCustom[uint64](raisedCubicDegree)
	}
	inputCT := rlwe.NewCiphertext(sourceRLWE, 1, 0)
	inputCT.IsNTT = false
	shiftedCT := rlwe.NewCiphertext(dst, 1, 0)
	var bumped [2]*rlwe.Ciphertext
	var isolated [4]*rlwe.Ciphertext
	for i := range bumped {
		bumped[i] = rlwe.NewCiphertext(dst, 1, 0)
	}
	for i := range isolated {
		isolated[i] = rlwe.NewCiphertext(dst, 1, 0)
	}
	lookup := func(ct tfhe.LWECiphertext[uint64]) {
		raisedCubicSwitch(switched.Value, ct.Value)
		for i, poly := range lut {
			br.BlindRotateTo(accumulator, switched, poly)
			for j := 0; j < 2; j++ {
				accumulator.AsLWECiphertextTo(j, samples[2*i+j])
			}
		}
	}
	transport := func() {
		for i, ct := range bumped {
			fieldJetRequire(t, residueBridgeSwitchPair(samples[2*i:2*i+2], q, inputCT))
			// The coefficient-domain ring embedding only writes the stride-aligned indices.
			for _, poly := range ct.Value {
				clear(poly.Coeffs[0])
			}
			fieldJetRequire(t, eval.ApplyEvaluationKey(inputCT, up, ct))
			if ct.IsNTT || ct.IsMontgomery {
				t.Fatal("unexpected switched representation")
			}
			fieldJetRequire(t, eval.Trace(ct, 0, isolated[2*i]))
			*shiftedCT.MetaData = *ct.MetaData
			for j, poly := range ct.Value {
				dst.RingQ().MultByMonomial(poly, -stride, shiftedCT.Value[j])
			}
			fieldJetRequire(t, eval.Trace(shiftedCT, 0, isolated[2*i+1]))
		}
		// Native BGV operations expect NTT ciphertexts, even with coefficient plaintexts.
		for _, ct := range isolated {
			for _, poly := range ct.Value {
				dst.RingQ().NTT(poly, poly)
			}
			ct.IsNTT = true
		}
	}
	newPacket := func(word int64) tfhe.LWECiphertext[uint64] {
		return issuer.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
	}
	lookup(newPacket(fixture.Probes[0].GapWord))
	transport()
	values := make([]uint64, dst.MaxSlots())
	for _, probe := range fixture.Probes {
		packet := newPacket(probe.GapWord)
		observation := residueBridgeProbe{Label: probe.Label, InputSHA256: mvbDigest(packet.Value)}
		lookup(packet)
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu := mvbCPU(t)
		start := time.Now()
		transport()
		observation.OnlineWallNS = time.Since(start).Nanoseconds()
		observation.OnlineCPUNS = mvbCPU(t) - cpu
		runtime.ReadMemStats(&after)
		observation.AllocBytes = after.TotalAlloc - before.TotalAlloc
		observation.Address = cubicSigned(int(mvbDotPhase(switched, issuer.SecretKey.LWEKey.Value) >> 53))
		for pair, ct := range bumped {
			transportPhase := residueBridgePhase(dec, dst.RingQ(), ct)
			for j := 0; j < 2; j++ {
				k := 2*pair + j
				lane := &observation.Lanes[k]
				lane.Word = table[(observation.Address&(cubicCoarseN-1))/cubicCellWidth][k]
				if observation.Address < 0 {
					lane.Word = -lane.Word
				}
				lane.TorusPhase = int64(mvbDotPhase(samples[k], issuer.SecretKey.LWELargeKey.Value))
				lane.TransportedPhase = transportPhase[j*stride]
				lane.IsolatedPhase = residueBridgePhase(dec, dst.RingQ(), isolated[k])[0]
				for i, params := range destination {
					lane.Fields[i] = residueBridgeReadFields(t, q, residueBridgePrimes[i], fixture.Shifts[k],
						params, fieldEnc[i], fieldEval[i], dec, isolated[k], values)
				}
			}
		}
		result.Probes = append(result.Probes, observation)
	}
	return result
}

func TestBatch108ResidueBridge(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B108_FIXTURE"), os.Getenv("MOLLU_B108_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("Batch 108 expects GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	fixtureBytes, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(fixtureBytes, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" ||
		fixture.Origin != -77 || fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} ||
		len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatalf("invalid cubic fixture: %v", err)
	}
	table := cubicFold(t, fixture)
	var destination [2]bgv.Parameters
	destination[0], err = bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 13, LogQ: []int{46}, LogP: []int{42}, PlaintextModulus: residueBridgePrimes[0]})
	fieldJetRequire(t, err)
	destination[1], err = bgv.NewParameters(*destination[0].GetRLWEParameters(), residueBridgePrimes[1])
	fieldJetRequire(t, err)
	source, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 11, Q: destination[0].Q()})
	fieldJetRequire(t, err)
	var draws [2]residueBridgeDraw
	for i := range draws {
		t.Logf("proportional residue bridge draw %d", i)
		draws[i] = residueBridgeRun(t, i, fixture, table, destination, source)
		runtime.GC()
	}
	hashes := make(map[string]string)
	for _, name := range []string{"stories_torus_residue_bridge_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	executable, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(executable)
	fieldJetRequire(t, err)
	receipt := map[string]any{
		"schema": "mollu/batch-108/residue-bridge/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(fixtureBytes)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "sources_sha256": hashes, "draws": draws,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0), "source_degree": source.N(), "target_degree": destination[0].N(),
		"target_Q": destination[0].Q(), "target_P": destination[0].P(), "plaintext_primes": residueBridgePrimes,
		"target_secret_law": destination[0].Xs(), "target_error_law": destination[0].Xe(),
		"source_profile": "b106/d3", "timing_scope": "pack two public sample pairs, ring switch twice, trace four constants",
	}
	file, err := os.OpenFile(output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(receipt))
	fieldJetRequire(t, file.Close())
}

func TestBatch108ResidueBridgeSwitchWord(t *testing.T) {
	M := new(big.Int).Lsh(big.NewInt(1), 64)
	half := new(big.Int).Rsh(new(big.Int).Set(M), 1)
	for _, q := range []uint64{3, 40961, 70368744210433} {
		for _, word := range []uint64{0, 1, 1<<63 - 1, 1 << 63, 1<<63 + 1, ^uint64(0)} {
			modulus := new(big.Int).SetUint64(q)
			exact := new(big.Int).Mul(new(big.Int).SetUint64(word), modulus)
			exact.Quo(exact.Add(exact, half), M)
			if result := residueBridgeSwitchWord(word, q); result != exact.Mod(exact, modulus).Uint64() {
				t.Fatalf("q=%d, word=%d: switched word %d != %d", q, word, result, exact.Uint64())
			}
		}
	}
}

func TestBatch108ResidueBridgePair(t *testing.T) {
	const q = 65537
	params, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 4, Q: []uint64{q}})
	fieldJetRequire(t, err)
	source := tfhe.NewGLWECiphertextCustom[uint64](1, params.N())
	for j := range source.Value[1].Coeffs {
		source.Value[1].Coeffs[j] = uint64(j)*(1<<60) + uint64(j%3)
	}
	source.Value[0].Coeffs[0], source.Value[0].Coeffs[1] = ^uint64(0), 1<<63
	pair := []tfhe.LWECiphertext[uint64]{source.AsLWECiphertext(0), source.AsLWECiphertext(1)}
	ct := rlwe.NewCiphertext(params, 1, 0)
	fieldJetRequire(t, residueBridgeSwitchPair(pair, q, ct))
	for component, ciphertextPolynomial := range ct.Value {
		for j, residue := range ciphertextPolynomial.Coeffs[0] {
			if residue != residueBridgeSwitchWord(source.Value[component].Coeffs[j], q) {
				t.Fatalf("unexpected coefficient %d:%d", component, j)
			}
		}
	}
	pair[1].Value[1]++
	if err := residueBridgeSwitchPair(pair, q, ct); err == nil {
		t.Fatal("accepted a corrupted common mask")
	}
}
