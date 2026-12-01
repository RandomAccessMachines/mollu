package refresh

import (
	"fmt"
	"slices"
	"testing"
)

func TestIndexedMaskRepresentsSamePayload(t *testing.T) {
	// Each row encrypts a public test payload under a fixed toy scalar key.
	// This checks indexed reconstruction, not indistinguishability for SHAKE.
	const modulus, target, degree, rows = 257, 13, 8, 17
	seed := [32]byte{20, 6, 2}
	context := []byte("switch-A-to-B/q257")
	destination := make([]uint64, degree)
	stream := sequentialMaskReader(seed, context, modulus)
	for row := 0; row < rows; row++ {
		expansions := [2][]uint64{make([]uint64, degree), make([]uint64, degree)}
		stream.fill(expansions[0], modulus)
		indexedMask(seed, context, uint64(row), modulus, expansions[1])
		for style, mask := range expansions {
			body := make([]uint64, degree)
			for i, word := range mask {
				message := uint64(row+i) % modulus
				body[i] = (message + modulus - (word*target)%modulus) % modulus
			}
			if style == 1 {
				indexedMask(seed, context, uint64(row), modulus, destination)
				if !slices.Equal(destination, mask) {
					t.Fatalf("row %d changed when reconstructed", row)
				}
			} else {
				copy(destination, mask)
			}
			for i := range body {
				if got := (body[i] + destination[i]*target) % modulus; got != uint64(row+i)%modulus {
					t.Fatalf("got wrong phase in row %d, coordinate %d", row, i)
				}
			}
		}
	}
}

func TestIndexedMaskSeparatesModulusStreams(t *testing.T) {
	seed := [32]byte{20, 6, 2}
	row := uint64(2)
	context := []byte("same-key-and-row")
	left := newSeedMaskReader(seed, context, "mollu/eval-mask/index/v2", 1152921504606830593, &row)
	right := newSeedMaskReader(seed, context, "mollu/eval-mask/index/v2", 1152921504606855169, &row)
	if left.next() == right.next() {
		t.Fatal("distinct moduli share the same raw mask stream in the fixed fixture")
	}
}

func BenchmarkSeedMaskRows(b *testing.B) {
	const modulus, degree, rows = 1152921504606830593, 2048, 128
	seed := [32]byte{1, 7}
	context := []byte("switch-A-to-B/limb0")
	full := make([]int, rows)
	for i := range full {
		full[i] = i
	}
	for _, workload := range []struct {
		label string
		rows  []int
	}{
		{"first", []int{0}},
		{"last", []int{127}},
		{"sparse", []int{0, 31, 84, 127}},
		{"all", full},
	} {
		selected := make([][]uint64, len(workload.rows))
		for i := range selected {
			selected[i] = make([]uint64, degree)
		}
		scratch := make([]uint64, degree)
		resident := make([][]uint64, rows)
		for i := range resident {
			resident[i] = make([]uint64, degree)
			indexedMask(seed, context, uint64(i), modulus, resident[i])
		}
		for _, mode := range []string{"stream", "indexed", "resident"} {
			b.Run(fmt.Sprintf("%s/%s", workload.label, mode), func(b *testing.B) {
				b.ReportAllocs()
				for b.Loop() {
					switch mode {
					case "stream":
						reader := sequentialMaskReader(seed, context, modulus)
						selectedIndex := 0
						for row := 0; row <= workload.rows[len(workload.rows)-1]; row++ {
							if row == workload.rows[selectedIndex] {
								reader.fill(selected[selectedIndex], modulus)
								selectedIndex++
							} else {
								reader.fill(scratch, modulus)
							}
						}
					case "indexed":
						for i, row := range workload.rows {
							indexedMask(seed, context, uint64(row), modulus, selected[i])
						}
					case "resident":
						for i, row := range workload.rows {
							copy(selected[i], resident[row])
						}
					}
				}
				expanded := len(workload.rows)
				if mode == "stream" {
					expanded = workload.rows[len(workload.rows)-1] + 1
				}
				if mode == "resident" {
					expanded = 0
					b.ReportMetric(float64(degree*rows*8), "resident_mask_B")
				}
				b.ReportMetric(float64(expanded*degree*8), "expanded_B/op")
				b.ReportMetric(float64(len(workload.rows)*degree*8), "output_B/op")
			})
		}
	}
}
