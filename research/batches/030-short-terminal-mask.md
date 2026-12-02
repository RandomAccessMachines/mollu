# Batch 030 short terminal mask on the unscaled-selector path

Use the unchanged Batch 029 unnormalized reduction at
`T=65537`, full Q and the same input and output contract.
The preceding samples pass all reduction stages and fail
somewhere in the terminal sequence.

Check the swapped rows, then the two rows of `2z+tag`
and `2tag+z`. Replace only the final canonical mask with
the centered selector that returns two on the value row
and zero on the other row. Its centered coefficient norm
must again be 257. Double the modular metadata scale
to absorb that factor, then add the usual `-1` on the
value row and apply the scale factor of four.

Keep the last operation and every earlier layer unchanged.
Require all signed outputs and all padding on three fresh
draws. Record the first exactness failure if one occurs.
No timings or changes to the key basis are in this batch.
