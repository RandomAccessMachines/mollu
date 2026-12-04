package quantized

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const b273N, b273Logical, b273Physical = 16384, 4096, 8192

type b273Live struct {
	Source string `json:"source"`
	Price  struct {
		Q        []uint64 `json:"q"`
		P        []uint64 `json:"p"`
		CtSLevel int      `json:"cts_q_level"`
	} `json:"priced_exposure"`
	Draws []struct {
		Arms []struct {
			Label string            `json:"arm"`
			Slots map[string][]byte `json:"complex_binary64_le"`
		} `json:"arms"`
	} `json:"draws"`
}

type b273Input struct {
	Label                    string
	Phase, Lift, Energy, CtS []complex128
}

type b273Measure struct {
	Label                    string  `json:"arm"`
	NativeVsLift             float64 `json:"native_vs_lift"`
	UnroundedVsLift          float64 `json:"unrounded_vs_lift"`
	RoundedVsLift            float64 `json:"rounded_vs_lift"`
	RoundedVsNative          float64 `json:"rounded_vs_native"`
	RoundedErrorShare        float64 `json:"rounded_error_share"`
	IdealEnergyFromRounded   float64 `json:"ideal_energy_error_from_rounded"`
	IdealEnergyFromUnrounded float64 `json:"ideal_energy_error_from_unrounded"`
	IdealEnergyFromNative    float64 `json:"ideal_energy_error_from_original_native_cts"`
}

type b273Factor struct {
	Count     int     `json:"public_diagonal_count"`
	Scale     string  `json:"plaintext_scale_hex"`
	Bits      float64 `json:"plaintext_scale_log2"`
	Shift     int     `json:"bsgs_baby_step_width"`
	Switches  int     `json:"modeled_bsgs_switches"`
	WordBytes int64   `json:"prepared_coefficient_array_bytes"`
}

type b273Profile struct {
	Groups   []int         `json:"factor_groups"`
	Consumed int           `json:"rescale_levels_consumed"`
	Galois   []uint64      `json:"isolated_cts_with_trace_galois_elements"`
	Factors  []b273Factor  `json:"factors"`
	Arms     []b273Measure `json:"arms"`
}

func b273Words(t *testing.T, data []byte, count int) []complex128 {
	t.Helper()
	if len(data) != 16*count {
		t.Fatalf("B273 archived complex word length %d, want %d", len(data), 16*count)
	}
	v := make([]complex128, count)
	for i := range v {
		x := math.Float64frombits(binary.LittleEndian.Uint64(data[16*i:]))
		y := math.Float64frombits(binary.LittleEndian.Uint64(data[16*i+8:]))
		if !storiesFinite(x) || !storiesFinite(y) {
			t.Fatalf("B273 nonfinite word at %d", i)
		}
		v[i] = complex(x, y)
	}
	return v
}

func b273Prepare(t *testing.T, enc *ckks.Encoder, r b273Live) []b273Input {
	t.Helper()
	var inputs []b273Input
	for _, arm := range r.Draws[0].Arms {
		lift := b273Words(t, arm.Slots["traced_lift_phase_over_q0"], b273N)
		in, target := make([]complex128, b273Physical), make([]complex128, b273Physical)
		for j := range in {
			if imag(lift[j]) != 0 || imag(lift[j+b273Physical]) != 0 {
				t.Fatal("B273 archived lifted coefficients must be real")
			}
			in[j] = complex(real(lift[j]), real(lift[j+b273Physical]))
			index := int(utils.BitReverse64(j%b273Logical, 12))*2 + j/b273Logical*b273Physical
			target[j] = lift[index]
		}
		checkSignedCKKSError(t, enc.FFT(in, 13))
		inputs = append(inputs, b273Input{
			Label: arm.Label, Phase: in, Lift: target,
			Energy: b273Words(t, arm.Slots["input_energy"], b273Logical),
			CtS:    b273Words(t, arm.Slots["cts_normalized_full"], b273Physical),
		})
	}
	return inputs
}

func b273Accumulate(out, in, diagonal []complex128, offset int) {
	mask := len(in) - 1
	for i, c := range diagonal {
		out[i] += c * in[(i+offset)&mask]
	}
}

func b273Scale(prime uint64, factorCount int) rlwe.Scale {
	scale := rlwe.NewScale(prime)
	if factorCount > 1 {
		power := new(big.Float).SetPrec(scale.Value.Prec()).SetInt64(1)
		power.Quo(power, new(big.Float).SetPrec(scale.Value.Prec()).SetInt64(int64(factorCount)))
		scale.Value = *bignum.Pow(&scale.Value, power)
	}
	return scale
}

func b273Error(a, b []complex128) float64 {
	var result float64
	for i, x := range a {
		result = max(result, cmplx.Abs(x-b[i]))
	}
	return result
}

func b273Repack(in []complex128, normalizer float64) []complex128 {
	out := make([]complex128, len(in))
	for i, x := range in {
		y := in[(i+b273Logical)&(len(in)-1)]
		out[i] = complex(2*normalizer*(real(x)+imag(y)), 0)
	}
	return out
}

func b273EnergyError(t *testing.T, enc *ckks.Encoder, coeff, want []complex128, q, q1 uint64) float64 {
	t.Helper()
	gain := float64(q) * float64(q1) / math.Ldexp(7, 103)
	out := make([]complex128, b273Logical)
	for j := range out {
		i := int(utils.BitReverse64(j, 12))
		x, y := real(coeff[i]), real(coeff[i+b273Logical])
		out[j] = complex(x-math.Round(x), y-math.Round(y)) * complex(gain, 0)
	}
	checkSignedCKKSError(t, enc.FFT(out, 12))
	return b273Error(out, want)
}

func b273ProfileReplay(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, inputs []b273Input, level int, groups []int) b273Profile {
	t.Helper()
	const evalScale, k = 1 << 48, 18
	q := p.Q()[0]
	qHat := math.Exp2(math.Round(math.Log2(float64(q))))
	qDiff := float64(q) / qHat
	literal := dft.MatrixLiteral{
		Type: dft.HomomorphicEncode, Format: dft.RepackImagAsReal,
		LogSlots: 12, LevelQ: level, LevelP: 0, Levels: groups,
		LogBSGSRatio: 1, Scaling: big.NewFloat((evalScale / qHat) / (k * qDiff)),
	}
	maps := literal.GenMatrices(p.LogN(), p.EncodingPrecision())
	rotations := append(literal.GaloisElements(p), p.GaloisElementForComplexConjugation(), p.GaloisElement(1<<12))
	slices.Sort(rotations)
	rotations = slices.Compact(rotations)
	out := b273Profile{Groups: groups, Consumed: len(groups), Galois: rotations}
	unrounded, rounded := make([][]complex128, len(inputs)), make([][]complex128, len(inputs))
	for j, x := range inputs {
		unrounded[j], rounded[j] = x.Phase, x.Phase
	}

	index := 0
	for i, count := range groups {
		scale := b273Scale(p.Q()[level-i], count)
		for range count {
			diagonals := maps[index]
			mat := lintrans.NewLinearTransformation(p, lintrans.Parameters{
				DiagonalsIndexList: diagonals.DiagonalsIndexList(),
				LevelQ:             level, LevelP: 0, Scale: scale,
				LogDimensions: p.LogMaxDimensions(), LogBabyStepGiantStepRatio: 1,
			})
			checkSignedCKKSError(t, lintrans.Encode(enc, diagonals, mat))
			bs, giant, baby := mat.BSGSIndex()
			stats := b273Factor{
				Count: len(mat.Vec), Scale: scale.Value.Text('x', -1), Bits: math.Log2(scale.Float64()),
				Shift: mat.N1, Switches: len(giant) + len(baby) - 2,
			}
			unroundedNext, roundedNext := make([][]complex128, len(inputs)), make([][]complex128, len(inputs))
			for j := range inputs {
				unroundedNext[j], roundedNext[j] = make([]complex128, b273Physical), make([]complex128, b273Physical)
			}
			pt := ckks.NewPlaintext(p, 0)
			*pt.MetaData = *mat.MetaData
			pt.IsMontgomery = false
			direct, raw, decoded := make([]complex128, b273Physical), make([]complex128, b273Physical), make([]complex128, b273Physical)
			for _, j := range utils.GetSortedKeys(bs) {
				for _, b := range bs[j] {
					offset := j + b
					diag, err := diagonals.At(offset, b273Physical)
					checkSignedCKKSError(t, err)
					var maximum float64
					for d, z := range diag {
						direct[d] = z.Complex128()
						maximum = max(maximum, cmplx.Abs(direct[d]))
					}
					if maximum*scale.Float64()+1 >= float64(q)/2 {
						t.Fatal("B273 Q0-only public operand read would lack a centered bound")
					}
					encoded := mat.Vec[offset]
					stats.WordBytes += int64((encoded.Q.Level() + encoded.P.Level() + 2) * b273N * 8)
					p.RingQ().AtLevel(0).IMForm(encoded.Q, pt.Value)
					checkSignedCKKSError(t, enc.Decode(pt, raw))
					utils.RotateSliceAllocFree(raw, j, decoded)
					for a := range inputs {
						b273Accumulate(unroundedNext[a], unrounded[a], direct, offset)
						b273Accumulate(roundedNext[a], rounded[a], decoded, offset)
					}
				}
			}
			unrounded, rounded = unroundedNext, roundedNext
			out.Factors = append(out.Factors, stats)
			maps[index] = nil
			index++
		}
	}
	for i, x := range inputs {
		norm := k * float64(q) / evalScale
		y, z := b273Repack(unrounded[i], norm), b273Repack(rounded[i], norm)
		native, ideal, actual := b273Error(x.CtS, x.Lift), b273Error(y, x.Lift), b273Error(z, x.Lift)
		out.Arms = append(out.Arms, b273Measure{
			Label: x.Label, NativeVsLift: native, UnroundedVsLift: ideal, RoundedVsLift: actual,
			RoundedVsNative: b273Error(z, x.CtS), RoundedErrorShare: actual / native,
			IdealEnergyFromRounded:   b273EnergyError(t, enc, z, x.Energy, q, p.Q()[1]),
			IdealEnergyFromUnrounded: b273EnergyError(t, enc, y, x.Energy, q, p.Q()[1]),
			IdealEnergyFromNative:    b273EnergyError(t, enc, x.CtS, x.Energy, q, p.Q()[1]),
		})
	}
	return out
}

func TestBatch273PublicCts(t *testing.T) {
	path := os.Getenv("MOLLU_B273_RESULT")
	if path == "" {
		t.Skip("requires a B273 receipt destination")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "3000MiB" {
		t.Fatal("run B273 in the declared CPU and memory settings")
	}
	var input b273Live
	inputHash := oddGapLoad(t, os.Getenv("MOLLU_B273_B268"), &input)
	if inputHash != "5c2d868d87b729ac6c19a445158de97f024424647644236b71bbf4f002cba485" ||
		input.Source != "40d8f4f69cc5dfa352aedcd86912ac3cd8c1f3e8" || len(input.Draws) != 1 || len(input.Draws[0].Arms) != 2 ||
		input.Price.CtSLevel != 22 || len(input.Price.Q) != 23 || !slices.Equal(input.Price.Q[:2], []uint64{b249Q0, b249Q1}) ||
		!slices.Equal(input.Price.P, []uint64{b249P}) || input.Price.Q[22] != 1152921504606683137 {
		t.Fatal("B273 needs the frozen traced-lift record and exact native geometry")
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	binaryPath, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b273/public-cts/v1", "status": "incomplete", "b268_sha256": inputHash,
		"source": os.Getenv("MOLLU_B273_SOURCE"), "binary_sha256": complexPanelFileHash(t, binaryPath),
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		enc := json.NewEncoder(f)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, f.Close())
	})
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: input.Price.Q, P: input.Price.P, LogDefaultScale: 40})
	checkSignedCKKSError(t, err)
	enc := ckks.NewEncoder(p)
	inputs := b273Prepare(t, enc, input)
	profiles := []b273Profile{b273ProfileReplay(t, p, enc, inputs, input.Price.CtSLevel, []int{3})}
	report["profiles"] = profiles
	matches := true
	for _, r := range profiles[0].Arms {
		t.Logf("stock %s ideal delta %.8g public-to-native %.8g public-to-lift %.8g", r.Label, r.UnroundedVsLift, r.RoundedVsNative, r.RoundedVsLift)
		if r.UnroundedVsLift > 1e-8 {
			report["status"] = "unrounded_mapping_mismatch"
			t.Fatalf("B273 unrounded %s mismatch %.8g", r.Label, r.UnroundedVsLift)
		}
		matches = matches && r.RoundedVsNative <= 2e-5 && r.RoundedErrorShare >= 0.9
	}
	report["public_rounding_explains_native"] = matches
	if matches {
		for _, groups := range [][]int{{2}, {1, 2}} {
			candidate := b273ProfileReplay(t, p, enc, inputs, input.Price.CtSLevel, groups)
			profiles = append(profiles, candidate)
			report["profiles"] = profiles
			for _, r := range candidate.Arms {
				t.Logf("groups %v %s public-to-lift %.8g ideal continuation %.8g", groups, r.Label, r.RoundedVsLift, r.IdealEnergyFromRounded)
				if r.UnroundedVsLift > 1e-8 {
					t.Fatal(fmt.Errorf("B273 alternative clear transform mismatch at groups %v arm %s", groups, r.Label))
				}
			}
		}
	}
	report["status"] = "complete"
}
