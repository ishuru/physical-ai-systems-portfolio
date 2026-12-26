"""Run official TLA+ TLC model checker across clean-room state-loop specs + buggy mutant."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
SPECS_DIR = os.path.join(BASE_DIR, "specs")
DEFAULT_JAR = os.path.expanduser("~/.local/share/tla/tla2tools.jar")

VALID_SPECS = [
    ("AgentRouterLoop", ["TypeOK", "PrivacyFence", "ThermalCeiling"]),
    ("SdlcSixPhaseLoop", ["NoShipWithoutVerify", "NoShipWithoutApprove", "CrossModelReview", "PrivacyCleanAtShip"]),
    ("VlmDrawingGateLoop", ["ZeroSilentEscapes"]),
]


def resolve_tlc_cmd(tla_file: str, cfg_file: str, metadir: str) -> list[str]:
    jar_path = os.environ.get("TLA2TOOLS_JAR", DEFAULT_JAR)
    if not os.path.exists(jar_path):
        raise FileNotFoundError(f"Missing TLA+ jar at {jar_path}; install tla2tools.jar cleanly.")
    return [
        "java",
        "-XX:+UseParallelGC",
        "-cp",
        jar_path,
        "tlc2.TLC",
        "-workers",
        "1",
        "-cleanup",
        "-noGenerateSpecTE",
        "-metadir",
        metadir,
        "-config",
        cfg_file,
        tla_file,
    ]


def run_tlc(spec_name: str) -> dict:
    tla_file = os.path.join(SPECS_DIR, f"{spec_name}.tla")
    cfg_file = os.path.join(SPECS_DIR, f"{spec_name}.cfg")
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory() as metadir:
        cmd = resolve_tlc_cmd(tla_file, cfg_file, metadir)
        proc = subprocess.run(cmd, cwd=SPECS_DIR, capture_output=True, text=True, timeout=60)
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")

    distinct_m = re.search(r"(\d+)\s+distinct states found", combined)
    generated_m = re.search(r"(\d+)\s+states generated", combined)
    depth_m = re.search(r"depth of the complete state graph search is (\d+)", combined)
    violated_m = re.search(r"Invariant ([A-Za-z0-9_]+) is violated", combined)

    return {
        "spec": spec_name,
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0 and "No error has been found" in combined,
        "states_generated": int(generated_m.group(1)) if generated_m else 0,
        "distinct_states": int(distinct_m.group(1)) if distinct_m else 0,
        "depth": int(depth_m.group(1)) if depth_m else 0,
        "violated_invariant": violated_m.group(1) if violated_m else None,
        "runtime_ms": elapsed_ms,
    }


def verify_all() -> dict:
    specs_out = []
    specs_passed = 0
    for name, invs in VALID_SPECS:
        res = run_tlc(name)
        res["invariants_checked"] = invs
        if res["passed"]:
            specs_passed += 1
        specs_out.append(res)

    buggy = run_tlc("AgentRouterBuggy")
    buggy_caught = buggy["exit_code"] != 0 and buggy["violated_invariant"] == "PrivacyFence"

    return {
        "specs_total": len(VALID_SPECS),
        "specs_passed": specs_passed,
        "buggy_counterexample_caught": buggy_caught,
        "buggy_result": buggy,
        "specs": specs_out,
    }


def main() -> int:
    receipt = verify_all()
    print(json.dumps(receipt, indent=2))
    ok = receipt["specs_passed"] == receipt["specs_total"] and receipt["buggy_counterexample_caught"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
