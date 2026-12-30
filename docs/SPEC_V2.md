# Attention Scorer Spec v2: Fixed-Latency Pipelined Contract

Extends SPEC.md (v1). Function, interface pins, fixed-point widths, command
encoding, and the golden model's math are UNCHANGED. The single change: v1
pinned exact cycle timing (output the same cycle as the flat reference
implementation); v2 makes latency an explicit, declared part of the contract
so pipelined implementations can pass the gate.

## Latency contract

- The design declares a fixed latency with a header line, exactly:
  `// LATENCY: N` with N in 0..8. Line 2 of the .tlv file (after the
  `\m5_TLV_version` line).
- Output for the input accepted at cycle t appears at cycle t+N.
- Throughput is unchanged: one input accepted every cycle, no backpressure,
  no valid/ready handshake. (Fixed-function pipeline convention: a handshake
  is only warranted when backpressure exists; declaring N keeps the gate
  byte-exact.)
- After reset (and at the start of each reset-delimited vector segment), the
  first N outputs are pipeline warm-up and are unchecked.
- N is chosen freely by the implementer (including agents); the gate enforces
  the DECLARED value exactly. Declaring a wrong N fails the gate
  (scripts/compare_shifted.py rejects both over- and under-declared latency).

## Gate (scripts/check_v2.sh)

Identical stages to v1's check.sh with a latency-aware comparison:
byte-for-byte against the unmodified golden model, shifted by N within each
reset-delimited segment, both seeded vector sets plus corner vectors, then
latch check and synth cell count. The last N data lines of each segment are
unobservable by construction; with N <= 8 and thousands of cycles per set,
coverage loss is negligible.

Verified properties of the gate itself (see repo history):
- v1 flat design with `// LATENCY: 0` passes unchanged (regression).
- A synthetic dut shifted by 2 passes at N=2, fails at N=1.
- Any corrupted output line is caught.

## Retiming verification discipline

For agent-driven pipelining, each accepted revision must pass the simulation
gate. Additionally, timing-preserving refactors between revisions may be
FEV-checked (sby prove, sat strategy disabled); latency-CHANGING steps cannot
be sequentially equivalent by definition and rely on the simulation gate,
optionally strengthened by a bounded shifted miter (delay the flat reference's
outputs by N registers and prove no divergence for the first K cycles after
reset).

## Success metric

Report both fmax and cell count. Target: fmax above the v1 66 MHz with area
fitting the 1x1 tile budget. Neither metric alone decides; a result is a
(fmax, cells, N) triple.

Correction, Dec 2026: the "Number of cells" that check.sh and check_v2.sh print
is not a cell count. It is the sum of every number in the Yosys report (wires,
wire bits, ports and cells). It gives 994 for the v1 design, which has 1,075
standard cells after synthesis.
