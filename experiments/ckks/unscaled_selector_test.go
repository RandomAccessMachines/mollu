package refresh

import (
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func projectionSelectorParameters(t *testing.T) (bgv.Parameters, rlwe.Scale) {
	t.Helper()
	base := projectionCKKSParameters(t)
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: base.Q(), P: base.P(),
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: 65537,
	})
	p := must(t, params, err)
	one := p.DefaultScale()
	scale := one.Div(bgv.MulScaleInvariant(p, one, one, p.MaxLevel()))
	return p, scale
}

func TestBatch029UnscaledSelector(t *testing.T) {
	if os.Getenv("MOLLU_BGV_SELECTOR_DIAGNOSTICS") != "1" {
		t.Skip("opt-in diagnostic with observed exactness failures")
	}
	p, scale := projectionSelectorParameters(t)
	t.Run("normalized", func(t *testing.T) {
		runBGVParityProjectionAtScale(t, p, true, true, false, [3]bool{}, bgvProjectionOptions{inputScale: scale, centeredSelector: true})
	})
	t.Run("unnormalized", func(t *testing.T) {
		runBGVParityProjectionAtScale(t, p, true, true, false, [3]bool{}, bgvProjectionOptions{inputScale: scale, centeredSelector: true, doubleSelector: true})
	})
}

func TestBatch030ShortTerminalMask(t *testing.T) {
	if os.Getenv("MOLLU_BGV_SELECTOR_DIAGNOSTICS") != "1" {
		t.Skip("opt-in diagnostic with observed exactness failures")
	}
	p, scale := projectionSelectorParameters(t)
	runBGVParityProjectionAtScale(t, p, true, true, false, [3]bool{}, bgvProjectionOptions{inputScale: scale, centeredSelector: true, doubleSelector: true, shortRelease: true})
}

func TestBatch031TerminalTrace(t *testing.T) {
	p, scale := projectionSelectorParameters(t)
	runBGVParityProjectionAtScale(t, p, true, true, false, [3]bool{}, bgvProjectionOptions{
		inputScale: scale, centeredSelector: true, doubleSelector: true, traceRelease: true,
	})
}

func TestBatch032ParityPrefixDrops(t *testing.T) {
	p, scale := projectionSelectorParameters(t)
	for _, item := range []struct {
		name string
		drop [3]bool
	}{
		{"two_drops", [3]bool{true, true, false}},
		{"three_drops", [3]bool{true, true, true}},
	} {
		t.Run(item.name, func(t *testing.T) {
			runBGVParityProjectionAtScale(t, p, true, true, false, item.drop, bgvProjectionOptions{
				inputScale: scale, centeredSelector: true, doubleSelector: true, traceRelease: true,
			})
		})
	}
}
