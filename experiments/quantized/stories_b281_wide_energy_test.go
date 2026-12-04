package quantized

import "testing"

func TestBatch281WideEnergy(t *testing.T) {
	b279Scout(t, b279Policy{
		Q0: 17179672577, Paid: 741451, StrictTag: 1 << 30,
		Env: "MOLLU_B281", Schema: "mollu/b281/wide-energy/v1",
		Spec: "281-wide-energy-spec.md", SpecSHA: "e87f9a38b44edf004d33933958e6d7d780b12f531ac38b156a444cd790cdede4",
	})
}
