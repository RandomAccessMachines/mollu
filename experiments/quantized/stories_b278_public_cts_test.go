package quantized

import (
	"encoding/json"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestBatch278PublicCtSQuantization(t *testing.T) {
	raw, err := os.ReadFile("../../benchmarks/batch-278-short-scale.json")
	checkSignedCKKSError(t, err)
	var geometry struct {
		Q []uint64 `json:"q"`
		P []uint64 `json:"p"`
	}
	checkSignedCKKSError(t, json.Unmarshal(raw, &geometry))
	if len(geometry.Q) != 15 || geometry.Q[0] != b249Q0 || geometry.Q[14] != 3735553 ||
		len(geometry.P) != 1 || geometry.P[0] != b249P {
		t.Fatal("B278 CtS probe requires the frozen thirteen-limb base")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: geometry.Q, P: geometry.P, LogDefaultScale: 23,
	})
	checkSignedCKKSError(t, err)
	encoder := ckks.NewEncoder(p)
	for _, logF := range []int{18, 19, 20, 21, 22, 23, 55} {
		if err := b278CtSCount(t, p, encoder, logF, logF <= 23); err != nil {
			t.Fatalf("scale 2^%d: %v", logF, err)
		}
	}
}

func b278CtSCount(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, logF int, wantZero bool) error {
	t.Helper()
	gain := math.Ldexp(1, logF) / (18 * float64(p.Q()[0]))
	literal := dft.MatrixLiteral{
		Type: dft.HomomorphicEncode, Format: dft.RepackImagAsReal,
		LogSlots: 4, LevelQ: 14, LevelP: 0, Levels: []int{1},
		Scaling: new(big.Float).SetFloat64(gain),
	}
	public := literal.GenMatrices(p.LogN(), p.EncodingPrecision())
	matrix, err := dft.NewMatrixFromLiteral(p, literal, encoder)
	if err != nil {
		return err
	}
	if len(public) != 1 || len(matrix.Matrices) != 1 || len(matrix.Matrices[0].Vec) != 16 {
		t.Fatal("B278 expects sixteen diagonals in a single encoded CtS factor")
	}
	largest := 0.0
	for _, diagonal := range public[0] {
		for _, slot := range diagonal {
			magnitude := cmplx.Abs(slot.Complex128())
			if math.IsNaN(magnitude) || math.IsInf(magnitude, 0) {
				t.Fatal("nonfinite public diagonal value")
			}
			largest = max(largest, magnitude)
		}
	}

	qWords, pWords, nonzeroQ, nonzeroP := 0, 0, 0, 0
	for _, diagonal := range matrix.Matrices[0].Vec {
		for _, limb := range diagonal.Q.Coeffs {
			qWords += len(limb)
			for _, word := range limb {
				if word != 0 {
					nonzeroQ++
				}
			}
		}
		for _, limb := range diagonal.P.Coeffs {
			pWords += len(limb)
			for _, word := range limb {
				if word != 0 {
					nonzeroP++
				}
			}
		}
	}
	t.Logf("logF=%d slot peak %.10g Q=%d/%d P=%d/%d", logF, largest, nonzeroQ, qWords, nonzeroP, pWords)
	if qWords != 16*15*p.N() || pWords != 16*p.N() {
		t.Fatalf("incorrect diagonal inventory: Q=%d P=%d", qWords, pWords)
	}
	if wantZero && (nonzeroQ != 0 || nonzeroP != 0) {
		t.Fatal("the frozen low-scale map should quantize entirely to zero")
	}
	if !wantZero && (nonzeroQ == 0 || nonzeroP == 0) {
		t.Fatal("the positive control has empty encoded diagonals")
	}
	return nil
}
