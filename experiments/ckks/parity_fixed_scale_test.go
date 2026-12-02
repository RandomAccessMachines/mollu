package refresh

import (
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func TestBatch028FixedBFVScale(t *testing.T) {
	if os.Getenv("MOLLU_BGV_SELECTOR_DIAGNOSTICS") != "1" {
		t.Skip("opt-in diagnostic with observed exactness failures")
	}
	base := projectionCKKSParameters(t)
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: base.Q(), P: base.P(),
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: bgvAttentionModulus,
	})
	p := must(t, params, err)
	one := p.DefaultScale()
	top := p.MaxLevel()
	scale := one.Div(bgv.MulScaleInvariant(p, one, one, top))
	if !bgv.MulScaleInvariant(p, scale, scale, top).Equal(scale) {
		t.Fatal("packed invariant tensoring does not preserve the fixed scale")
	}
	t.Logf("fixed modular input scale %d at Q level %d", scale.Uint64(), top)
	runBGVParityProjectionAtScale(t, p, true, true, false, [3]bool{}, bgvProjectionOptions{inputScale: scale})
}
