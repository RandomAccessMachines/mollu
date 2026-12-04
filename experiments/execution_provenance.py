"""Validate a local CPU campaign against its versioned launch and observation record."""

import gzip
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import uuid


PREPARED_SCHEMA = "mollu-prepared-executable/v1"
MANIFEST_SCHEMA = "mollu-execution-manifest/v1"
VERIFIED_OBSERVER_SCHEMA = "mollu-cpu-observer/v1"
RESERVATION_SCHEMA = "mollu-cpu-reservation/v1"
CLOCK_DRIFT_NS = 100_000_000
INTERVAL_NS = 2_000_000_000
MAX_GAP_NS = 5_000_000_000
GO_TEST_ARGS = ["-test.run=^TestMinimalPipelineCampaign$", "-test.v", "-test.timeout=10m", "-test.count=1"]
COVERED_WORK = {"mollu", "prune", "builds", "calibration", "estimation", "verification"}
FRESH_CLASSIFIER = "classifier-fresh-client"
DENSE_CLASSIFIER = "classifier-dense-fresh-client"
RECENTERED_CLASSIFIER = "classifier-recentered-dense-client"
LIVE_SQUARE_CLASSIFIER = "classifier-live-square"
N8192_LIVE_SQUARE_CLASSIFIER = "classifier-n8192-live-square"
B322_SPEC = "research/batches/322-classifier-n8192-live-square-spec.md"
B322_SPEC_SHA256 = "08037fecdae51fa729d8ce29f7265186db43c805ebd75b898818588d0c1d9ea7"
B322_ARM_ORDER = tuple(permutations(("bgv_repeated", "bgv_sparse", "ci"))) * 2
B322_QUALIFICATION_FILES = {
    "bgv_repeated": ("benchmarks/batch-316-bgv-sized-keep-raw.json.gz",
                     "448a5f698d6c79c86f78f8990acf4fa279752b8dfeba8f3c49f5d671ad625c71"),
    "bgv_repeated_review": ("research/reviews/batch-316-independent.md",
                            "50e89f3f6b6bb3d5bdf638f74c976b16af474db0bdffe3c132203a2aa1588d8e"),
    "bgv_sparse": ("benchmarks/batch-321-bgv-native-sparse-raw.json.gz",
                   "4480c9d3303a782bc1ba9f40925ac5e155c3888d8ec4f313e93e43b5f560170f"),
    "bgv_sparse_review": ("research/reviews/batches-320-321-independent.md",
                          "47be262fbcd9abcbeaae32e2c8d66c243b93a7ce5b283605c30598dba500436b"),
    "ci": ("benchmarks/batch-319-ci-n8192-native-raw.json.gz",
           "429ec29bcc476634f0848470d563eb8afb0a6f50e9436e49c3bb406ce0c0e088"),
    "ci_review": ("research/reviews/batches-317-319-independent.md",
                  "f0c57260d427a8a87e32ca9656c81bbf3be5d39390b348f761188531b2cb5675"),
}
B313_SPEC = "research/batches/313-keyless-continued-client-spec.md"
B313_SPEC_SHA256 = "a743f358cce2c5d20977587e1cb5beaf4416ecdb9e24b21a3eda5a2d256390e6"
B313_QUALIFICATION_FILES = {
    "bgv": ("benchmarks/batch-309-retained-bgv-square-raw.json",
            "54f18d1d1deb927eb7d37bfd38fb876ac7e045ba673ab4a79b20e7b18019d50f"),
    "bgv_review": ("research/reviews/batch-308-309-independent.md",
                   "4ca7c72bacc407c65fcb4f5fbc9be93f0dbd84e0dd2eaab5a44bae50213bc10f"),
    "ci": ("benchmarks/batch-312-native-h47-raw.json.gz",
           "df3960dbcbd3de48cb2341c53f3b89d94cda0a5de3f3c1297885e0a8e812dc86"),
    "ci_review": ("research/reviews/batch-312-independent.md",
                  "aa2d4215027eb4e06111754dd33474cd227fbe9e379c32d21daef77191e130f8"),
}
B312_UNCOMPRESSED_SHA256 = "9016c3a1cf74d5f97720406e81e08763908180ffa6c820c3139cdfcb5404a4ba"
B306_QUALIFICATION = "benchmarks/batch-305-ci-recenter-raw.json"
B306_QUALIFICATION_SHA256 = "c3a3cbdb13e40f4665b15340ac189459c9d08d3badf2b02f7eff370dc1f13494"
B306_REVIEW = "research/reviews/batch-305-independent.md"
B306_REVIEW_SHA256 = "2158752852d3b97e5fe6d55e5f6bb5496cfc0e853f01a92a970a8faf3d830e67"
B306_CENTERS = (518, 312, 259, 203, 1209, 201, 322, 410, 352, 589)
B306_SCALES = ("0x1.4cp+29", "0x1.aec5d7e399873f1b1fc46afd7d7a3088p+33", "0x1.6f74b2a5a364f23985a0d2df0efa9158p+44")
B306_FRAME = "cfc0a0b87877d8145e900553936b4690d4a0fac064889fcbe836ada6fca228c6"
COLD_CLASSIFIER = "classifier-cold-plan"
OUTER_COLD_CLASSIFIER = "classifier-cold-outer-rlwe"
PAIRED_RMS = "rms-paired-transport"
CPU_SWITCH_CHAIN = "cpu-switch-chain"
RMS_FIXTURE_SHA256 = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
RMS_B170_SHA256 = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
COLD_OVERLAYS = {COLD_CLASSIFIER: "b253_overlay", OUTER_COLD_CLASSIFIER: "b256_overlay"}
COLD_JOINT_SHA256 = "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6"
COLD_ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC") * 2
PROTOCOLS = {
    "confirmation": "mollu-batch015-confirmation/v1",
    "mixed-one-p": "mollu-batch016-mixed-one-p/v1",
    "mixed-two-p": "mollu-batch016-mixed-two-p/v1",
    "cap-one-p": "mollu-batch017-cap-one-p/v1",
    "cap-one-p-balanced": "mollu-batch018-cap-one-p-balanced/v1",
    "classifier-transaction": "mollu-batch239-classifier-transaction/v1",
    "classifier-early-bgv": "mollu-batch241-classifier-early-bgv/v1",
    FRESH_CLASSIFIER: "mollu-batch243-classifier-fresh-client/v1",
    DENSE_CLASSIFIER: "mollu-batch304-classifier-dense-fresh-client/v1",
    RECENTERED_CLASSIFIER: "mollu-batch306-classifier-recentered-dense-client/v1",
    LIVE_SQUARE_CLASSIFIER: "mollu-batch313-classifier-live-square/v1",
    N8192_LIVE_SQUARE_CLASSIFIER: "mollu-batch322-classifier-n8192-live-square/v1",
    COLD_CLASSIFIER: "mollu-batch253-classifier-cold-plan/v1",
    OUTER_COLD_CLASSIFIER: "mollu-batch256-classifier-cold-outer-rlwe/v1",
    PAIRED_RMS: "mollu-batch265-rms-paired-transport/v1",
    CPU_SWITCH_CHAIN: "mollu-batch346-cpu-switch-chain/v1",
}
CLASSIFIER_TESTS = {
    "classifier-transaction": "TestBatch239ClassifierTransaction",
    "classifier-early-bgv": "TestBatch241ClassifierTransaction",
    FRESH_CLASSIFIER: "TestBatch243FreshClientTransaction",
    DENSE_CLASSIFIER: "TestBatch304DenseFreshClient",
    RECENTERED_CLASSIFIER: "TestBatch306RecenteredDenseClient",
    LIVE_SQUARE_CLASSIFIER: "TestBatch313LiveSquareClient",
    N8192_LIVE_SQUARE_CLASSIFIER: "TestBatch322N8192LiveSquareClient",
    COLD_CLASSIFIER: "TestBatch253ColdPlanFirstTransaction",
    OUTER_COLD_CLASSIFIER: "TestBatch256ColdOuterFirstTransaction",
}
QUANTIZED_TESTS = {**CLASSIFIER_TESTS, PAIRED_RMS: "TestBatch265PairedTransport"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strict_json(data):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, f"duplicate JSON key {key!r}")
            obj[key] = value
        return obj

    def reject_constant(token):
        raise ValueError(f"invalid JSON number {token!r}")

    obj = json.loads(data, object_pairs_hook=unique, parse_constant=reject_constant)
    require(isinstance(obj, dict), "expected a JSON object")
    return obj


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_json(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def is_digest(value, size=64):
    return isinstance(value, str) and len(value) == size and all(ch in "0123456789abcdef" for ch in value)


def positive_int(value):
    return type(value) is int and value > 0


def configuration(mode):
    require(mode in PROTOCOLS, f"unrecognized campaign mode {mode!r}")
    if mode == CPU_SWITCH_CHAIN:
        from copy import deepcopy

        if __package__:
            from .replay_b346_cpu_switch_chain import B346_CONFIG
        else:
            from experiments.replay_b346_cpu_switch_chain import B346_CONFIG

        return deepcopy(B346_CONFIG)
    if mode == PAIRED_RMS:
        return {"mode": mode, "log_n": 13, "query_count": 32, "features": 64,
                "draws": 12, "timed_inputs": 2, "warmups": 1, "arm_order": list(COLD_ORDERS),
                "gomaxprocs": 1, "gomemlimit": "3000MiB", "gogc": "100",
                "fixture_sha256": RMS_FIXTURE_SHA256, "b170_sha256": RMS_B170_SHA256}
    if mode in (DENSE_CLASSIFIER, RECENTERED_CLASSIFIER, LIVE_SQUARE_CLASSIFIER, N8192_LIVE_SQUARE_CLASSIFIER):
        config = {"mode": mode, "log_n": 12, "query_count": 4096, "draws": 12,
                "timed_inputs": 1, "warmups": 1, "arm_order": ["AB", "BA"] * 6,
                "gomaxprocs": 1, "gomemlimit": "2200MiB", "gogc": "100",
                "spec_sha256": "90f757c3a046faa3190bef4965ef2669d90117bd77c6253429cd7c5c568e0a2f",
                "holdout_sha256": "4eb602d6db7bafa6e8e1df1143a5272ed960a9f1feca9462618e8e6a18b80619",
                "calibration_sha256": "a4f661432a6df97386511b05bebe98beed83c1bb6190aeef8af713441f4b4854"}
        if mode == RECENTERED_CLASSIFIER:
            config.update(spec_sha256="610ed279f5a56a6cb129e8a8aafb253717de53da485a6d32511134b6756e943b",
                          qualification_sha256=B306_QUALIFICATION_SHA256, qualification_review_sha256=B306_REVIEW_SHA256,
                          ci_multiplier=166,
                          ci_centers=list(B306_CENTERS), ci_scales=list(B306_SCALES), ci_frame_contract_sha256=B306_FRAME)
        elif mode == LIVE_SQUARE_CLASSIFIER:
            config.update(spec_sha256=B313_SPEC_SHA256,
                          qualifications={name: entry[1] for name, entry in B313_QUALIFICATION_FILES.items()})
        elif mode == N8192_LIVE_SQUARE_CLASSIFIER:
            config.update(log_n=13, arm_order=[list(order) for order in B322_ARM_ORDER], gomemlimit="3000MiB",
                          spec_sha256=B322_SPEC_SHA256,
                          qualifications={name: entry[1] for name, entry in B322_QUALIFICATION_FILES.items()})
        return config
    if mode in CLASSIFIER_TESTS:
        order = ("BC", "CB") * 6 if mode == FRESH_CLASSIFIER else ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC") * 2
        config = {"mode": mode, "log_n": 12, "query_count": 512, "draws": 12, "timed_inputs": 2,
                  "arm_order": list(order), "gomaxprocs": 1, "gomemlimit": "2200MiB", "gogc": "100"}
        if mode in COLD_OVERLAYS:
            config.update(arm_order=list(COLD_ORDERS), joint_basis_sha256=COLD_JOINT_SHA256,
                          preparation="fresh_public_plan_cached_raw_joint_basis", warmups=0)
        if mode == OUTER_COLD_CLASSIFIER:
            config["outer_specialization"] = "C"
        return config
    config = {
        "mode": mode,
        "layout": "indexed",
        "log_n": 15,
        "log_slots": 7,
        "draws": 2 if mode == "cap-one-p" else 4,
        "timed_inputs": 2,
        "gomaxprocs": 2,
        "gomemlimit": "6800MiB",
        "gogc": "100",
    }
    if mode == "cap-one-p-balanced":
        arms = {
            "A": "native", "B": "native-capped",
            "C": "one-p-return-mixed-trace", "D": "one-p-return-mixed-trace-capped",
        }
        config["arm_order"] = [[arms[arm] for arm in order] for order in ("ABDC", "BCAD", "CDBA", "DACB")]
    return config


def validate_b306_qualification(path):
    receipt_bytes = path.read_bytes()
    receipt_sha = sha256(receipt_bytes)
    require(receipt_sha == B306_QUALIFICATION_SHA256, "B306 requires the pinned B305 native qualification")
    receipt = strict_json(receipt_bytes)
    config = configuration(RECENTERED_CLASSIFIER)
    require(receipt["source_revision"] == "18a38c362fa435f92f47812376e59edf48e9980b"
            and receipt["schema"] == "mollu/b305-ci-recenter-native/v1"
            and receipt["status"] == "complete" and receipt["decision"] == "encrypted_draws_recorded"
            and receipt["b301_mixed_sha256"] == config["holdout_sha256"]
            and receipt["slots"] == 4096 and receipt["ring"] == "ConjugateInvariant"
            and receipt["q"] == [288230376150876161, 8273921, 33538049] and receipt["p"] == []
            and receipt["complex_gate"] == 0.25, "wrong B305 realized phase profile for B306")
    plan = receipt["profiles"]["recentered"]
    require(plan["selected_multiplier"] == config["ci_multiplier"] and plan["centers"] == config["ci_centers"]
            and plan["frame_contract_sha256"] == config["ci_frame_contract_sha256"], "wrong B306 selected CI variant")
    screened = [row for row in plan["public_screen"] if row["admitted"]]
    trial = screened[-1]
    for panel in ("training", "synthetic"):
        row = trial[panel]
        require(row["admitted"] is True and row["multiplier"] == config["ci_multiplier"]
                and [row[k] for k in ("input_scale_hex", "hidden_scale_hex", "final_scale_hex")] == config["ci_scales"],
                "B305 native public scale no longer qualifies")
    draws = plan["draws"]
    require([(row["fixture"], row["draw"]) for row in draws] ==
            [(fixture, index) for fixture in ("b301_mixed", "fresh_synthetic") for index in range(2)],
            "missing or reordered B305 recentered correctness draws")
    require(all(row["qualified"] is True and row["hidden_pass"] is True and row["release_pass"] is True
                and row["evaluation_bank_bytes"] == 0 and row["request_bytes"] == 6946848 and row["reply_bytes"] == 1484832
                for row in draws), "the recentered CI variant did not pass both qualification fixtures")
    return receipt_sha


def b306_prepared_qualification(repo):
    review_sha = file_sha256(repo / B306_REVIEW)
    require(review_sha == B306_REVIEW_SHA256, "B306 independent qualification review differs")
    return {"b306_qualification_sha256": validate_b306_qualification(repo / B306_QUALIFICATION),
            "b306_qualification_review_sha256": review_sha}


def b313_prepared_qualification(repo):
    if __package__:
        from .replay_b313_live_square import validate_native_qualification
    else:
        from experiments.replay_b313_live_square import validate_native_qualification

    require(file_sha256(repo / B313_SPEC) == B313_SPEC_SHA256, "B313 frozen specification differs")
    digests = {}
    for name, (relative, frozen_digest) in B313_QUALIFICATION_FILES.items():
        data = (repo / relative).read_bytes()
        require(is_digest(frozen_digest) and sha256(data) == frozen_digest,
                f"B313 requires the pinned {name} qualification artifact")
        if name == "ci":
            data = gzip.decompress(data)
            require(sha256(data) == B312_UNCOMPRESSED_SHA256, "B313 native CI qualification payload differs")
        if name in ("bgv", "ci"):
            validate_native_qualification(name, strict_json(data))
        digests[name] = frozen_digest
    return {"qualifications": digests}


def b322_prepared_qualification(repo):
    if __package__:
        from .replay_b322_n8192_live_square import validate_native_qualification
    else:
        from experiments.replay_b322_n8192_live_square import validate_native_qualification

    require(file_sha256(repo / B322_SPEC) == B322_SPEC_SHA256, "B322 frozen specification differs")
    digests = {}
    for name, (relative, frozen_digest) in B322_QUALIFICATION_FILES.items():
        data = (repo / relative).read_bytes()
        require(is_digest(frozen_digest) and sha256(data) == frozen_digest,
                f"B322 requires the pinned {name} qualification artifact")
        if not name.endswith("_review"):
            validate_native_qualification(name, strict_json(gzip.decompress(data)))
        digests[name] = frozen_digest
    return {"qualifications": digests}


def runtime_environment(config, attempt_dir, path, tmpdir):
    env = {
        "GOMAXPROCS": str(config["gomaxprocs"]),
        "GOMEMLIMIT": config["gomemlimit"],
        "GOGC": config["gogc"],
        "MOLLU_PIPELINE_MODE": config["mode"],
        "MOLLU_PIPELINE_REPORT": str(attempt_dir / "campaign.json"),
        "MOLLU_EXECUTION_UUID": attempt_dir.name,
        "MOLLU_EXECUTION_MANIFEST": str(attempt_dir / "expected.json"),
        "LC_ALL": "C",
        "PATH": path,
        "TMPDIR": tmpdir,
    }
    if "layout" in config:
        env["MOLLU_PIPELINE_LAYOUT"] = config["layout"]
    return env


def go_test_args(mode):
    if mode == CPU_SWITCH_CHAIN:
        return ["-test.run=^TestBatch346SwitchChain$", "-test.v", "-test.timeout=75s", "-test.count=1"]
    if mode in QUANTIZED_TESTS:
        return [f"-test.run=^{QUANTIZED_TESTS[mode]}$", *GO_TEST_ARGS[1:]]
    return GO_TEST_ARGS


def validate_reservation(reservation, host, start_wall_ns, end_wall_ns):
    require(reservation["schema"] == RESERVATION_SCHEMA, "missing versioned coordinator reservation")
    for field in ("reservation_id", "coordinator", "evidence"):
        require(isinstance(reservation[field], str) and bool(reservation[field].strip()),
                f"missing reservation {field}")
    require(reservation["host"] == host["name"], "reservation belongs to another host")
    require(isinstance(reservation["covered_work"], list)
            and COVERED_WORK <= set(reservation["covered_work"]), "reservation scope is incomplete")
    start, end = reservation["start_wall_ns"], reservation["end_wall_ns"]
    require(positive_int(start) and positive_int(end) and start < end, "invalid reservation interval")
    if "coordination_end_wall_ns" in reservation:
        hold_end = reservation["coordination_end_wall_ns"]
        require(positive_int(hold_end) and end <= hold_end, "reservation exceeds the acknowledged hold")
    require(start <= start_wall_ns <= end_wall_ns <= end, "reservation does not cover the execution interval")


def validate_prepared(prepared):
    require(prepared["schema"] == PREPARED_SCHEMA, "missing versioned executable receipt")
    require(is_digest(prepared["source_revision"], 40) and type(prepared["source_dirty"]) is bool
            and is_digest(prepared["source_tree_sha256"]), "invalid prepared source identity")
    binary = Path(prepared["executable"])
    workdir = Path(prepared["working_directory"])
    require(binary.is_absolute() and workdir.is_absolute() and is_digest(prepared["executable_sha256"]),
            "invalid prepared executable identity")
    options = []
    require(len(set(prepared) & set(COLD_OVERLAYS.values())) <= 1, "multiple cold classifier overlays in one prepared build")
    if "b253_overlay" in prepared:
        if __package__:
            from .b253_classifier_overlay import SOURCE, definition_bytes, payload
        else:
            from experiments.b253_classifier_overlay import SOURCE, definition_bytes, payload
        overlay = prepared["b253_overlay"]
        definition, replacement = Path(overlay["definition"]), Path(overlay["replacement"])
        require(definition.is_absolute() and replacement.is_absolute() and definition.parent == replacement.parent and
                overlay["definition_sha256"] == sha256(definition_bytes(workdir/SOURCE.name,replacement)) and
                overlay["replacement_sha256"] == sha256(payload()), "B253 prepared build overlay mismatch")
        options = ["-overlay",str(definition)]
    elif "b256_overlay" in prepared:
        if __package__:
            from .b256_cold_outer_overlay import definition_bytes, payloads
        else:
            from experiments.b256_cold_outer_overlay import definition_bytes, payloads
        overlay = prepared["b256_overlay"]
        definition, replacement, driver = (Path(overlay[name]) for name in ("definition", "replacement", "driver"))
        plan_source, driver_source = payloads()
        require(all(path.is_absolute() and path.parent == definition.parent for path in (definition, replacement, driver)) and
                overlay["definition_sha256"] == sha256(definition_bytes(workdir,replacement,driver)) and
                overlay["replacement_sha256"] == sha256(plan_source) and overlay["driver_sha256"] == sha256(driver_source),
                "B256 prepared build overlay mismatch")
        options = ["-overlay",str(definition)]
    require(prepared["command"] == ["go", "test", "-c", "-p=2", *options, "-o", str(binary), "."]
            and prepared["exit"] == 0 and prepared["go_version"].startswith("go version "),
            "invalid prepared build receipt")
    return binary, workdir


def validate_manifest(manifest):
    require(manifest["schema"] == MANIFEST_SCHEMA, "missing versioned launch manifest")
    run_id = manifest["run_uuid"]
    require(isinstance(run_id, str) and str(uuid.UUID(run_id, version=4)) == run_id, "invalid execution UUID")
    mode = manifest["configuration"]["mode"]
    config = configuration(mode)
    require(manifest["protocol"] == PROTOCOLS[mode] and manifest["configuration"] == config
            and manifest["configuration_sha256"] == digest_json(config), "configuration or protocol mismatch")
    prepared = manifest["prepared"]
    binary, workdir = validate_prepared(prepared)
    overlays = {COLD_OVERLAYS[mode]} if mode in COLD_OVERLAYS else set()
    require(set(prepared) & set(COLD_OVERLAYS.values()) == overlays, "classifier mode and compiled overlay differ")
    if overlays or mode in (DENSE_CLASSIFIER, RECENTERED_CLASSIFIER, LIVE_SQUARE_CLASSIFIER, N8192_LIVE_SQUARE_CLASSIFIER):
        require(not prepared["source_dirty"], "classifier confirmation requires the committed source revision")
    if mode in QUANTIZED_TESTS:
        require(workdir.name == "quantized" and binary.name == "quantized.test", "wrong quantized build")
    if mode == CPU_SWITCH_CHAIN:
        require(workdir.name == "ckks" and binary.name == "ckks.test" and not prepared["source_dirty"],
                "B346 requires the committed CKKS source and prepared binary")
    if mode == PAIRED_RMS:
        require(not prepared["source_dirty"] and prepared["paired_fixture_sha256"] == RMS_FIXTURE_SHA256,
                "B265 requires a clean prepared build and bound fixture")
    for field in ("qualification_sha256", "qualification_review_sha256"):
        require(prepared.get("b306_" + field) == config.get(field), "bound prepared qualification differs from campaign mode")
    require(prepared.get("qualifications") == config.get("qualifications"),
            "prepared qualification differs from the bound campaign")
    if mode in (LIVE_SQUARE_CLASSIFIER, N8192_LIVE_SQUARE_CLASSIFIER):
        require(all(is_digest(value) for value in config["qualifications"].values()),
                "native qualification or independent review is unpinned")
    require(manifest["prepared_sha256"] == digest_json(prepared), "prepared receipt mismatch")
    for field in ("source_revision", "source_tree_sha256", "source_dirty", "executable_sha256"):
        require(manifest[field] == prepared[field], f"manifest {field} differs from prepared receipt")
    require(manifest["command"] == [str(binary), *go_test_args(mode)]
            and manifest["working_directory"] == str(workdir),
            "manifest does not record the prepared binary command")
    env = manifest["environment"]
    attempt_dir = Path(env["MOLLU_EXECUTION_MANIFEST"]).parent
    require(attempt_dir.is_absolute() and attempt_dir.name == run_id and env["PATH"] and env["TMPDIR"]
            and env == runtime_environment(config, attempt_dir, env["PATH"], env["TMPDIR"]),
            "manifest launch environment mismatch")
    host = manifest["host"]
    for field in ("name", "system", "machine", "boot_identity", "clock"):
        require(isinstance(host[field], str) and bool(host[field]), f"missing host {field}")
    require(manifest["reservation_sha256"] == digest_json(manifest["reservation"]), "reservation receipt mismatch")
    return config


def clock_point(stamp, origin):
    mono, wall = stamp["monotonic_ns"], stamp["wall_ns"]
    require(positive_int(mono) and positive_int(wall), "missing or invalid clock sample")
    drift = abs((wall - origin["wall_ns"]) - (mono - origin["monotonic_ns"]))
    require(drift <= CLOCK_DRIFT_NS, "observer wall and monotonic clocks diverged")
    return mono


def valid_process(proc):
    return (isinstance(proc, dict) and positive_int(proc["pid"])
            and type(proc["ppid"]) is int and proc["ppid"] >= 0
            and type(proc["cpu_percent"]) in (int, float) and math.isfinite(proc["cpu_percent"])
            and proc["cpu_percent"] >= 0 and isinstance(proc["program"], str) and bool(proc["program"]))


def validate_observations(observer):
    origin = observer["clock_origin"]
    start = clock_point(origin, origin)
    launch = observer["launch"]
    require(positive_int(launch["pid"]) and positive_int(launch["parent_pid"])
            and launch["pid"] != launch["parent_pid"], "invalid Popen process identity")
    before = clock_point(launch["before"], origin)
    after = clock_point(launch["after"], origin)
    exit_at = clock_point(observer["exit"]["at"], origin)
    completion_at = clock_point(observer["completion"]["at"], origin)
    require(start <= before <= after < exit_at <= completion_at, "invalid launch or completion order")

    require(observer["sample_interval_ns"] == INTERVAL_NS and observer["maximum_gap_ns"] == MAX_GAP_NS,
            "observer sampling policy mismatch")
    samples = observer["samples"]
    require(isinstance(samples, list) and len(samples) >= 3 and observer["checks"] == len(samples),
            "missing or truncated observations")
    require(samples[0]["phase"] == "before_launch" and samples[-1]["phase"] == "after_exit",
            "observations do not cover launch and exit")
    previous_end = start
    previous_start = None
    maximum_gap = 0
    running_program = None
    interfering = 0
    for index, sample in enumerate(samples):
        require(sample["index"] == index and sample["parser_success"] is True
                and positive_int(sample["processes_seen"]), "malformed or failed process observation")
        t0 = clock_point(sample["start"], origin)
        t1 = clock_point(sample["end"], origin)
        require(previous_end <= t0 <= t1 and t1 - t0 <= MAX_GAP_NS, "invalid observation timestamp")
        if previous_start is not None:
            maximum_gap = max(maximum_gap, t1 - previous_start)
        phase, process = sample["phase"], sample["campaign_process"]
        if index == 0:
            require(t1 <= before and process is None, "preflight check does not precede Popen")
        elif index == len(samples) - 1:
            require(exit_at <= t0 and t1 <= completion_at and process is None, "missing terminal observation")
        else:
            require(phase == "running" and after <= t0 < exit_at, "observation is out of execution order")
            # A child can exit while ps is running. A missing witness is
            # allowed only in the final running snapshot that saw it exit.
            if process is None:
                require(index == len(samples) - 2 and sample["exit_observed"] is True and t1 <= exit_at,
                        "missing campaign process witness")
            else:
                require(valid_process(process) and process["pid"] == launch["pid"]
                        and process["ppid"] == launch["parent_pid"] and t1 <= exit_at,
                        "process witness differs from actual Popen identity")
                require(running_program is None or process["program"] == running_program,
                        "observed campaign process image changed")
                running_program = process["program"]

        competitors = sample["competing_processes"]
        require(isinstance(competitors, list) and all(valid_process(proc) for proc in competitors)
                and len({proc["pid"] for proc in competitors}) == len(competitors)
                and all(proc["pid"] != launch["pid"] for proc in competitors)
                and len(competitors) + int(process is not None) <= sample["processes_seen"],
                "malformed competing process observation")
        interfering += len(competitors)
        previous_start, previous_end = t0, t1

    require(maximum_gap <= MAX_GAP_NS and observer["observed_maximum_gap_ns"] == maximum_gap,
            "excessive or inconsistent sampling gaps")
    require(running_program is not None, "no live campaign process witness")
    return maximum_gap, interfering, exit_at - before


def validate_report(report, manifest, observer, manifest_sha256, config):
    exec_info = report["execution"]
    launch, exit_event = observer["launch"], observer["exit"]
    require(exec_info["run_uuid"] == manifest["run_uuid"]
            and exec_info["expected_manifest_sha256"] == manifest_sha256
            and exec_info["executable_sha256"] == manifest["executable_sha256"],
            "runner was not bound to this execution manifest or executable")
    require(exec_info["runner_pid"] == launch["pid"] and exec_info["runner_ppid"] == launch["parent_pid"],
            "runner PID or parent PID differs from the launched process")
    started, ended = exec_info["started_wall_ns"], exec_info["ended_wall_ns"]
    require(positive_int(started) and positive_int(ended)
            and launch["before"]["wall_ns"] <= started <= ended <= exit_event["at"]["wall_ns"],
            "runner timestamps are outside actual Popen interval")
    require(report["compiled_source_revision"] == manifest["source_revision"], "runner source revision mismatch")
    require(type(report["execution_complete"]) is bool and type(report["accepted"]) is bool
            and report["numerical_status"] in ("pass", "fail", "unknown"), "missing runner outcome")
    if config["mode"] == CPU_SWITCH_CHAIN:
        if __package__:
            from .replay_b346_cpu_switch_chain import validate_report as validate_switch_chain
        else:
            from experiments.replay_b346_cpu_switch_chain import validate_report as validate_switch_chain

        return validate_switch_chain(report, config, started, ended)
    if config["mode"] == PAIRED_RMS:
        from experiments.replay_b265_paired_transport import validate_report as validate_paired_rms

        return validate_paired_rms(report, config, started, ended)
    if config["mode"] == OUTER_COLD_CLASSIFIER:
        if __package__:
            from .replay_b256_outer_rlwe_cold import validate_report as validate_outer_cold_classifier
        else:
            from experiments.replay_b256_outer_rlwe_cold import validate_report as validate_outer_cold_classifier
        overlay = manifest["prepared"]["b256_overlay"]
        require(report["overlay_sha256"] == overlay["replacement_sha256"] and report["driver_sha256"] == overlay["driver_sha256"],
                "B256 runner overlays differ from prepared material")
        return validate_outer_cold_classifier(report, config, started, ended)
    if config["mode"] == COLD_CLASSIFIER:
        if __package__:
            from .replay_b253_cold_first_transaction import validate_report as validate_cold_classifier
        else:
            from experiments.replay_b253_cold_first_transaction import validate_report as validate_cold_classifier
        require(report["overlay_sha256"] == manifest["prepared"]["b253_overlay"]["replacement_sha256"],
                "B253 runner overlay differs from prepared material")
        return validate_cold_classifier(report, config, started, ended)
    if config["mode"] in (DENSE_CLASSIFIER, RECENTERED_CLASSIFIER):
        if __package__:
            from .replay_b304_dense_fresh_client import validate_report as validate_dense_classifier
        else:
            from experiments.replay_b304_dense_fresh_client import validate_report as validate_dense_classifier
        return validate_dense_classifier(report, config, started, ended)
    if config["mode"] == LIVE_SQUARE_CLASSIFIER:
        if __package__:
            from .replay_b313_live_square import validate_report as validate_live_square
        else:
            from experiments.replay_b313_live_square import validate_report as validate_live_square
        return validate_live_square(report, config, started, ended)
    if config["mode"] == N8192_LIVE_SQUARE_CLASSIFIER:
        if __package__:
            from .replay_b322_n8192_live_square import validate_report as validate_n8192_live_square
        else:
            from replay_b322_n8192_live_square import validate_report as validate_n8192_live_square
        return validate_n8192_live_square(report, config, started, ended)
    if config["mode"] in CLASSIFIER_TESTS:
        if __package__:
            from .replay_b239_classifier_transaction import validate_report as validate_classifier
        else:
            from replay_b239_classifier_transaction import validate_report as validate_classifier

        return validate_classifier(report, config, started, ended)
    for field, key in {
        "mode": "mode", "grouped_trace_layout": "layout", "log_n": "log_n", "log_slots": "log_slots",
        "required_independent_draws": "draws", "required_timed_inputs_per_draw": "timed_inputs",
        "gomaxprocs": "gomaxprocs", "gomemlimit": "gomemlimit",
    }.items():
        require(report[field] == config[key], f"runner configuration mismatch for {field}")
    blocks = report["key_blocks"]
    require(isinstance(blocks, list) and len(blocks) == config["draws"], "missing campaign block")
    count, previous_end = 0, started
    workers_per_block = {"confirmation": 2, "mixed-one-p": 3, "mixed-two-p": 3,
                         "cap-one-p": 4, "cap-one-p-balanced": 4}[config["mode"]]
    for i, block in enumerate(blocks):
        workers = block["workers_in_execution_order"]
        require(isinstance(workers, list) and len(workers) == workers_per_block,
                "missing campaign worker")
        if "arm_order" in config:
            order = config["arm_order"][i]
            require(block["independent_key_draw"] == i
                    and [worker["arm"] for worker in workers] == order
                    and [m["arm"] for m in block["manifests_in_execution_order"]] == order,
                    "balanced campaign arm order differs from the bound configuration")
        for worker in workers:
            require(positive_int(worker["pid"]) and worker["pid"] != launch["pid"], "invalid worker PID")
            samples = worker["samples"]
            require(isinstance(samples, list) and len(samples) == config["timed_inputs"], "missing timed input")
            for sample in samples:
                s = sample["execution"]
                a, b = s["started_wall_ns"], s["ended_wall_ns"]
                require(s["run_uuid"] == manifest["run_uuid"] and positive_int(a) and positive_int(b)
                        and previous_end <= a < b <= ended, "unbound or unordered sample timestamps")
                elapsed = sample["two_cycle_online_ns"]
                require(positive_int(elapsed) and abs((b - a) - elapsed) <= CLOCK_DRIFT_NS,
                        "sample wall interval disagrees with its measured duration")
                previous_end = b
                count += 1
    return count


def inspect_execution(observer_path, report_path):
    """Bind completed execution evidence and report independent eligibility decisions."""
    try:
        observer = strict_json(observer_path.read_bytes())
        require(observer["schema"] == VERIFIED_OBSERVER_SCHEMA, "legacy observer cannot qualify timings")
        manifest_bytes = (observer_path.parent / "expected.json").read_bytes()
        manifest = strict_json(manifest_bytes)
        config = validate_manifest(manifest)
        manifest_sha = sha256(manifest_bytes)
        require(observer["expected_manifest_sha256"] == manifest_sha
                and observer["run_uuid"] == manifest["run_uuid"] and observer["protocol"] == manifest["protocol"]
                and observer["host"] == manifest["host"], "observer does not match its launch manifest")
        require(observer["observer_error"] is None, "observer terminated abnormally")
        exit_code = observer["exit"]["code"]
        require(type(exit_code) is int, "missing wait status")
        end = observer["completion"]
        report_bytes = report_path.read_bytes()
        require(end["expected_manifest_sha256"] == manifest_sha
                and end["campaign_sha256"] == sha256(report_bytes)
                and end["stdout_sha256"] == file_sha256(observer_path.parent / "process.log")
                and end["observations_sha256"] == digest_json(observer["samples"])
                and end["executable_sha256_after"] == manifest["executable_sha256"],
                "completion artifact or executable hash mismatch")
        report = strict_json(report_bytes)
        count = validate_report(report, manifest, observer, manifest_sha, config)
        gap, interference, duration = validate_observations(observer)
        if config["mode"] in QUANTIZED_TESTS or config["mode"] == CPU_SWITCH_CHAIN:
            executable_name = Path(manifest["command"][0]).name
            require(all(sample["campaign_process"] is None or sample["campaign_process"]["program"] == executable_name
                        for sample in observer["samples"]), "observed quantized process differs from executable image")
        try:
            validate_reservation(manifest["reservation"], manifest["host"],
                                 observer["samples"][0]["start"]["wall_ns"], observer["exit"]["at"]["wall_ns"])
        except ValueError:
            reserved = "does_not_cover_execution"
        else:
            reserved = "covers_execution"
        complete = report["execution_complete"]
        numerical = report["numerical_status"]
        failure = None
        if not complete or numerical != "pass" or not report["accepted"]:
            failure = "complete accepted numerical execution required"
        elif exit_code != 0:
            failure = "campaign terminated abnormally"
        elif reserved != "covers_execution":
            failure = "reservation does not cover actual execution"
        elif interference:
            failure = "observed competing processes in timing window"
        return {
            "run_uuid": manifest["run_uuid"], "protocol": manifest["protocol"],
            "configuration_sha256": manifest["configuration_sha256"], "expected_manifest_sha256": manifest_sha,
            "campaign_sha256": end["campaign_sha256"], "executable_sha256": manifest["executable_sha256"],
            "source_revision": manifest["source_revision"], "source_tree_sha256": manifest["source_tree_sha256"],
            "source_dirty": manifest["source_dirty"], "campaign_pid": observer["launch"]["pid"],
            "samples_bound_to_execution": count, "observer_checks": observer["checks"],
            "launch_to_exit_ns": duration, "maximum_gap_ns": gap, "host": manifest["host"],
            "eligibility_failure": failure,
            "eligibility": {
                "execution_completeness": "complete" if complete else "incomplete",
                "numerical_and_metadata_correctness": numerical,
                "provenance_validation": "pass", "reservation": reserved,
                "observed_interference": "observed" if interference else "none_sampled",
                "timing_eligibility": "eligible" if failure is None else "ineligible",
            },
        }
    except (AttributeError, IndexError, KeyError, OSError, TypeError, OverflowError) as exc:
        raise ValueError(f"invalid or missing versioned execution evidence: {exc}") from exc


def audit_execution(observer_path, report_path):
    """Return eligible timing provenance and fail closed otherwise."""
    outcome = inspect_execution(observer_path, report_path)
    require(outcome["eligibility_failure"] is None, outcome["eligibility_failure"])
    return outcome
