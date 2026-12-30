# attention-tile

This is the design study behind a small chip: AI models wrote the design, and a plain program, not a model, decided whether each attempt was correct.

![3D render of the Attention Scorer layout](assets/hero.jpg)

*A 3D render of the submitted layout, coloured by layer, with the oxide hidden. The colours are chosen for the picture. They are not the colours of a real chip.*

**Status:** the design was submitted to the [Tiny Tapeout SKY 26d](https://tinytapeout.com/chips/ttsky26d/tt_um_hale_attn_scorer) shuttle on Nov 10 2026 and merged on Nov 12. The run closed on Nov 30. Chips are expected in May 2027. I did not order a board, so no chip will come to me.

## The story

AI models wrote the TL-Verilog design. The checks said it was correct, and it was wrong.

The chip must ignore every key after the 64th. The [first version that passed](agentflow/design_v1_64key_bug.tlv) also scored a 65th key. My [first test set](tb/gen_vectors.py) could not show this, because its late keys could never win. A [second test set](tb/gen_vectors_extra.py) sent a 65th key that would win, and it caught the bug (section 3 of that file).

A Verilog [reference](model/ref_scorer.v) passed both sets, so the fault was in the design and not in the test. The models then repaired the design until it passed both sets.

## What the chip does

It stores one list of 8 signed 8-bit numbers (the query). It takes in up to 64 other lists (the keys), one byte per clock, and scores each one with a dot product. It reports the index and the score of the best key. Language models do this kind of scoring in their attention step. This chip does only that small part.

## How the loop works

1. [`docs/SPEC.md`](docs/SPEC.md) describes the behaviour in words. [`model/golden.py`](model/golden.py) is a Python model of the exact behaviour, cycle by cycle.
2. [`agentflow/e10_genesis.py`](agentflow/e10_genesis.py) asks a model for a complete TL-Verilog file. DeepSeek goes first, and Claude takes over when it gets stuck.
3. [`scripts/check.sh`](scripts/check.sh) is the judge. It compiles the file with SandPiper, compares every output byte with the Python model on both test sets, and checks that synthesis finds no latches.
4. When an attempt fails, the model gets the error and its own previous file back, and tries again.

The attempts, with the failed ones, are in [`agentflow/`](agentflow). The model cost up to the repaired design was about 63 cents. A later run to make the design smaller cost 24 cents more.

## What was checked, and how

- **Simulation.** The submitted design matches the Python model on all 7,968 cycles of both test sets (3,410 + 4,558). The Tiny Tapeout build runs the same cycles on the gate-level netlist.
- **The bug can be reproduced.** A rerun on Dec 29 2026 gave 0 mismatches for the first version on set one and 109 on set two.
- **Short formal proof.** For any input, the submitted design and the Verilog reference give the same outputs for the first 15 cycles after reset. See [`formal/README.md`](formal/README.md).

## What was not done, and what went wrong

- The chip is not a transformer, a language model or an accelerator. There is no softmax and no weighted sum.
- It has been tested in simulation only. The chips are not made yet, and it was never run on an FPGA.
- There is no measured speed or power. The declared clock, 40 MHz, is a target from timing analysis.
- The formal proof does not cover all time. An attempt at a full proof did not finish. Loading a query and one key already takes 16 cycles, which is longer than the 15 cycles the proof covers.
- The latch check could not fail until Jul 24 2026, because its log file was always empty. I fixed it and checked the design again. It has no latches.
- The "Number of cells" that `check.sh` prints is not a cell count. It adds up every number in the Yosys report. Older notes and commit messages here use those figures (994 and 1054). The submitted design has 1,075 standard cells after synthesis, 126 of them flip-flops.
- Two later tries to make the models pipeline the design failed. The second one is described in [`agentflow/E13_SUMMARY.md`](agentflow/E13_SUMMARY.md).

## Run it again

You need Python 3, Icarus Verilog, Yosys, the `timeout` command and the [SandPiper client](https://gitlab.com/rweda/sandpiper-saas) (`sandpiper-saas`). From the root of the repository:

```sh
bash scripts/check.sh
```

To see the bug, put the first version in place and run the same check. The first set passes and the second one fails. The last line restores the repaired design.

```sh
cp agentflow/design_v1_64key_bug.tlv hw/scorer.tlv
bash scripts/check.sh
git checkout hw/scorer.tlv
```

## The other repository

This repository holds the study: the spec, the checker, the attempts and the first version that was wrong. [tt-attn-scorer](https://github.com/vanthienha199/tt-attn-scorer) holds the design that was submitted, with its tests and its layout build.

## Credits

- [TL-Verilog](https://www.redwoodeda.com/tl-verilog) is the design language. [SandPiper](https://gitlab.com/rweda/sandpiper-saas), from Redwood EDA, turns it into Verilog. [Makerchip](https://makerchip.com) is the browser editor for TL-Verilog.
- [Tiny Tapeout](https://tinytapeout.com) provides the shuttle and the build flow. The process is the [SkyWater 130 nm open PDK](https://github.com/google/skywater-pdk).
- AI models wrote the TL-Verilog design file: DeepSeek (`deepseek-v4-flash`) first, and Claude (`claude-sonnet-4-6`) when it got stuck.

This is a personal project. Being named here does not mean that anyone endorses it.

## Licence

This repository has no licence file yet. The submitted design in [tt-attn-scorer](https://github.com/vanthienha199/tt-attn-scorer) is under Apache 2.0.
