package quantized

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type jointDigitsCertificate struct {
	ModelHash string `json:"model_sha256"`
	Sum       struct {
		Linear, Edge []int64
		Bias         int64
	} `json:"sum_coefficients"`
	Plan struct {
		Midpoint []int64
		Primes   map[string]uint64 `json:"first_batching_primes"`
	}
	Collision struct {
		First  []int64 `json:"first_pixels"`
		Second []int64 `json:"second_pixels"`
	} `json:"individual_class_9_collision"`
	SumRange struct {
		Minimum []int64 `json:"min_pixels"`
		Maximum []int64 `json:"max_pixels"`
	} `json:"sum_range"`
}

func scoreDigits(f centeredDigitsFixture, pixels []int64) centeredDigitsCase {
	result := centeredDigitsCase{Label: -1, Pixels: pixels, Scores: make([]int64, digitsClasses)}
	for class, bias := range f.Bias {
		score := bias
		for i, pixel := range pixels {
			delta := pixel - pixels[(i+1)%digitsFeatures]
			score += f.Linear[class][i]*pixel + f.Edge[class][i]*delta*delta
		}
		result.Scores[class] = score
	}
	return result
}

func loadJointDigits(t *testing.T) (original, transformed centeredDigitsFixture, modulus uint64) {
	t.Helper()
	original, hash := loadCenteredDigits(t)
	raw, err := os.ReadFile("../../benchmarks/batch-041-joint-digits-basis.json")
	checkSignedCKKSError(t, err)
	var cert jointDigitsCertificate
	checkSignedCKKSError(t, json.Unmarshal(raw, &cert))
	modulus = cert.Plan.Primes["4096"]
	if cert.ModelHash != hex.EncodeToString(hash[:]) || modulus != 40961 ||
		len(cert.Sum.Linear) != digitsFeatures || len(cert.Sum.Edge) != digitsFeatures ||
		len(cert.Plan.Midpoint) != digitsClasses {
		t.Fatal("basis certificate differs from the frozen model and prime")
	}
	transformed = original
	last := digitsClasses - 1
	transformed.Linear = append(append([][]int64(nil), original.Linear[:last]...), cert.Sum.Linear)
	transformed.Edge = append(append([][]int64(nil), original.Edge[:last]...), cert.Sum.Edge)
	transformed.Bias = append(append([]int64(nil), original.Bias[:last]...), cert.Sum.Bias)
	transformed.Midpoint = cert.Plan.Midpoint
	for _, witness := range [][]int64{cert.Collision.First, cert.Collision.Second, cert.SumRange.Minimum, cert.SumRange.Maximum} {
		if len(witness) != digitsFeatures {
			t.Fatal("malformed basis witness")
		}
		original.ExtremalCases = append(original.ExtremalCases, scoreDigits(original, witness))
	}
	change := func(cases []centeredDigitsCase) []centeredDigitsCase {
		result := make([]centeredDigitsCase, len(cases))
		for i, c := range cases {
			result[i] = scoreDigits(transformed, c.Pixels)
			var total int64
			for class, value := range c.Scores {
				total += value
				if class < last && value != result[i].Scores[class] {
					t.Fatal("basis changed a retained score")
				}
				centered := result[i].Scores[class] - transformed.Midpoint[class]
				if centered < -int64(modulus/2) || centered > int64(modulus/2) {
					t.Fatal("witness falls outside the certified centered range")
				}
			}
			if total != result[i].Scores[last] {
				t.Fatal("basis transform does not encode the score sum")
			}
		}
		return result
	}
	transformed.Cases = change(original.Cases)
	transformed.ExtremalCases = change(original.ExtremalCases)
	return
}

func TestJointDigitsCertificateFixture(t *testing.T) {
	original, transformed, modulus := loadJointDigits(t)
	last := digitsClasses - 1
	witnessCount := len(original.ExtremalCases)
	first, second := original.ExtremalCases[witnessCount-4], original.ExtremalCases[witnessCount-3]
	if second.Scores[last]-first.Scores[last] != int64(modulus) {
		t.Fatal("individual class-9 coordinates should collide exactly one modulus apart")
	}
	for i, input := range original.ExtremalCases {
		retained := transformed.ExtremalCases[i].Scores
		omitted := retained[last]
		for _, known := range retained[:last] {
			omitted -= known
		}
		if omitted != input.Scores[last] {
			t.Fatalf("extremal input %d recovered %d instead of %d", i, omitted, input.Scores[last])
		}
	}
}

type jointDigitsPilotSample struct {
	Queries     int    `json:"queries"`
	Workload    string `json:"workload"`
	SquareNS    int64  `json:"square_ns"`
	OutputNS    int64  `json:"output_ns"`
	InputBytes  int64  `json:"input_serialized_bytes"`
	OutputBytes int64  `json:"output_serialized_bytes"`
}

func runJointDigitsPilot(t *testing.T, arm *centeredDigitsArm, encoded, released centeredDigitsFixture,
	joint bool, observations *[]jointDigitsPilotSample) error {
	t.Helper()
	for _, source := range []struct {
		name            string
		encoded, output []centeredDigitsCase
	}{
		{"held_out", encoded.Cases, released.Cases},
		{"extrema_and_collisions", encoded.ExtremalCases, released.ExtremalCases},
	} {
		for start := 0; start < len(source.encoded); start += arm.queries {
			m, err := arm.encodeInput(source.encoded, start)
			if err != nil {
				return err
			}
			x, err := arm.encryptor.EncryptNew(m)
			if err != nil {
				return err
			}
			begin := time.Now()
			square, err := arm.squareNeighbors(x)
			if err != nil {
				return err
			}
			squared := time.Now()
			ciphertexts, err := arm.classify(x, square)
			finished := time.Now()
			if err != nil {
				return err
			}
			for _, checkpoint := range []struct {
				name        string
				ciphertext  *rlwe.Ciphertext
				checkSquare bool
			}{{"input", x, false}, {"neighbor_square", square, true}} {
				pt := arm.decryptor.DecryptNew(checkpoint.ciphertext)
				got, err := arm.decoder(pt)
				if err != nil {
					return err
				}
				for lane, value := range got {
					image := source.encoded[(start+lane%arm.queries)%len(source.encoded)].Pixels
					index := lane / arm.queries
					word := image[index]
					if checkpoint.checkSquare {
						difference := word - image[(index+1)%digitsFeatures]
						word = difference * difference
					}
					if value != complex(float64(word), float64(word)) {
						return fmt.Errorf("%s lane %d got %v instead of %d in both rows", checkpoint.name, lane, value, word)
					}
				}
			}
			logits := make([][digitsClasses]int64, arm.queries)
			sizes := int64(0)
			for pair, out := range ciphertexts {
				values, err := arm.decoder(arm.decryptor.DecryptNew(out))
				if err != nil {
					return fmt.Errorf("score reduction and bias: %w", err)
				}
				if _, err = arm.checkScores(encoded, source.encoded, start, pair, out, values); err != nil {
					return fmt.Errorf("score reduction and bias: %w", err)
				}
				for q := range logits {
					logits[q][2*pair] = int64(real(values[q])) + encoded.Midpoint[2*pair]
					logits[q][2*pair+1] = int64(imag(values[q])) + encoded.Midpoint[2*pair+1]
				}
				sizes += signedCKKSWireBytes(t, out)
			}
			for q, decoded := range logits {
				if joint {
					for _, known := range decoded[:digitsClasses-1] {
						decoded[digitsClasses-1] -= known
					}
				}
				want := source.output[(start+q)%len(source.output)].Scores
				for c, value := range decoded {
					if value != want[c] {
						return fmt.Errorf("restored query %d class %d returned %d instead of %d", start+q, c, value, want[c])
					}
				}
			}
			*observations = append(*observations, jointDigitsPilotSample{
				arm.queries, source.name, squared.Sub(begin).Nanoseconds(), finished.Sub(squared).Nanoseconds(),
				signedCKKSWireBytes(t, x), sizes,
			})
		}
	}
	return nil
}

func TestBatch041JointDigitsOneLimb(t *testing.T) {
	path := os.Getenv("MOLLU_DIGITS_041_PILOT")
	if path == "" {
		t.Skip("set MOLLU_DIGITS_041_PILOT to an unused JSON receipt path")
	}
	original, transformed, jointPrime := loadJointDigits(t)
	logQ, logP := []int{58}, []int{50}
	shape := os.Getenv("MOLLU_DIGITS_041_PROFILE")
	switch shape {
	case "", "single-58-50":
		shape = "single-58-50"
	case "single-balanced":
		logQ, logP = []int{54}, []int{54}
	case "two-limb":
		logQ, logP = []int{36, 37}, []int{35}
	case "wide-control":
		logQ, logP = []int{44, 44}, []int{45}
	default:
		t.Fatalf("unsupported prespecified diagnostic shape %q", shape)
	}
	base, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 12, LogQ: logQ, LogP: logP, LogDefaultScale: 20,
	})
	checkSignedCKKSError(t, err)
	var results []map[string]any
	for _, invariant := range []bool{false, true} {
		for _, joint := range []bool{false, true} {
			encoded, modulus := original, uint64(digitsT)
			if joint {
				encoded, modulus = transformed, jointPrime
			}
			arm := newCenteredDigitsBGVVariant(t, base, 16, modulus, invariant)
			arm.prepare(t, encoded)
			var samples []jointDigitsPilotSample
			err := runJointDigitsPilot(t, arm, encoded, original, joint, &samples)
			failure := ""
			if err != nil {
				failure = err.Error()
			}
			results = append(results, map[string]any{
				"joint_coordinates": joint, "scale_invariant": invariant, "plaintext_modulus": modulus,
				"correct": err == nil, "first_error": failure, "validated_batches": samples,
				"evaluation_key_bytes": signedCKKSWireBytes(t, arm.keys),
			})
		}
	}
	file, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE|os.O_EXCL, 0o644)
	checkSignedCKKSError(t, err)
	defer file.Close()
	enc := json.NewEncoder(file)
	enc.SetIndent("", "  ")
	checkSignedCKKSError(t, enc.Encode(map[string]any{
		"ring_degree": base.N(), "q": base.Q(), "p": base.P(),
		"go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"fixture":     "first 32 held-out images, 20 individual extrema, 2 collision inputs and 2 summed extrema",
		"query_width": 16, "gomaxprocs": runtime.GOMAXPROCS(0),
		"profile": "unreserved correctness diagnostic; no profile selection on time",
		"shape":   shape,
		"results": results,
	}))
}
