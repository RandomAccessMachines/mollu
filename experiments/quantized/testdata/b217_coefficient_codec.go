package main

import (
	"fmt"
	"math/big"

	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func main() {
	const q = 87961108481
	const aux = 4503599627763713
	profiles := []struct {
		logN int
		t    uint64
	}{{14, 193}, {14, 257}, {14, 449}, {14, 577}, {13, 1153}, {13, 1217}, {13, 1601}}
	for _, c := range profiles {
		params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: c.logN,
			Q: []uint64{q}, P: []uint64{aux}, PlaintextModulus: c.t})
		if err != nil {
			panic(err)
		}
		pt := bgv.NewPlaintext(params, 0)
		pt.IsBatched = false
		n, plaintextDegree := params.N(), params.RingT().N()
		modulus := big.NewInt(q)
		inv := new(big.Int).ModInverse(new(big.Int).SetUint64(c.t), modulus)
		expect := make([]uint64, n)
		for i := 7; i < n; i += 8 {
			word := (int64(i)%int64(c.t) - int64(c.t/2))
			representative := new(big.Int).Mul(big.NewInt(word), inv)
			representative.Mod(representative, modulus)
			pt.Value.Coeffs[0][i] = representative.Uint64()
			expect[i] = (uint64(int64(c.t) + word)) % c.t
		}
		params.RingQ().NTT(pt.Value, pt.Value)
		unsigned := make([]uint64, n)
		if err := bgv.NewEncoder(params).Decode(pt, unsigned); err != nil {
			panic(err)
		}
		for i, v := range unsigned {
			if v != expect[i] {
				panic(fmt.Sprintf("t=%d coefficient %d want=%d got=%d", c.t, i, expect[i], v))
			}
		}
		signed := make([]int64, n)
		for i := range signed {
			signed[i] = -123456
		}
		if err := bgv.NewEncoder(params).Decode(pt, signed); err != nil {
			panic(err)
		}
		for _, v := range signed[plaintextDegree:] {
			if v != -123456 {
				panic("signed decode extent changed")
			}
		}
		fmt.Printf("N=%d t=%d backend RingT degree=%d unsigned coordinates=%d signed extent=%d\n", n, c.t, plaintextDegree, len(unsigned), plaintextDegree)
	}
}
