package refresh

import (
	"fmt"
	"math"
	"testing"
)

func realSlotMaxError(got, want []float64) (float64, error) {
	if len(got) == 0 || len(got) != len(want) {
		return 0, fmt.Errorf("real-slot length mismatch or empty input")
	}
	var maximum float64
	for i, observed := range got {
		absolute := math.Abs(observed - want[i])
		if !asymmetricFinite(absolute) {
			return 0, fmt.Errorf("nonfinite real-slot error at %d", i)
		}
		maximum = max(maximum, absolute)
	}
	return maximum, nil
}

func TestRealSlotErrorRejectsNonfinite(t *testing.T) {
	for _, value := range []float64{math.NaN(), math.Inf(1), math.Inf(-1)} {
		for _, pair := range [][2]float64{{value, 0}, {0, value}, {value, value}} {
			if _, err := realSlotMaxError([]float64{0, pair[0]}, []float64{0, pair[1]}); err == nil {
				t.Fatalf("accepted nonfinite slot %v", pair)
			}
		}
	}
	got, err := realSlotMaxError([]float64{1, -2}, []float64{0, 0})
	if err != nil || got != 2 {
		t.Fatalf("bad finite control: %g, %v", got, err)
	}
}
