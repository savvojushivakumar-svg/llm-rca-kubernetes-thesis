"""Convert RCAEval RE2-OB cases into this project's JSONL case format.

Run where the data lives (e.g. Google Colab):
    python convert_rcaeval.py data/RE2/RE2-OB data/rcaeval_re2ob_cases.jsonl --faults mem delay cpu

Folder layout expected: <root>/<service>_<fault>/<run>/{inject_time.txt, simple_metrics.csv,
tracets_lat.csv, tracets_err.csv, logts.csv, cluster_info.json}. The huge raw logs/traces files
are not read. The folder name is the ground-truth label and is NEVER shown to the agent.
"""
import argparse
import json
import os

import pandas as pd

FAULT_NAMES = {"mem": "memory_exhaustion", "cpu": "cpu_exhaustion", "disk": "disk_exhaustion",
               "delay": "network_latency", "loss": "packet_loss", "socket": "socket_exhaustion"}
TOP = 8
MIN_Z = 2.0  # only changes at least this many normal fluctuations are reported
SYMPTOM = ("Customers report that the Online Boutique shop became slow or is failing. "
           "Find which service has the root cause and what kind of fault it is.")


def _seconds(col):
    t = pd.to_numeric(col, errors="coerce")
    if t.notna().all():
        return t / 1000.0 if t.median() > 1e11 else t.astype(float)
    return pd.to_datetime(col, errors="coerce").map(lambda x: x.timestamp() if pd.notna(x) else float("nan"))


def _changes(path, t0, rename=None):
    """Rank columns by how much their mean after t0 differs from the mean before t0."""
    df = pd.read_csv(path)
    if df.empty or "time" not in df.columns:
        return []
    t = _seconds(df["time"])
    before, after = df[t < t0], df[t >= t0]
    if before.empty or after.empty:
        return []
    rows = []
    for c in df.columns:
        if c == "time":
            continue
        b = pd.to_numeric(before[c], errors="coerce").dropna()
        a = pd.to_numeric(after[c], errors="coerce").dropna()
        if b.empty or a.empty:
            continue
        bm, am = float(b.mean()), float(a.mean())
        scale = max(float(b.std()) if len(b) > 1 else 0.0, 0.05 * max(abs(bm), abs(am)), 1e-6)
        z = (am - bm) / scale
        pct = (am - bm) / abs(bm) * 100 if abs(bm) > 1e-9 else float("nan")
        if abs(z) >= MIN_Z:
            rows.append((abs(z), (rename or {}).get(c, c), bm, am, pct, z))
    rows.sort(reverse=True)
    return rows[:TOP]


def _fmt(rows, t0):
    head = (f"Incident start (unix seconds): {int(t0)}. Mean value after the start versus before it; "
            f"up to {TOP} largest changes of at least {MIN_Z:g} normal fluctuations (z):")
    if not rows:
        return head + "\nno significant change in any item (or no usable data)"
    lines = []
    for _, name, bm, am, pct, z in rows:
        p = "n/a" if pct != pct else f"{pct:+.0f}%"
        lines.append(f"{name}: before={bm:.4g} after={am:.4g} change={p} (z={z:+.1f})")
    return head + "\n" + "\n".join(lines)


def case_evidence(case_dir):
    with open(os.path.join(case_dir, "inject_time.txt")) as f:
        t0 = float(f.read().strip())
    ev = {}
    files = {"metrics": "simple_metrics.csv", "trace_latency": "tracets_lat.csv",
             "trace_errors": "tracets_err.csv"}
    for source, fname in files.items():
        p = os.path.join(case_dir, fname)
        if os.path.exists(p):
            ev[source] = _fmt(_changes(p, t0), t0)
    p = os.path.join(case_dir, "logts.csv")
    if os.path.exists(p):
        rename = {}
        info_p = os.path.join(case_dir, "cluster_info.json")
        if os.path.exists(info_p):
            info = json.load(open(info_p))
            for col in pd.read_csv(p, nrows=0).columns:
                if col != "time" and "_" in col:
                    service, tid = col.rsplit("_", 1)
                    if tid in info:
                        rename[col] = f"log pattern '{info[tid].get('template', tid)}'"
        ev["log_activity"] = _fmt(_changes(p, t0, rename), t0).replace(
            "Mean value", "Mean number of log lines per interval")
    return ev


def convert(root, out, faults=None):
    n = 0
    with open(out, "w", encoding="utf-8") as f:
        for name in sorted(os.listdir(root)):
            if "_" not in name:
                continue
            service, fault = name.rsplit("_", 1)
            if fault not in FAULT_NAMES or (faults and fault not in faults):
                continue
            for run in sorted(os.listdir(os.path.join(root, name))):
                d = os.path.join(root, name, run)
                if not run.isdigit() or not os.path.isdir(d) or not os.path.exists(os.path.join(d, "inject_time.txt")):
                    continue
                ev = case_evidence(d)
                label = f"{service}_{FAULT_NAMES[fault]}"
                f.write(json.dumps({"case_id": f"RE2-OB-{name}-{run}", "fault_type": FAULT_NAMES[fault],
                                    "true_root_cause": label, "symptom": SYMPTOM, "evidence": ev}) + "\n")
                n += 1
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--faults", nargs="*", help="short names: mem cpu disk delay loss socket")
    a = ap.parse_args()
    print("cases written:", convert(a.root, a.out, a.faults))
