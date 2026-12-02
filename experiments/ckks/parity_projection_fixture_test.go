package refresh

import (
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	projectionWidth = 8
	projectionCount = 512
)

var projectionWeights = [projectionWidth]int64{-8, -7, -3, 0, 2, 4, 5, 7}

func projectionFixture() (values, signs, want []int64) {
	values = make([]int64, projectionWidth*projectionCount)
	signs = make([]int64, len(values))
	want = make([]int64, len(values))
	for column := range projectionCount {
		var dot int64
		for feature, weight := range projectionWeights {
			x := int64((63*feature+101*column+feature*column)%256 - 128)
			switch {
			case column == 0 && weight < 0, column == 1 && weight >= 0:
				x = -128
			case column == 0, column == 1:
				x = 127
			case column == 2:
				x = 0
			}
			index := feature*projectionCount + column
			values[index], signs[index] = x, 1
			if x%2 != 0 {
				signs[index] = -1
			}
			dot += x * weight
		}
		output := dot / 2
		if dot < 0 && dot%2 != 0 {
			output--
		}
		for feature := range projectionWidth {
			want[feature*projectionCount+column] = output
		}
	}
	return
}

func projectionCKKSParameters(tb testing.TB) ckks.Parameters {
	tb.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: []int{45, 38, 38, 38}, LogP: []int{50}, LogDefaultScale: 38,
	})
	return must(tb, params, err)
}
