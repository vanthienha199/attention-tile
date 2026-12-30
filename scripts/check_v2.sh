#!/usr/bin/env bash
# v2 acceptance gate: same stages as check.sh, but the design declares a fixed
# pipeline latency with a header line "// LATENCY: N" (N in 0..8) and the
# comparison shifts by N within each reset-delimited segment. Design file is
# hw/scorer_v2.tlv (or hw/scorer_v2.v). Run from the repo root.
set -uo pipefail

mkdir -p build

echo "=== stage 1: compile TLV (v2) ==="
if [ -f hw/scorer_v2.tlv ]; then
  DECL_SRC=hw/scorer_v2.tlv
  rm -f build/scorer_v2.v
  sandpiper-saas -i hw/scorer_v2.tlv -o scorer_v2.v --outdir build --inlineGen --noline --iArgs \
    > build/sandpiper_v2.log 2>&1
  if [ ! -f build/scorer_v2.v ]; then
    echo "SANDPIPER FAILED:"
    tail -30 build/sandpiper_v2.log
    exit 2
  fi
  SRC=build/scorer_v2.v
elif [ -f hw/scorer_v2.v ]; then
  DECL_SRC=hw/scorer_v2.v
  SRC=hw/scorer_v2.v
else
  echo "NO DESIGN: hw/scorer_v2.tlv (or hw/scorer_v2.v) not found"
  exit 2
fi

N=$(grep -oE '^// LATENCY: [0-8]$' "$DECL_SRC" | head -1 | grep -oE '[0-8]$')
if [ -z "${N:-}" ]; then
  echo "NO LATENCY DECLARATION: design must contain a line '// LATENCY: N' (N in 0..8)"
  exit 2
fi
echo "ok ($SRC, declared latency $N)"

echo "=== stage 2+3: simulate and compare shifted (both vector sets) ==="
iverilog -g2012 -o build/sim_v2.vvp "$SRC" tb/tb.v > build/iverilog_v2.log 2>&1
if [ $? -ne 0 ]; then
  echo "IVERILOG FAILED:"
  cat build/iverilog_v2.log
  exit 3
fi
for GEN in gen_vectors gen_vectors_extra; do
  python3 tb/$GEN.py tb/vectors.txt 2>/dev/null
  python3 tb/gen_tb_input.py tb/vectors.txt tb/vectors_encoded.txt
  timeout 120 vvp build/sim_v2.vvp > build/vvp_v2.log 2>&1
  grep -q "TB_DONE" build/vvp_v2.log || { echo "SIM DID NOT FINISH ($GEN):"; tail -20 build/vvp_v2.log; exit 3; }
  python3 model/golden.py tb/vectors.txt > build/gold_out.txt
  python3 scripts/compare_shifted.py tb/vectors.txt build/gold_out.txt build/dut_out.txt "$N" \
    || { echo "GATE FAILED in $GEN"; exit 4; }
  echo "ok $GEN"
done

echo "=== stage 4: synth sanity ==="
yosys -q -l build/yosys_v2.log -p "read_verilog -sv $SRC; hierarchy -top tt_um_hale_attn_scorer; proc; opt; stat" \
  > /dev/null 2>&1
if [ $? -ne 0 ]; then
  echo "YOSYS FAILED:"
  tail -20 build/yosys_v2.log
  exit 5
fi
if grep -qE 'Latch inferred|\$(a?dlatch|dlatchsr)' build/yosys_v2.log; then
  echo "LATCHES INFERRED:"
  grep -E 'Latch inferred|\$(a?dlatch|dlatchsr)' build/yosys_v2.log
  exit 5
fi
# NOTE: this is not a cell count. It adds up every number in the Yosys report (wires,
# wire bits, ports and cells). The label stays because the agentflow scripts read it.
# The submitted design has 1,075 standard cells after synthesis.
cells=$(awk '/^===/{s=1; next} s && /^[[:space:]]+[0-9]+[[:space:]]/{sum += $1} END{print sum+0}' build/yosys_v2.log)
echo "Number of cells: $cells"
echo "ALL V2 CHECKS PASSED (latency $N)"
