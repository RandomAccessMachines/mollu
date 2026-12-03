package quantized

import (
	"os"
	"testing"
)

func TestBatch136WiderPilot(t *testing.T) {
	if os.Getenv("MOLLU_B136_MODE") != "wider-pilot" {
		t.Skip("requires the separately declared wider Q1/Q2 pilot")
	}
	// The serial pilot reuses the unchanged kernel and check points. Keep its
	// wider modulus profile separate from the original deployment experiment.
	original := nibbleQ
	nibbleQ = []uint64{original[0], 576460752304439297, 576460752304832513}
	t.Cleanup(func() { nibbleQ = original })
	t.Setenv("MOLLU_B136_MODE", "pilot")
	TestBatch136NibbleTableFold(t)
}
