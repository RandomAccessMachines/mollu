"""Replay the archived inverse rejection and key-cap counts without model weights."""

from fractions import Fraction

from experiments.stories_b202_factored_rms import (
    ARCHIVES, BENCH, GATE, SCHEMA, SOURCE, cohorts, cost, digest, exact_value, read, require,
)


def main():
    receipt = read(BENCH / "batch-202-factored-rms.json")
    require(receipt["schema"] == SCHEMA and receipt["source_sha256"] == digest(SOURCE), "detached fit source")
    require(receipt["sources"] == {k: digest(p) for k, p in ARCHIVES.items()}, "detached RMS fixtures")
    archives = {k: read(p) for k, p in ARCHIVES.items()}
    require(receipt["cost"] == cost(archives["native"]), "changed key-cap counts")
    rosters = cohorts(archives)
    failures = []
    for name, cohort in receipt["cohorts"].items():
        peak = cohort["peak"]
        row, = (norm for norm, _ in rosters[name] if norm["tokens"] == peak["tokens"])
        h = peak["head"]
        energy = row["fitted_paired_energies"][h]
        target = Fraction(row["fitted_paired_inverses"][h])
        error = abs(exact_value(receipt["fit"], energy, h) - target)
        require(energy == peak["energy"] and error == Fraction(peak["exact_abs_error"]), "changed inverse witness")
        require((error > GATE) == peak["exceeds_gate"], "changed inverse gate")
        if error > GATE:
            failures.append(name)
    require(failures == ["holdout_b"] and receipt["decision"] == "reject", "changed frozen rejection")
    print("B202 exact held-out inverse witness and key caps verified")


if __name__ == "__main__":
    main()
