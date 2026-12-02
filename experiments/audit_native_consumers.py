"""Run the untimed native gadget-use audit with a temporary Go overlay."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
CKKS = ROOT / "experiments/ckks"
LATTIGO = "github.com/tuneinsight/lattigo/v6"
PIN = "v6.2.0"


def insert(source, anchor, addition, *, after=False):
    if source.count(anchor) != 1:
        raise ValueError(f"expected one audit anchor: {anchor!r}")
    return source.replace(anchor, anchor + addition if after else addition + anchor)


def gadgets(source):
    for function, prefix in (("GadgetProduct", "cx ring.Poly"),
                             ("GadgetProductLazy", "cx ring.Poly"),
                             ("GadgetProductHoistedLazy", "BuffQPDecompQP []ringqp.Poly")):
        declaration = (
            f"func (eval Evaluator) {function}(levelQ int, {prefix}, "
            "gadgetCt *GadgetCiphertext, "
            + ("ct *Ciphertext) {\n" if function == "GadgetProduct" else
               "ctQP *Element[ringqp.Poly]) (err error) {\n")
        )
        source = insert(source, declaration,
                        f'\tif MolluGadgetAudit != nil {{ MolluGadgetAudit("{function}", levelQ, gadgetCt) }}\n',
                        after=True)
    return source + "\nvar MolluGadgetAudit func(string, int, *GadgetCiphertext)\n"


def dft(source):
    source = insert(source, "\t\t\tif matrixIdx == 0 {\n", """\
\t\t\tif MolluDFTAudit != nil {
\t\t\t\toperand := ctIn
\t\t\t\tif matrixIdx != 0 { operand = opOut }
\t\t\t\tMolluDFTAudit(fmt.Sprintf("factor_%d", matrixIdx), true, operand)
\t\t\t}
""")
    source = insert(source, "\t\t\tmatrixIdx += 1\n",
                    '\t\t\tif MolluDFTAudit != nil { MolluDFTAudit(fmt.Sprintf("factor_%d", matrixIdx), false, opOut) }\n')
    source = insert(source, "\t\tif err = eval.Conjugate(zV, ctReal); err != nil {\n",
                    '\t\tif MolluDFTAudit != nil { MolluDFTAudit("conjugate", true, zV) }\n')
    source = insert(source, "\t\t// Imag part\n",
                    '\t\tif MolluDFTAudit != nil { MolluDFTAudit("conjugate", false, ctReal) }\n')
    source = insert(source, "\t\t\tif err = eval.Rotate(tmp, 1<<ctIn.LogDimensions.Cols, tmp); err != nil {\n",
                    '\t\t\tif MolluDFTAudit != nil { MolluDFTAudit("repack", true, tmp) }\n')
    source = insert(source, "\t\t\tif err = eval.Add(ctReal, tmp, ctReal); err != nil {\n",
                    '\t\t\tif MolluDFTAudit != nil { MolluDFTAudit("repack", false, tmp) }\n')
    return source + "\nvar MolluDFTAudit func(string, bool, *rlwe.Ciphertext)\n"


def pipeline(source):
    stages = [
        ("scale_down", "\tscaled, _, err := p.suffix.scaleDown(in)\n", "\tscaled = must(t, scaled, err)\n", "in", "scaled"),
        ("dense_to_sparse", "\tif err = p.suffix.eval.ApplyEvaluationKey(scaled, p.low, scaled); err != nil {\n",
         '\tlow := pipelineStage{"dense_to_sparse", time.Since(start).Nanoseconds()}\n', "scaled", "scaled"),
        ("aggregate_return", "\traised, err := p.kernel.run(scaled, []sparseReturnRow{p.aggregate})\n",
         "\traised = must(t, raised, err)\n", "scaled", "raised"),
        ("trace", "\tif p.trace == nil {\n", '\tstages[4] = pipelineStage{"trace", time.Since(start).Nanoseconds()}\n', "raised", "raised"),
        ("coeffs_to_slots", "\tre, im, err := p.suffix.coeffsToSlots(raised)\n",
         '\tstages[0] = pipelineStage{"coeffs_to_slots", time.Since(start).Nanoseconds()}\n', "raised", "re"),
        ("eval_mod", "\tre, err = p.suffix.evalMod(re)\n",
         '\tstages[1] = pipelineStage{"eval_mod", time.Since(start).Nanoseconds()}\n', "re", "re"),
        ("slots_to_coeffs", "\trefreshed, err := p.suffix.slotsToCoeffs(re, nil)\n", "\trefreshed = must(t, refreshed, err)\n", "re", "refreshed"),
        ("application", "\tprojected, err := p.suffix.project(refreshed)\n", "\tprojected = must(t, projected, err)\n", "refreshed", "projected"),
    ]
    for name, before, after, inp, out in stages:
        source = insert(source, before, f'\tmolluAuditStage("{name}", true, {inp})\n')
        source = insert(source, after, f'\tmolluAuditStage("{name}", false, {out})\n', after=True)
    source = insert(source, "\traised, err := p.kernel.run(scaled, []sparseReturnRow{p.aggregate})\n",
                    '\tmolluAuditCustom("aggregate_return", 0, p.kernel.params.MaxLevel(), p.kernel.params.MaxLevelP())\n')
    return source


def exact_trace(source):
    return insert(source, "\t\tp.exact.apply(ct, p.switched, exactTraceMode)\n",
                  '\t\tmolluAuditCustom("trace", p.gals[step], ct.Level(), p.params.MaxLevelP())\n')


def run(output, full):
    module = json.loads(subprocess.check_output(["go", "list", "-m", "-json", LATTIGO], cwd=CKKS))
    if module["Version"] != PIN or "Replace" in module:
        raise RuntimeError(f"expected unmodified pinned dependency {LATTIGO} {PIN}")
    source = Path(module["Dir"])
    patches = {
        source / "core/rlwe/evaluator_gadget_product.go": gadgets,
        source / "circuits/ckks/dft/dft.go": dft,
        CKKS / "minimal_pipeline_test.go": pipeline,
        CKKS / "controlled_trace_test.go": exact_trace,
    }
    with TemporaryDirectory(prefix="mollu-consumer-audit-") as directory:
        tmp = Path(directory)
        # Go forbids overlays inside its module cache. Use the pinned module
        # bytes in a disposable local module and leave the shared cache intact.
        local_module = tmp / "lattigo"
        shutil.copytree(source, local_module)
        modfile = tmp / "audit.mod"
        modfile.write_text((CKKS / "go.mod").read_text() + f'\nreplace {LATTIGO} => "{local_module}"\n')
        shutil.copyfile(CKKS / "go.sum", tmp / "audit.sum")
        replace = {}
        hashes = {}
        for original, patch in patches.items():
            raw = original.read_bytes()
            changed = tmp / original.name
            changed.write_text(patch(raw.decode()), encoding="utf8")
            target = local_module / original.relative_to(source) if original.is_relative_to(source) else original
            replace[str(target)] = str(changed)
            name = (str(original.relative_to(ROOT)) if original.is_relative_to(ROOT)
                    else f"{LATTIGO}@{PIN}/{original.relative_to(source)}")
            hashes[name] = {"original": hashlib.sha256(raw).hexdigest(),
                            "overlay": hashlib.sha256(changed.read_bytes()).hexdigest()}
        overlay = tmp / "overlay.json"
        overlay.write_text(json.dumps({"Replace": replace}), encoding="utf8")
        output = output.resolve()
        if output.exists():
            raise FileExistsError(output)
        env = {**os.environ, "GOMAXPROCS": "2", "GOMEMLIMIT": "6800MiB", "GOGC": "100",
               "MOLLU_CONSUMER_AUDIT_REPORT": str(tmp / "audit.json")}
        if full:
            env["MOLLU_CONSUMER_AUDIT_FULL"] = "1"
        else:
            env.pop("MOLLU_CONSUMER_AUDIT_FULL", None)
        subprocess.run(["go", "test", "-p=2", "-count=1", "-timeout=6m", "-v", "-modfile", str(modfile),
                        "-overlay", str(overlay), "-tags", "mollu_consumer_audit",
                        "-run", "^TestNativeConsumerAccessAudit$", "."], cwd=CKKS, env=env, check=True)
        data = json.loads((tmp / "audit.json").read_text())
        data["overlay_source_hashes"] = hashes
        data["baseline_revision"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        with output.open("x", encoding="utf8") as report:
            report.write(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="N=32768, otherwise N=256")
    parser.add_argument("output", type=Path, help="new JSON receipt file")
    options = parser.parse_args()
    run(options.output, options.full)
