# Batch 031 release the quotient by a row trace

Keep the Batch 030 plaintext modulus, ciphertext primes,
weights, input contract and short unscaled selectors. In
the last packed reduction only, double the value of its
sum branch while retaining its aligned modular scale.
The resulting logical rows contain `2z` and the parity
sign of z. No other reduction changes.

The row exchange and addition produce `2z+tag` in both
rows. Subtract one in every slot and multiply the metadata
scale by four. The output contract is the same 512 signed
quotients with copies in both rows. Every released slot must
contain the requested quotient. The raw score and parity
tag must be absent from the released plaintext.

Require four fresh full-Q draws with exact reduction,
row-exchange, and output checks. Record the work and
serialized material under the frozen primes. Even if all
draws pass, this batch makes no claims about uniform noise,
matched security, end-to-end models or runtime.
