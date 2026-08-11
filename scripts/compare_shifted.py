"""Latency-aware comparator for the v2 (pipelined) gate.

Usage: compare_shifted.py <vectors.txt> <gold_out> <dut_out> <N>

Stimulus RESET lines produce a literal "00" marker in both output files and
split the stream into segments. Within each segment, a fixed-latency-N DUT's
line i corresponds to the golden line i-N; the first N DUT lines of a segment
are pipeline warm-up and are not checked. Reset marker lines must be "00" on
both sides. Exit 0 on match, 1 on mismatch (first 10 diffs printed).
"""
import sys

vec_path, gold_path, dut_path, n_s = sys.argv[1:5]
N = int(n_s)

kinds = []
for line in open(vec_path):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    kinds.append("R" if line == "RESET" else "D")

gold = [l.strip() for l in open(gold_path)]
dut = [l.strip() for l in open(dut_path)]
if not (len(kinds) == len(gold) == len(dut)):
    print(f"LENGTH MISMATCH: stim={len(kinds)} gold={len(gold)} dut={len(dut)}")
    sys.exit(1)

mismatches = []
checked = 0
seg = 0
for i, k in enumerate(kinds):
    if k == "R":
        seg = 0
        if gold[i] != "00" or dut[i] != "00":
            mismatches.append((i + 1, gold[i], dut[i], "reset-marker"))
        continue
    if seg >= N:
        gold_idx = i - N
        if kinds[gold_idx] == "R":
            # Shift would reach across a reset marker; skip (warm-up already
            # covers this only when N <= segment gap, guarded by N <= 8).
            seg += 1
            continue
        checked += 1
        if dut[i] != gold[gold_idx]:
            mismatches.append((i + 1, gold[gold_idx], dut[i], f"shift{N}"))
    seg += 1

if mismatches:
    print(f"MISMATCH: {len(mismatches)} of {checked} checked lines differ. First 10:")
    for ln, g, d, w in mismatches[:10]:
        print(f"  line {ln}: gold={g} dut={d} ({w})")
    sys.exit(1)
print(f"ok latency={N}: {checked} checked lines match")
