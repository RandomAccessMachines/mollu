package quantized

import (
	"io"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

type torusVector = [8]tfhe.LWECiphertext[uint64]

func newTorusVector(params tfhe.Parameters[uint64]) (out torusVector) {
	for i := range out {
		out[i] = tfhe.NewLWECiphertext(params)
	}
	return
}

func torusAffine(eval *tfhe.Evaluator[uint64], stage signedAffine, shift int, input, out torusVector) {
	for row, bias := range stage.Bias {
		clear(out[row].Value)
		out[row].Value[0] = uint64(bias+shift) * eval.Params.Scale()
		for offset, weight := range stage.Kernel {
			if weight != 0 {
				eval.ScalarMulAddLWETo(out[row], input[(row+offset)%len(input)], uint64(weight))
			}
		}
	}
}

func torusSignedWord(enc *tfhe.Encryptor[uint64], ct tfhe.LWECiphertext[uint64]) int {
	stride := enc.Params.MessageModulus()
	x := enc.DecodeLWECustom(enc.DecryptLWEPhase(ct), 2*stride, enc.Params.Scale())
	if x >= int(stride) {
		return x - int(2*stride)
	}
	return x
}

func torusWireBytes(t *testing.T, value io.WriterTo) int64 {
	t.Helper()
	bytes, err := value.WriteTo(io.Discard)
	if err != nil {
		t.Fatal(err)
	}
	return bytes
}

func signedThreshold(x, threshold int) int {
	if x <= -threshold {
		return -1
	}
	if x >= threshold {
		return 1
	}
	return 0
}

func TestBatch036TorusActivation(t *testing.T) {
	f := loadFixture(t)
	for _, profile := range []struct {
		name   string
		params tfhe.ParametersLiteral[uint64]
	}{
		{"folded_4bit", tfhe.ParamsUint4},
		{"interval_5bit", tfhe.ParamsUint5},
	} {
		t.Run(profile.name, func(t *testing.T) {
			p := profile.params.Compile()
			enc := tfhe.NewEncryptor(p)
			evalKey := enc.GenEvalKeyParallel()
			eval := tfhe.NewEvaluator(p, evalKey)
			t.Logf("torus_bits=%d stride=%d delta=%d lwe_n=%d glwe_k=%d glwe_N=%d lut_size=%d block_size=%d lwe_sigma=%g glwe_sigma=%g blind_rotate=%d^%d key_switch=%d^%d bootstrap_order=%v key_bytes=%d",
				p.LogQ(), p.MessageModulus(), p.Scale(), p.LWEDimension(), p.GLWERank(), p.PolyRank(), p.LUTSize(),
				profile.params.BlockSize, p.LWEStdDev(), p.GLWEStdDev(), p.BlindRotateParams().Base(), p.BlindRotateParams().Level(),
				p.KeySwitchParams().Base(), p.KeySwitchParams().Level(), p.BootstrapOrder(), torusWireBytes(t, evalKey))
			inputs := make([]torusVector, len(f.Cases))
			for i, fixture := range f.Cases {
				inputs[i] = newTorusVector(p)
				for j, value := range fixture.Input {
					enc.EncryptLWEPlaintextTo(inputs[i][j], enc.EncodeLWECustom(value, 0, p.Scale()))
				}
			}
			runTorusLayouts(t, f, p, enc, eval, inputs)
		})
	}
}

func runTorusLayouts(t *testing.T, f signedFixture, p tfhe.Parameters[uint64], enc *tfhe.Encryptor[uint64],
	eval *tfhe.Evaluator[uint64], inputs []torusVector) {
	t.Helper()
	stride := int(p.MessageModulus())
	type layoutSpec struct {
		name  string
		shift int
		table []int
	}
	layouts := []layoutSpec{{name: "folded", table: f.FoldedTable}}
	if stride == len(f.PaddedTable) {
		centered := make([]int, stride)
		for x := 0; x <= f.InputRadius; x++ {
			centered[x] = signedThreshold(x, f.ActivationThreshold)
			if x != 0 {
				centered[stride-x] = -signedThreshold(-x, f.ActivationThreshold)
			}
		}
		layouts = []layoutSpec{
			{name: "shifted", shift: f.InputRadius, table: f.PaddedTable},
			{name: "centered", table: centered},
		}
	}
	for _, layout := range layouts {
		t.Run(layout.name, func(t *testing.T) {
			if len(layout.table) != stride || 2*f.InputRadius+1 >= 2*stride {
				t.Fatal("unsupported torus domain")
			}
			lut := eval.GenLUTCustomFull(func(x int) uint64 { return uint64(layout.table[x]) * p.Scale() }, p.MessageModulus())
			before, hidden, output := newTorusVector(p), newTorusVector(p), newTorusVector(p)
			for i, fixture := range f.Cases {
				begin := time.Now()
				torusAffine(eval, f.First, layout.shift, inputs[i], before)
				for row := range before {
					eval.BootstrapLUTTo(hidden[row], before[row], lut)
				}
				torusAffine(eval, f.Second, 0, hidden, output)
				elapsed := time.Since(begin)
				for row, z := range fixture.First {
					want := (z + layout.shift + 2*stride) % (2 * stride)
					if want >= stride {
						want -= 2 * stride
					}
					if actual := torusSignedWord(enc, before[row]); actual != want {
						t.Fatalf("input %d row %d preactivation %d want %d", i, row, actual, want)
					}
					if actual, want := torusSignedWord(enc, hidden[row]), signedThreshold(z, f.ActivationThreshold); actual != want {
						t.Fatalf("input %d row %d activation %d want %d", i, row, actual, want)
					}
					if actual := torusSignedWord(enc, output[row]); actual != fixture.Output[row] {
						t.Fatalf("input %d row %d final %d want %d", i, row, actual, fixture.Output[row])
					}
				}
				t.Logf("fixture=%d diagnostic_online_ns=%d bootstraps=8", i, elapsed.Nanoseconds())
			}
			t.Logf("checked_vectors=%d checked_outputs=%d input_wire_bytes_per_vector=%d output_wire_bytes_per_vector=%d",
				len(f.Cases), len(f.Cases)*len(output), 8*torusWireBytes(t, inputs[0][0]), 8*torusWireBytes(t, output[0]))
		})
	}
}
