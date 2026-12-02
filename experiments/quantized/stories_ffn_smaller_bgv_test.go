package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math/big"
	"os"
	"runtime"
	"testing"
)

var smallerBGVPrimes = [...]uint64{303198896129, 303198994433, 303199191041}

func smallerBGVCheckCRT(t *testing.T, f wideBGVFixture, values [3][]uint64) {
	t.Helper()
	product := big.NewInt(1)
	primes := make([]*big.Int, len(smallerBGVPrimes))
	weights := make([]*big.Int, len(smallerBGVPrimes))
	for i, prime := range smallerBGVPrimes {
		primes[i] = new(big.Int).SetUint64(prime)
		product.Mul(product, primes[i])
	}
	for i, prime := range primes {
		quotient := new(big.Int).Quo(product, prime)
		inverse := new(big.Int).ModInverse(quotient, prime)
		if inverse == nil {
			t.Fatal("non-coprime smaller BGV fields")
		}
		weights[i] = inverse.Mul(inverse, quotient)
	}
	half := new(big.Int).Rsh(new(big.Int).Set(product), 1)
	for query := range wideBGVQueries {
		for feature := range wideBGVModel {
			slot := wideBGVSlot(feature, query)
			word, lift := new(big.Int), new(big.Int)
			for lane, weight := range weights {
				word.Add(word, lift.SetUint64(values[lane][slot]).Mul(lift, weight))
			}
			word.Mod(word, product)
			if word.Cmp(half) > 0 {
				word.Sub(word, product)
			}
			if word.Cmp(wideBGVInt(t, f.CenteredOutput[query][feature])) != 0 {
				t.Fatalf("three-field CRT differs at row %d feature %d", query, feature)
			}
		}
	}
}

func TestBatch059SmallerBGVFields(t *testing.T) {
	path := os.Getenv("MOLLU_WIDE_BGV_FIXTURE")
	if path == "" {
		t.Skip("requires the frozen Batch 057 wide BGV fixture")
	}
	raw, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	fixtureSHA := sha256.Sum256(raw)
	if hex.EncodeToString(fixtureSHA[:]) != "35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f" {
		t.Fatal("the submitted full-ring fixture differs from the frozen bytes")
	}
	var f wideBGVFixture
	fieldJetRequire(t, json.Unmarshal(raw, &f))
	f.validate(t)
	path = os.Getenv("MOLLU_SMALLER_BGV_RECEIPT")
	sourceSHA := os.Getenv("MOLLU_SMALLER_BGV_SOURCE_SHA256")
	if digest, err := hex.DecodeString(sourceSHA); err != nil || len(digest) != sha256.Size || path == "" {
		t.Fatal("an explicit source digest and new output receipt path are required")
	}
	compiled, err := os.Executable()
	fieldJetRequire(t, err)
	executable, err := os.ReadFile(compiled)
	fieldJetRequire(t, err)
	binarySHA := sha256.Sum256(executable)
	profile := wideBGVProfile{"smaller-fields-retained", []int{39, 39}, 60, true}
	var results []wideBGVResult
	var references, decoded [3][]uint64
	allExact := true
	for lane, prime := range smallerBGVPrimes {
		r := newWideBGVRun(t, f, prime, profile)
		p := r.params
		result := wideBGVResult{Profile: profile.name, Prime: prime, Q: p.Q(), P: p.P(), Xs: p.Xs(), Xe: p.Xe(),
			KeyCaps: r.caps, RelinCap: p.MaxLevel(), Diagonals: []int{len(r.projections[0].Vec), len(r.projections[1].Vec), len(r.down.Vec)}}
		obs, actual, keyBytes := r.draw(t, f, 0, []int{0})
		result.Keys = []wideBGVKeyResult{obs}
		result.KeyBytes = keyBytes
		decoded[lane] = actual[0]
		references[lane] = r.program.references(t, f, 0)["down"]
		allExact = allExact && obs.Request[0].Exact
		t.Logf("%s at T=%d exact=%t first failure=%q", profile.name, prime, obs.Request[0].Exact, obs.Request[0].FirstFailure)
		results = append(results, result)
	}
	smallerBGVCheckCRT(t, f, references)
	if allExact {
		smallerBGVCheckCRT(t, f, decoded)
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	writeErr := encoder.Encode(map[string]any{
		"schema":         "mollu/batch-059/stories260k-smaller-bgv-cpu/v1",
		"fixture_sha256": hex.EncodeToString(fixtureSHA[:]), "source_sha256": sourceSHA,
		"executable_sha256": hex.EncodeToString(binarySHA[:]),
		"go_version":        runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "lattigo_version": "v6.2.0",
		"ring_degree": wideBGVDegree, "queries_per_request": wideBGVQueries,
		"profiles": results, "exact_clear_crt_outputs": wideBGVQueries * wideBGVModel,
		"whole_encrypted_crt_exact": allExact,
	})
	closeErr := file.Close()
	fieldJetRequire(t, writeErr)
	fieldJetRequire(t, closeErr)
}
