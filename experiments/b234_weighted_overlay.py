"""Prepare the B233 donor hook and a hash-pinned B228 key-issuance wrapper."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.b233_donor_overlay import DONOR, payload as b233_payload
from experiments.execution_provenance import require


CARRY = DONOR.with_name("stories_b228_fused_projection_test.go")
CARRY_SHA = "43535ccff962ba6f5e310ca0b24f80f08c9cf9cc8d85f9f3e875f0cf012c1dc4"
START = "\tissuer := rgsw.NewEncryptor(lo, d.LowSK)\n"
END = "\text := rgsw.NewEvaluator(lo, nil)\n"


def donor_payload():
    source = b233_payload()
    for before, after in (
        (b'\t\tt.Fatal("B223 inherited physical monomial did not survive")',
         b'\t\tif !b234DeferLegacyCarrierMiss(t, note.CarrierErr) {\n'
         b'\t\t\tt.Fatal("B223 inherited physical monomial did not survive")\n\t\t}'),
        (b'\tout.Gain = b220Readout(out.High, state, out.Lane.Chart, 0)\n'
         b'\tnote.CPU[2] = mvbCPU(t) - start\n'
         b'\tb214Metadata(t, out.Gain, out.High, 1, 1)',
         b'\tif !b234SkipLegacyChart(t) {\n'
         b'\t\tout.Gain = b220Readout(out.High, state, out.Lane.Chart, 0)\n'
         b'\t\tnote.CPU[2] = mvbCPU(t) - start\n'
         b'\t\tb214Metadata(t, out.Gain, out.High, 1, 1)\n\t}'),
        (b'\tnote.Gain = terminalAttentionWireRecord(t, "actual_chart_qp", out.Gain)',
         b'\tif out.Gain != nil {\n'
         b'\t\tnote.Gain = terminalAttentionWireRecord(t, "actual_chart_qp", out.Gain)\n\t}'),
    ):
        require(source.count(before) == 1, "pinned legacy carrier guard seam changed")
        source = source.replace(before, after)
    return source


def carry_payload():
    data = CARRY.read_bytes()
    source = data.decode()
    require(sha256(data).hexdigest() == CARRY_SHA and source.count(START) == source.count(END) == 1,
            "pinned B228 key issuance seam changed")
    prefix, _, rest = source.partition(START)
    body, _, suffix = rest.partition(END)
    keys = "\tvar keys [b214N][2]*rgsw.Ciphertext\n"
    trace = "\ttraceKeys := rlwe.NewKeyGenerator(lo).GenGaloisKeysNew(gal, d.LowSK)\n"
    require(body.count(keys) == body.count(trace) == 1, "pinned B228 key receiver declarations changed")
    issuance = START + body.replace(keys, "").replace(trace, trace.replace(":=", "="))
    wrapped = (keys + "\tvar traceKeys []*rlwe.GaloisKey\n"
               "\tif bank, traceKeysShared, ok := b234BorrowCarry(t, d, note); ok {\n"
               "\t\tkeys, traceKeys = bank, traceKeysShared\n"
               "\t} else {\n"
               + "".join("\t"+line for line in issuance.splitlines(keepends=True))
               + "\t\tb234RememberCarry(t, d, note, keys, traceKeys)\n\t}\n")
    source = prefix + wrapped + END + suffix
    lift = ('\t\targs := b223LiftStage(t, fmt.Sprintf("rotated_strand_%d", lane), lo, dec, '
            'encrypted, wanted, &note.Strands[lane])\n')
    require(source.count(lift) == 1, "pinned verified carry-strand receipt seam changed")
    source = source.replace(lift, lift + "\t\tb234RecordCarryStrand(t, lane, args)\n")
    for old, new in (
        ("\tnote.GainArguments = gArgs\n", "\tnote.GainArguments = gArgs\n\tb234RequireCheckedGain(t, note)\n"),
        ("\tstart = mvbCPU(t)\n\tafter, err := ev.RelinearizeNew(before)\n",
         "\tvar args []big.Int\n"
         "\tif b234EarlyWeightedGate(t) {\n"
         "\t\tb214Metadata(t, before, lo, 0, 2)\n"
         "\t\targs = b228Product(gArgs, vArgs)\n"
         "\t\tnote.Before = b228CheckProduct(t, d, before, args, expected, note.Name+\"_before\")\n"
         "\t\tb234RequireCheckedBefore(t, note)\n"
         "\t}\n"
         "\tstart = mvbCPU(t)\n\tafter, err := ev.RelinearizeNew(before)\n"),
        ('\targs := b228Product(gArgs, vArgs)\n'
         '\tnote.Before = b228CheckProduct(t, d, before, args, expected, note.Name+"_before")\n',
         '\tif args == nil {\n'
         '\t\targs = b228Product(gArgs, vArgs)\n'
         '\t\tnote.Before = b228CheckProduct(t, d, before, args, expected, note.Name+"_before")\n'
         '\t}\n'),
    ):
        require(source.count(old) == 1, "pinned B228 ordered release gate seam changed")
        source = source.replace(old, new)
    return source.encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    replacements = {}
    for source, name, data in ((DONOR, "donor-overlay.go", donor_payload()), (CARRY, "carry-overlay.go", carry_payload())):
        target = out / name
        with target.open("xb") as stream:
            stream.write(data)
        replacements[str(source)] = str(target)
    with (out / "overlay.json").open("x") as stream:
        json.dump({"Replace": replacements}, stream)
        stream.write("\n")


if __name__ == "__main__":
    main()
