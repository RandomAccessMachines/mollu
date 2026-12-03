package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
)

type lowCodeRotationObservation struct {
	Draw              int    `json:"draw"`
	KeyDigest         string `json:"key_sha256"`
	Amplitude         int64  `json:"amplitude"`
	ChangedCoordinate int    `json:"changed_coordinate"`
	BodyAddress       int    `json:"body_address"`
	MaskAddress       int    `json:"mask_address"`
	WantedPhase       int64  `json:"wanted_phase"`
	ActualPhase       int64  `json:"actual_phase"`
	NonzeroMaskWords  int    `json:"nonzero_mask_words"`
}

func TestBatch199LowCodeRotation(t *testing.T) {
	target := os.Getenv("MOLLU_B199_RECEIPT")
	const lowAmplitude, highAmplitude = int64(1 << 19), int64(1 << 47)
	const lutSize = 16384
	p := tfhe.ParamsUint2.WithLWEDimension(9).WithLUTSize(lutSize).Compile()
	if p.BlindRotateParams().LogLastBaseQ() != 46 || p.PolyRank() != 512 {
		t.Fatal("unexpected pinned gadget base or ring")
	}
	selector := []int{0, 4, 8}
	var samples []lowCodeRotationObservation
	for draw := range 2 {
		issuer := tfhe.NewEncryptor(p)
		// The stock short LWE key aliases the coefficient GLWE key.
		// Install an owned selector to keep the sampled GLWE key and its
		// precomputed Fourier representation coherent.
		issuer.SecretKey.LWEKey = tfhe.NewLWESecretKeyCustom[uint64](p.LWEDimension())
		for _, i := range selector {
			issuer.SecretKey.LWEKey.Value[i] = 1
		}
		brk := issuer.GenBlindRotateKeyParallel()
		hash := sha256.New()
		n, err := brk.WriteTo(hash)
		checkSignedCKKSError(t, err)
		if n != int64(brk.ByteSize()) {
			t.Fatal("blind-rotation key serialization size mismatch")
		}
		keyDigest := hex.EncodeToString(hash.Sum(nil))
		eval := tfhe.NewEvaluator(p, tfhe.EvaluationKey[uint64]{BlindRotateKey: brk})
		for _, amplitude := range []int64{lowAmplitude, highAmplitude} {
			lut := tfhe.NewLUT(p)
			lut.Value[0].Coeffs[0] = uint64(amplitude)
			lut.Value[1].Coeffs[0] = uint64(-amplitude)
			for _, changed := range []int{-1, selector[0], selector[1], selector[2]} {
				input := tfhe.NewLWECiphertextCustom[uint64](p.LWEDimension())
				goal, maskAddress := amplitude, 0
				if changed >= 0 {
					input.Value[changed+1] = uint64(1) << 49 // A single cell of the full 32,768-ring chart.
					goal = -amplitude
					maskAddress = eval.ModSwitch(input.Value[changed+1])
				}
				bodyAddress := eval.ModSwitch(input.Value[0])
				if bodyAddress != 0 || (changed >= 0 && maskAddress != 1) {
					t.Fatalf("addresses differ from the frozen chart: body=%d mask=%d", bodyAddress, maskAddress)
				}
				output := eval.BlindRotate(input, lut)
				maskWords := 0
				for _, poly := range output.Value[1:] {
					for _, word := range poly.Coeffs {
						if word != 0 {
							maskWords++
						}
					}
				}
				phase := int64(issuer.DecryptGLWEPhase(output).Value.Coeffs[0])
				if amplitude == lowAmplitude {
					if maskWords != 0 || phase != lowAmplitude ||
						!slices.Equal(output.Value[0].Coeffs, lut.Value[0].Coeffs) {
						t.Fatalf("low code did not retain the exact body-only result at coordinate %d", changed)
					}
				} else if delta := phase - goal; delta < -amplitude/256 || delta > amplitude/256 {
					t.Fatalf("high-signal control at coordinate %d produced %d, want %d", changed, phase, goal)
				}
				samples = append(samples, lowCodeRotationObservation{
					Draw: draw, KeyDigest: keyDigest, Amplitude: amplitude, ChangedCoordinate: changed,
					BodyAddress: bodyAddress, MaskAddress: maskAddress, WantedPhase: goal,
					ActualPhase: phase, NonzeroMaskWords: maskWords,
				})
			}
		}
	}
	if target == "" {
		return
	}
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{
		"schema": "mollu/batch-199/low-code-rotation/v1", "samples": samples,
		"lwe_dimension": p.LWEDimension(), "glwe_rank": 3, "poly_degree": p.PolyRank(),
		"lut_size": lutSize, "last_gadget_grid_log2": p.BlindRotateParams().LogLastBaseQ(),
		"base_log2": 18, "digits": 1, "block_size": 3, "selected_coordinates": selector,
		"source_selector_storage": "independent",
		"fresh_destination_draws": 2, "go": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "binary_sha256": complexPanelFileHash(t, binary),
		"driver_sha256": complexPanelFileHash(t, "stories_b199_low_code_rotation_test.go"),
	}
	f, err := os.OpenFile(target, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	out := json.NewEncoder(f)
	out.SetIndent("", "  ")
	checkSignedCKKSError(t, out.Encode(report))
	checkSignedCKKSError(t, f.Close())
}
