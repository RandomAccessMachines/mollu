"""Produce the public evaluation-key inventory implied by the Batch 011 fixture."""

import json
import sys
from pathlib import Path


def manifest(report):
    q = report["q"]
    low_p = [report["profiles"][0]["p"][0]]
    bases = {"low": {"q": q[:1], "p": low_p}}
    keys = [{
        "id": "bridge/low", "basis": "low", "source": "dense", "target": "sparse",
        "role": "dense-to-sparse before ModUp", "index_groups": [[0]],
    }]
    deployments = {}
    for profile in report["profiles"]:
        name, auxiliary = profile["basis_name"], profile["p"]
        bases[name] = {"q": q, "p": auxiliary}
        groups = [list(range(start, min(start + len(auxiliary), len(q))))
                  for start in range(0, len(q), len(auxiliary))]
        if len(groups) != profile["native_return_rows"]:
            raise ValueError("native rows disagree with the pinned generator")
        generic = []
        native_return = f"{name}/native-return"
        keys.append({
            "id": native_return, "basis": name, "source": "sparse", "target": "dense",
            "role": "sparse-to-dense ModUp return", "index_groups": groups,
        })
        relin = f"{name}/relinearization"
        keys.append({
            "id": relin, "basis": name, "source": "dense^2", "target": "dense",
            "role": "EvalMod polynomial and double angles", "index_groups": groups,
        })
        generic.append(relin)
        for g in profile["native_galois_elements"]:
            identifier = f"{name}/galois-{g}"
            keys.append({
                "id": identifier, "basis": name, "source": "dense",
                "target": f"automorphism inverse {g} of dense",
                "role": "Galois inventory for Trace, CtS, StC, projection", "index_groups": groups,
            })
            generic.append(identifier)
        deployments[name] = ["bridge/low", native_return, *generic]
        if "grouped_end_indices" in profile:
            ends = profile["grouped_end_indices"]
            indexed = [list(range(a, b)) for a, b in zip([0, *ends[:-1]], ends, strict=True)]
            if len(indexed) != profile["grouped_return_rows"]:
                raise ValueError("grouped rows disagree with recorded ends")
            grouped = f"{name}/grouped-return"
            keys.append({
                "id": grouped, "basis": name, "source": "sparse", "target": "dense",
                "role": "fresh grouped sparse-to-dense ModUp return", "index_groups": indexed,
            })
            deployments[f"{name}/hybrid-minimal"] = [
                "bridge/low", grouped, *[id_ for id_ in deployments["native-one56"]
                                         if id_ not in ("bridge/low", "native-one56/native-return")]
            ]
    for key in keys:
        covered = sorted(i for group in key["index_groups"] for i in group)
        if covered != list(range(len(bases[key["basis"]]["q"]))):
            raise ValueError(f"invalid support partition for {key['id']}")
    row_counts = {key["id"]: len(key["index_groups"]) for key in keys}
    return {
        "n": report["ring_degree"],
        "source_evidence": "batch-011-asymmetric-refresh.json and pinned Lattigo v6.2.0 key generation",
        "secrets": {
            "dense": {"sample": "fixed-weight ternary", "weight": report["dense_weight"]},
            "sparse": {"sample": "independent fixed-weight ternary", "weight": report["sparse_weight"]},
            "derived": "squares and Galois images are functions of the same realized dense secret",
        },
        "row_distribution": {
            "mask": "fresh uniform QP mask per stored row",
            "error": {"distribution": "bounded discrete Gaussian", "sigma": 3.2, "bound": 19.2},
            "message": "product(P) times the source on the indicated Q indices, zero on complement Q and all P limbs",
            "dependencies": "one low row reused identically across the fixture, all other rows sampled afresh under the same dense and sparse secrets",
        },
        "basis": bases,
        "published_keys": keys,
        "deployment_key_ids": deployments,
        "deployment_row_counts": {name: sum(row_counts[id_] for id_ in bank)
                                   for name, bank in deployments.items()},
        "all_fixture_row_count": sum(row_counts.values()),
        "active_usage": {
            "low_bridge": "q0 / p0 only",
            "return": "full Q / full specified P",
            "galois_and_relinearization": "selected Q prefixes with full specified P, per-stage level transitions in raw report",
        },
        "security": "unresolved joint KDM across bridge cycle, rotations, squares and multiple bases. No challenge decryption oracle modeled",
    }


if __name__ == "__main__":
    print(json.dumps(manifest(json.loads(Path(sys.argv[1]).read_text())), indent=2))
