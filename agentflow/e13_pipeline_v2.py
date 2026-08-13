#!/usr/bin/env python3
"""E13: agent-driven pipelining duoi spec v2 (fixed declared latency).
Khac e12 (null result): gate gio la check_v2.sh, cho phep design khai bao
"// LATENCY: N" (N 0..8) va comparator dich N cycle theo tung segment reset.
Muc tieu: giam logic depth (yosys ltp, proxy cho fmax) so voi champion, cells
trong ngan sach. Champion chi doi khi PASS va depth GIAM va cells <= CAP.
hw/scorer_v2.tlv luon restore ve champion khi ket thuc (ke ca crash).
Usage: MM_PROVIDERS="deepseek:4,claude:4" e13_pipeline_v2.py
"""
import os, re, sys, shutil, subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e10_genesis import (ROOT, MAX_COST, TLV_GUIDE, SYSTEM, read, call_retry)
from e12_pipeline import PIPE_GUIDE

def extract_v2(text):
    m = re.search(r"===FILE: scorer_v2\.tlv===\n(.*?)\n?===END===", text, re.S)
    if m:
        return m.group(1)
    m = re.search(r"```[a-zA-Z]*\n(\\m[45]_?TLV_version.*?)```", text, re.S)
    if m:
        return m.group(1)
    t = text.strip()
    if t.startswith("\\m5_TLV_version") or t.startswith("\\m4_TLV_version"):
        return t
    return None

DESIGN = os.path.join(ROOT, "hw", "scorer_v2.tlv")
OUTDIR = os.path.join(ROOT, "agentflow", "pipeline_v2", os.environ.get("E13_TAG", "r0"))
CELL_CAP = int(os.environ.get("E13_CELL_CAP", "1500"))
IMAGE = os.environ.get("E13_IMAGE", "mm-convert:latest")
_hint_path = os.environ.get("E13_HINT", "")
HINT = ""
if _hint_path and os.path.exists(_hint_path):
    HINT = "\n# Guidance from the user (after prior failed attempts)\n\n" + open(_hint_path).read() + "\n"
os.makedirs(OUTDIR, exist_ok=True)

cost = {"deepseek": 0.0, "claude": 0.0}

def track(provider, i, o):
    c = (i*0.14 + o*0.28)/1e6 if provider == "deepseek" else (i*3.0 + o*15.0)/1e6
    cost[provider] += c
    if cost[provider] > MAX_COST[provider]:
        print(f"!!! COST CAP {provider}", flush=True)
        raise SystemExit(2)
    return c

def in_container(cmd, timeout=900):
    r = subprocess.run(["docker", "run", "--rm",
        "-v", ROOT + ":/workspace/at:rw", "-w", "/workspace/at",
        "--entrypoint", "bash", IMAGE, "-lc",
        "export PATH=/opt/oss-cad-suite/bin:$PATH; " + cmd],
        capture_output=True, text=True, timeout=timeout)
    return r.stdout + r.stderr

def run_checks_v2():
    out = in_container("bash scripts/check_v2.sh 2>&1")
    return "ALL V2 CHECKS PASSED" in out, out

def measure_depth():
    out = in_container("yosys -p 'read_verilog -sv build/scorer_v2.v; "
                       "hierarchy -top tt_um_hale_attn_scorer; proc; opt; ltp' 2>&1",
                       timeout=300)
    m = re.search(r"length=(\d+)", out)
    return int(m.group(1)) if m else None

def cells_of(out):
    m = re.search(r"Number of cells:\s*(\d+)", out)
    return int(m.group(1)) if m else None

def latency_of(body):
    m = re.search(r"^// LATENCY: ([0-8])$", body, re.M)
    return int(m.group(1)) if m else None

def build_user(champ_body, champ_depth, champ_cells, feedback=None, last_body=None):
    u = ("# Task\n\n"
         "Below is a WORKING TL-Verilog attention scorer that computes everything in "
         f"one flat stage: logic depth {champ_depth} (yosys ltp), {champ_cells} cells. "
         "Your job is to PIPELINE it to REDUCE the longest combinational path (the "
         "depth number), trading latency for clock speed. The v2 contract allows this: "
         "declare your pipeline latency with a header line '// LATENCY: N' (N in 0..8, "
         "line 2 of the file, right after the version line). Output for the input at "
         "cycle t must appear at cycle t+N; throughput stays one input per cycle; the "
         "first N outputs after each reset are unchecked warm-up. The checker compares "
         "byte-for-byte against the golden model shifted by exactly your declared N, "
         f"so declare N truthfully. Keep cells at or below {CELL_CAP}. Do NOT change "
         "the module name, ports, or command protocol.\n\n"
         "# Current design (flat, the one to pipeline)\n\n" + champ_body + "\n\n"
         "# Original specification (function unchanged)\n\n" + read("docs/SPEC.md") + "\n"
         "# V2 latency contract\n\n" + read("docs/SPEC_V2.md") + "\n"
         + TLV_GUIDE + PIPE_GUIDE + HINT +
         "\nReply with EXACTLY this format (no markdown fences, no commentary):\n"
         "===FILE: scorer_v2.tlv===\n<complete file contents>\n===END===\n")
    if feedback:
        u += "\n# Previous attempt result:\n\n" + feedback[-3500:]
        if last_body:
            u += "\n\n# Your previous attempt:\n\n" + last_body
    return u

champ_body = read("hw/scorer_v2.tlv")
ok, out = run_checks_v2()
if not ok:
    print("BASELINE GATE FAILED, abort:\n" + out[-1500:], flush=True)
    raise SystemExit(1)
champ_cells = cells_of(out)
champ_depth = measure_depth()
champ_lat = latency_of(champ_body)
print(f"BASELINE: depth={champ_depth} cells={champ_cells} latency={champ_lat}", flush=True)

providers = [tuple(x.split(":")) for x in
             os.environ.get("MM_PROVIDERS", "deepseek:4,claude:4").split(",")]
feedback = None
last_body = None
improved = 0
try:
    for provider, tries in providers:
        for a in range(1, int(tries) + 1):
            tag = f"{provider}_{a}"
            print(f"[{tag}] goi API ...", flush=True)
            resp, i_tok, o_tok = call_retry(provider,
                build_user(champ_body, champ_depth, champ_cells, feedback, last_body))
            c = track(provider, i_tok, o_tok)
            body = extract_v2(resp)
            open(os.path.join(OUTDIR, f"attempt_{tag}.log"), "w").write(resp)
            if not body:
                print(f"[{tag}] khong parse duoc (${c:.4f})", flush=True)
                feedback = "Your reply did not contain ===FILE: scorer_v2.tlv===/===END===."
                continue
            open(os.path.join(OUTDIR, f"attempt_{tag}.tlv"), "w").write(body)
            lat = latency_of(body)
            if lat is None:
                print(f"[{tag}] thieu khai bao LATENCY (${c:.4f})", flush=True)
                feedback = ("Missing or malformed latency declaration. Add exactly "
                            "'// LATENCY: N' (N in 0..8) as line 2 of the file.")
                last_body = body
                continue
            open(DESIGN, "w").write(body)
            ok, out = run_checks_v2()
            cells = cells_of(out)
            depth = measure_depth() if ok else None
            print(f"[{tag}] lat={lat} pass={ok} depth={depth} cells={cells} (${c:.4f})", flush=True)
            if ok and depth is not None and depth < champ_depth and cells and cells <= CELL_CAP:
                champ_body, champ_depth, champ_cells, champ_lat = body, depth, cells, lat
                improved += 1
                shutil.copy(DESIGN, os.path.join(OUTDIR, f"champion_d{depth}_c{cells}_n{lat}.tlv"))
                print(f"*** CHAMPION MOI: depth={depth} cells={cells} latency={lat}", flush=True)
                feedback = (f"Success: depth {depth}, cells {cells}, latency {lat}. "
                            "Push the depth lower if you can.")
                last_body = None
            else:
                reason = out[-2500:] if not ok else \
                    f"Gate passed but no improvement: depth={depth} (champion {champ_depth}), cells={cells} (cap {CELL_CAP})."
                feedback = reason
                last_body = body
finally:
    open(DESIGN, "w").write(champ_body)
    print(f"\n===== TONG KET =====\nchampion: depth={champ_depth} cells={champ_cells} "
          f"latency={champ_lat} improved={improved}\n"
          f"cost: deepseek ${cost['deepseek']:.4f} + claude ${cost['claude']:.4f} "
          f"= ${cost['deepseek']+cost['claude']:.4f}", flush=True)
