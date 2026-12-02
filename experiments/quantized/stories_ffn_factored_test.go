//go:build darwin || linux

package quantized

import (
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type storiesGateGeometry struct {
	level int
	scale rlwe.Scale
}

func storiesFactoredGeometry(p ckks.Parameters, gateLevel int, gateScale rlwe.Scale,
	factorCount int) (hLevel int, hScale rlwe.Scale) {
	q := p.Q()
	leaf := storiesGateGeometry{level: gateLevel - 1,
		scale: gateScale.Mul(gateScale).Div(rlwe.NewScale(q[gateLevel]))}
	tree := make([]storiesGateGeometry, factorCount+1)
	tree[0] = storiesGateGeometry{level: gateLevel, scale: gateScale}
	for i := 1; i < len(tree); i++ {
		tree[i] = leaf
	}
	for len(tree) > 1 {
		remaining := tree[:0]
		for i := 0; i+1 < len(tree); i += 2 {
			level := min(tree[i].level, tree[i+1].level)
			scale := tree[i].scale.Mul(tree[i+1].scale).Div(rlwe.NewScale(q[level]))
			remaining = append(remaining, storiesGateGeometry{level: level - 1, scale: scale})
		}
		if len(tree)%2 != 0 {
			remaining = append(remaining, tree[len(tree)-1])
		}
		tree = remaining
	}
	return tree[0].level, tree[0].scale
}

// Multiply the normalized up value by the product of the real monic
// factors. The plan absorbs the leading coefficient into the down map.
func (e *storiesFFNEvaluator) activateFactored(t *testing.T, gate, up *rlwe.Ciphertext,
	factors [][2]float64) *rlwe.Ciphertext {
	t.Helper()
	if len(factors) == 0 || !gate.Scale.Equal(up.Scale) || gate.Level() != up.Level() {
		t.Fatal("incompatible real factor input")
	}
	square, err := e.eval.MulRelinNew(gate, gate)
	checkSignedCKKSError(t, err)
	squareScale := square.Scale
	tree := make([]*rlwe.Ciphertext, len(factors)+1)
	tree[0] = up
	for i, factor := range factors {
		// Lift b*t into the scale of t². Integer multiplication keeps the
		// original scale; reporting Δ² then divides its value by Δ.
		word := math.RoundToEven(factor[0] * gate.Scale.Float64())
		if !storiesFinite(word) || math.Abs(word) >= 1<<53 {
			t.Fatal("real quadratic linear term exceeds exact word conversion")
		}
		linear, err := e.eval.MulNew(gate, int64(word))
		checkSignedCKKSError(t, err)
		linear.Scale = squareScale
		prepared := square
		if i+1 < len(factors) {
			prepared = square.CopyNew()
		}
		checkSignedCKKSError(t, e.eval.Add(prepared, linear, prepared))
		checkSignedCKKSError(t, e.eval.Add(prepared, factor[1], prepared))
		checkSignedCKKSError(t, e.eval.Rescale(prepared, prepared))
		tree[i+1] = prepared
	}
	for len(tree) > 1 {
		remaining := tree[:0]
		for i := 0; i+1 < len(tree); i += 2 {
			product, err := e.eval.MulRelinNew(tree[i], tree[i+1])
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, e.eval.Rescale(product, product))
			remaining = append(remaining, product)
		}
		if len(tree)%2 != 0 {
			remaining = append(remaining, tree[len(tree)-1])
		}
		tree = remaining
	}
	return tree[0]
}
