package refresh

import (
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func TestBatch035HybridTensoring(t *testing.T) {
	if os.Getenv("MOLLU_BGV_SELECTOR_DIAGNOSTICS") != "1" {
		t.Skip("opt-in mixed tensoring experiment")
	}
	base := projectionCKKSParameters(t)
	var plan struct {
		N int
		T uint64
		Q []uint64
		P []uint64
	}
	pipelineReadJSON(t, "../../benchmarks/batch-035-parity-prime-plan.json", &plan)
	if plan.N != base.N() || plan.T != 65537 || len(plan.Q) != 4 || plan.Q[0] != base.Q()[0] ||
		len(plan.P) != 1 || plan.P[0] != base.P()[0] {
		t.Fatal("different fixed parameters")
	}
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: plan.Q, P: plan.P,
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: plan.T,
	})
	p := must(t, params, err)
	one := p.DefaultScale()
	if !bgv.MulScaleInvariant(p, one, one, 2).Equal(one) ||
		plan.Q[2]%plan.T != 2 || plan.Q[3]%plan.T != 2 {
		t.Fatal("wrong alignment on the invariant stage")
	}
	t.Logf("N=%d T=%d Q=%v P=%v", p.N(), p.PlaintextModulus(), p.Q(), p.P())
	for _, arm := range []struct {
		name string
		plan [3]bool
	}{
		{"one_invariant", [3]bool{false, true, false}},
		{"two_invariant", [3]bool{false, true, true}},
	} {
		t.Run(arm.name, func(t *testing.T) {
			runBGVParityProjectionAtScale(t, p, true, false, false, [3]bool{true, true, true}, bgvProjectionOptions{
				inputScale: one, centeredSelector: true, doubleSelector: true, traceRelease: true,
				invariantStages: &arm.plan,
			})
		})
	}
}
