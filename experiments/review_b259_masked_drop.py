"""Verify the B259 same-high-phase masked drop on three frozen fields."""

from hashlib import sha256
from pathlib import Path

from experiments.execution_provenance import require, strict_json
from experiments.review_b250_early_low import (
    ENERGY_STRIDE, FEATURE_COUNT, QUERY_COUNT, SUBRING_DEGREE, SUBRING_ORDER,
    center, evaluate, inverse_subring, primitive_root, residual_words,
)
from experiments.stories_b219_small_field_receiver import fixture_bytes


ARCHIVE = Path(__file__).resolve().parents[1] / "benchmarks/batch-259-high-fold-drop.json"
ARCHIVE_SHA = "b9712aa3db477d6a23499308f4159abae18c636c170d131bb6680e4eeb63ddd4"
OFFSET = 9 << 44
# Centered normalized Y^5 coefficient, then clean and masked first field words.
WITNESSES = {
    193238228697089: (546185218588670, 182665152772253, 109596415505505),
    14123009: (7372800, 1778942, 1106515),
    14155777: (7274496, 1318457, 10751199),
}


def aggregate_constant(residual, root, field):
    slots = [None]*SUBRING_DEGREE
    for j in range(SUBRING_DEGREE//2):
        exponent = pow(5, j, SUBRING_ORDER)
        value = residual[j % QUERY_COUNT][j//QUERY_COUNT]
        for signed in (exponent, SUBRING_ORDER-exponent):
            index = (signed-1)//2
            require(slots[index] is None, "duplicate subring slot")
            slots[index] = value % field
    a = inverse_subring(slots, root, field)
    signed_square_constant = a[0]**2-sum(a[i]*a[-i] for i in range(1, SUBRING_DEGREE))
    return FEATURE_COUNT*signed_square_constant+center(-OFFSET, field)


def masked_delta(constant, field, q0, dropped):
    # S=1+Y+...+Y^5, c1=h*S and c0=t^-1*A-c1*S. The clean A has
    # support on multiples of ENERGY_STRIDE, so only A[0] overlaps S^2.
    q = q0*dropped
    h = dropped//2
    require(10 < ENERGY_STRIDE and (h+h)//dropped == 0, "support or mask rounding")
    inv_t = pow(field, -1, q)
    delta = []
    for i in range(11):
        word = constant if i == 0 else 0
        product = h*min(i+1, 11-i)
        clean = word*inv_t % q
        masked = (clean-product) % q
        require(center(field*(masked+product), q) == word, "high phase changed")
        rho0 = center(masked, dropped)
        lift, remainder = divmod(word-field*(rho0+product), dropped)
        lowered = center(field*((masked+h)//dropped), q0)
        require(remainder == 0 and center(lift, q0) == lowered, "signed quotient differs")
        clean_lowered = center(field*((clean+h)//dropped), q0)
        delta.append((lowered-clean_lowered) % field)
        if i == 5:
            require(rho0 == 3 and lift == -3*field and lowered != lift, "missing Y^5 wrap")
            require(lowered == WITNESSES[field][0] and delta[-1] != 0, "wrong Y^5 witness")
    return delta


def main():
    raw = ARCHIVE.read_bytes()
    require(sha256(raw).hexdigest() == ARCHIVE_SHA, "B259 archive changed")
    archive = strict_json(raw)
    fixture = fixture_bytes()
    require(sha256(fixture).hexdigest() == archive["fixture_sha256"], "B259 fixture changed")
    rows = strict_json(fixture)["rows"]
    require(len(rows) == QUERY_COUNT and rows[0]["tokens"] == [259, 421], "frozen query roster")
    residual = residual_words(rows, *archive["quantizer"])
    require([row["t"] for row in archive["fields"]] == list(WITNESSES), "frozen field roster")
    for row in archive["fields"]:
        field = row["t"]
        q0, dropped = row["ordered_q"]
        root = pow(primitive_root(field), 4, field)
        constant = aggregate_constant(residual, root, field)
        require(constant == row["high_affine"]["unwrapped_lift"]["peak_absolute_argument"], "high aggregate witness")
        delta = masked_delta(constant, field, q0, dropped)
        roots = [pow(root, pow(5, i, SUBRING_ORDER), field) for i in range(QUERY_COUNT)]
        require(len(set(roots)) == QUERY_COUNT, "query roots collide")
        changes = [dropped*evaluate(delta, x, field) % field for x in roots]
        require(all(changes), "a selected field word survived remasking")
        clean = (sum(x*x for x in residual[0])-OFFSET) % field
        masked = (clean+changes[0]) % field
        require((clean, masked) == WITNESSES[field][1:], "wrong first query witness")
        print(f"B259 t={field}: {clean} -> {masked}, {len(changes)} distinct query roots changed")


if __name__ == "__main__":
    main()
