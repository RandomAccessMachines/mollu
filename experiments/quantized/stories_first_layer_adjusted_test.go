//go:build darwin || linux

package quantized

import (
	"os"
	"slices"
	"testing"
)

func TestBatch081FirstLayer(t *testing.T) {
	mode := os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE")
	if mode == "" {
		t.Skip("requires the prepared Batch 074 first-layer fixture")
	}
	if mode != "qualification" {
		t.Fatal("Batch 081 qualifies the full encrypted cut")
	}
	// This top-level test runs serially and restores the historical profile.
	original := storiesLayerModuli
	storiesLayerModuli = slices.Clone(original)
	t.Cleanup(func() { storiesLayerModuli = original })
	storiesLayerModuli[19], storiesLayerModuli[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	runStoriesFirstLayer(t, "081", 64)
}
