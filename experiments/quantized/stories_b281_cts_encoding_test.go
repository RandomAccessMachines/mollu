package quantized

import (
	"encoding/json"
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestBatch281PublicCtSEncoding(t *testing.T) {
	raw, err := os.ReadFile("../../benchmarks/batch-278-short-scale.json")
	checkSignedCKKSError(t, err)
	var geometry struct {
		Q []uint64 `json:"q"`
		P []uint64 `json:"p"`
	}
	checkSignedCKKSError(t, json.Unmarshal(raw, &geometry))
	if len(geometry.Q) != 15 || geometry.Q[0] != b249Q0 || geometry.Q[14] != 3735553 ||
		len(geometry.P) != 1 || geometry.P[0] != b249P {
		t.Fatal("B281 requires the frozen scalar middle limbs")
	}
	geometry.Q[0], geometry.Q[14] = 17179672577, 562949952798721
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: geometry.Q, P: geometry.P, LogDefaultScale: 20,
	})
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, b278CtSCount(t, params, ckks.NewEncoder(params), 20, false))
}
