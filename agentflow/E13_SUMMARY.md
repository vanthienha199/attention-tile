# E13: Agent-driven pipelining under spec v2 — honest null result

Five rounds, ~$1.20 total, zero champions. Baseline flat design remains:
depth 121 (yosys ltp), latency 0, 1,075 standard cells after synthesis.

Correction, Dec 2026: this page used to say "994 cells". That figure was wrong.
It is the sum of every number in the Yosys report (wires, wire bits, ports and
cells), not a cell count. The runs below used that same sum as their cell limit.

Round history:
- R1 (no hint, deepseek+claude): deepseek 4/4 reasoning-exhaustion; claude
  attempts broke the loop-carried recurrence (running max reads its own
  previous value); one no-op "pass".
- R2 (structure hint: keep recurrence single-stage, pipeline score tree,
  lockstep controls): best attempt of the whole experiment, 19/3407 lines
  wrong, all clustered after RESET (stale in-flight score poisoned the max).
  Artifact lost to a tooling mistake (rounds shared an output dir; fixed).
- R3 (reset lesson added): agents overcorrected, gated everything, broke most
  outputs.
- R4 (three lessons consolidated): agents played safe, returned the flat
  design unchanged.
- R5 (canonical ?$valid idiom from the FPGA Multiplier example, per the
  language author): agents restructured too much; 2100+/3400 mismatches at
  every shift.

Interpretation: the fixed-latency contract (spec v2) is sound and validated
(flat design passes at N=0; synthetic shifted DUTs pass/fail correctly), but
current agents, even with a curriculum of verified hints and the canonical
language idiom, cannot execute retiming around a loop-carried recurrence on
this design. Together with e12 (the v1 spec forbids pipelining by
construction), this is a two-layer null: the obstacle moved from the spec to
the agents, and remained.

What would likely move it: a human-written pipelined reference (idiom-correct)
to quote verbatim in the hint, or interactive agent debugging with waveform
feedback instead of single-shot file generation.
