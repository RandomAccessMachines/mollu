package quantized

import (
	"encoding/json"
	"os"
	"testing"
)

type signedAffine struct {
	Kernel [8]int
	Bias   [8]int
}

type signedCase struct {
	Input  [8]int
	First  [8]int
	Output [8]int
}

type signedFixture struct {
	First, Second          signedAffine
	Cases                  []signedCase
	Polynomial             []string
	PolynomialInputDivisor int   `json:"polynomial_input_divisor"`
	FoldedTable            []int `json:"folded_table"`
	PaddedTable            []int `json:"padded_table"`
	InputRadius            int   `json:"input_radius"`
	ActivationThreshold    int   `json:"activation_threshold"`
}

func loadFixture(t *testing.T) signedFixture {
	t.Helper()
	data, err := os.ReadFile("../../benchmarks/batch-036-signed-activation-exact.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixture signedFixture
	if err := json.Unmarshal(data, &fixture); err != nil {
		t.Fatal(err)
	}
	if len(fixture.Cases) != 16 || len(fixture.Polynomial) != 18 || fixture.PolynomialInputDivisor != 16 ||
		len(fixture.FoldedTable) != 16 || len(fixture.PaddedTable) != 32 || fixture.InputRadius != 9 ||
		fixture.ActivationThreshold != 2 {
		t.Fatal("changed signed-activation fixture")
	}
	return fixture
}
