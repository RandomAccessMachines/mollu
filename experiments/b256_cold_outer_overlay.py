"""Bind the B256 arms to the exact B253 driver and B255 sparse constructor."""

from hashlib import sha256
import json
from pathlib import Path

from .b253_classifier_overlay import SOURCE, payload as plan_payload


DRIVER = SOURCE.parent/"two_stage_b253_cold_first_transaction_test.go"
DRIVER_SHA256 = "6a246bb944c667c5db3e51612447dc54157fb79383f82656bb4bd53e7ac4d22f"
B255 = SOURCE.parent/"two_stage_b255_sparse_outer_rlwe_test.go"
B255_SHA256 = "0947ddbec002557ab335381a13b8e12ff7cd8f91ef2802e2334da8f0aee826d9"


def replace(body, old, new):
    if body.count(old) != 1:
        raise ValueError(f"B256 adapter seam changed: {old!r}")
    return body.replace(old,new)


def payloads():
    driver = DRIVER.read_bytes()
    if sha256(driver).hexdigest() != DRIVER_SHA256 or sha256(B255.read_bytes()).hexdigest() != B255_SHA256:
        raise ValueError("B253 campaign driver or B255 constructor differs from the reviewed source")
    anchor = b"func b242PrepareCodec(t *testing.T, profile columnProfile, logN int) b242CodecLayout {\n\tt.Helper()\n"
    plan = replace(plan_payload(),anchor,anchor +
                   b"\tif b255LeanOuter && profile.exact && profile.sparse {\n\t\treturn b255PrepareSparseCodec(t, profile, logN)\n\t}\n")
    changes = (
        (b'"classifier-cold-plan"', b'"classifier-cold-outer-rlwe"'),
        (b'"mollu/batch-253/classifier-cold-plan/v1"', b'"mollu/batch-256/classifier-cold-outer-rlwe/v1"'),
        (b"TestBatch253ColdPlanFirstTransaction", b"TestBatch256ColdOuterFirstTransaction"),
        (b"\tb253PublicClock, b251NarrowReply = clock, arm == 'C'\n\tw := b242PrepareWorker(t, model, profile)\n"
         b"\tb253PublicClock, b251NarrowReply = nil, false\n",
         b"\touterBefore := b255OuterCount\n\tb253PublicClock, b251NarrowReply, b255LeanOuter = clock, arm != 'A', arm == 'C'\n"
         b"\tw := b242PrepareWorker(t, model, profile)\n\tb253PublicClock, b251NarrowReply, b255LeanOuter = nil, false, false\n"
         b"\touterCount := b255OuterCount - outerBefore\n"),
        (b"\tif arm == 'C' {", b"\tif arm != 'A' {"),
        (b"shared == (arm == 'C')", b"shared == (arm != 'A') && ((arm == 'C' && outerCount == 1) || (arm != 'C' && outerCount == 0))"),
        (b'"stage_boundaries": clock.count,', b'"stage_boundaries": clock.count, "outer_rlwe_constructor_count": outerCount,'),
        (b'source, overlaySHA, manifestSHA := "", "", ""', b'source, overlaySHA, driverSHA, manifestSHA := "", "", "", ""'),
        (b'ReplacementSHA256 string `json:"replacement_sha256"`',
         b'ReplacementSHA256 string `json:"replacement_sha256"`\n\t\t\t\t\tDriverSHA256 string `json:"driver_sha256"`'),
        (b'`json:"b253_overlay"`', b'`json:"b256_overlay"`'),
        (b'Joint string   `json:"joint_basis_sha256"`',
         b'Joint string   `json:"joint_basis_sha256"`\n\t\t\t\tOuter string `json:"outer_specialization"`'),
        (b'!slices.Equal(launch.Configuration.Order, orders) {',
         b'!slices.Equal(launch.Configuration.Order, orders) || launch.Configuration.Outer != "C" {'),
        (b'source, overlaySHA, manifestSHA = launch.SourceRevision, launch.Prepared.Overlay.ReplacementSHA256, fmt.Sprintf("%x", sha256.Sum256(data))',
         b'source, overlaySHA, driverSHA, manifestSHA = launch.SourceRevision, launch.Prepared.Overlay.ReplacementSHA256, '
         b'launch.Prepared.Overlay.DriverSHA256, fmt.Sprintf("%x", sha256.Sum256(data))'),
        (b'overlaySHA = complexPanelFileHash(t, os.Getenv("MOLLU_B253_OVERLAY_SOURCE"))',
         b'overlaySHA = complexPanelFileHash(t, os.Getenv("MOLLU_B253_OVERLAY_SOURCE"))\n'
         b'\t\tdriverSHA = complexPanelFileHash(t, os.Getenv("MOLLU_B256_OVERLAY_DRIVER"))'),
        (b'len(overlaySHA) != 64', b'len(overlaySHA) != 64 || len(driverSHA) != 64'),
        (b't.Cleanup(func() { b253CachedJoint, b253PublicClock, b251NarrowReply = nil, nil, false })',
         b't.Cleanup(func() { b253CachedJoint, b253PublicClock, b251NarrowReply, b255LeanOuter, b255OuterCount = nil, nil, false, false, 0 })'),
        (b'"overlay_sha256": overlaySHA,', b'"overlay_sha256": overlaySHA, "driver_sha256": driverSHA,'),
    )
    for old,new in changes:
        driver = replace(driver,old,new)
    return plan, driver.replace(b"MOLLU_B253_",b"MOLLU_B256_").replace(b"B253 ",b"B256 ")


def definition_bytes(workdir, replacement, driver):
    return (json.dumps({"Replace":{str(workdir/SOURCE.name):str(replacement),str(workdir/DRIVER.name):str(driver)}},indent=2)+"\n").encode()


def generate(output, workdir):
    output.mkdir(parents=True,exist_ok=False)
    for old in (SOURCE,DRIVER,B255):
        if (workdir/old.name).read_bytes() != old.read_bytes():
            raise ValueError("B256 working-directory source differs from pinned source")
    replacement, driver, descriptor = output/"plan.go", output/"driver.go", output/"overlay.json"
    plan_bytes, driver_bytes = payloads()
    files = {"replacement":(replacement,plan_bytes), "driver":(driver,driver_bytes),
             "definition":(descriptor,definition_bytes(workdir,replacement,driver))}
    result = {}
    for label,(path,data) in files.items():
        path.write_bytes(data)
        result[label], result[label+"_sha256"] = str(path), sha256(data).hexdigest()
    return result
