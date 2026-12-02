package refresh

import (
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func TestBatch034CongruentDrops(t *testing.T) {
	if os.Getenv("MOLLU_BGV_SELECTOR_DIAGNOSTICS") != "1" {
		t.Skip("opt-in feasibility diagnostic")
	}
	base := projectionCKKSParameters(t)
	var plan struct {
		N int
		T uint64
		Q []uint64
		P []uint64
	}
	pipelineReadJSON(t, "../../benchmarks/batch-034-parity-prime-plan.json", &plan)
	if plan.N != base.N() || plan.T != 65537 || len(plan.Q) != 4 || plan.Q[0] != base.Q()[0] ||
		len(plan.P) != 1 || plan.P[0] != base.P()[0] {
		t.Fatal("different fixed parameters")
	}
	for _, q := range plan.Q[1:] {
		if q%plan.T != 2 || q%uint64(2*plan.N) != 1 {
			t.Fatal("incorrect planned prime congruence")
		}
	}
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: plan.Q, P: plan.P,
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: plan.T,
	})
	p := must(t, params, err)
	t.Logf("N=%d T=%d Q=%v P=%v", p.N(), p.PlaintextModulus(), p.Q(), p.P())
	runBGVParityProjectionAtScale(t, p, true, false, false, [3]bool{true, true, true}, bgvProjectionOptions{
		inputScale: p.DefaultScale(), centeredSelector: true, doubleSelector: true, traceRelease: true,
	})
}
