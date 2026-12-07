#!/usr/bin/env python3
"""studio batch — L3 scheduled weekly batch (M4).

Takes a queue of scripts and produces each one end-to-end (the
studio produce path), QC-checks each, and delivers the finished batch
for approval in ONE sitting (Ratul's cap: <=30 min/week of his time —
the batch renders while he does other things; his sitting is only
approve + post).

Failure isolation (the rule): one failed item NEVER blocks the rest of
the batch, and is NEVER silently skipped or auto-passed — it is
recorded in the batch report with its error, and the approval sheet
marks it FAILED.

Queue format (queue.json):
  {"name": "week-1",
   "items": [{"script": "scripts/video1.script.md",
              "project_dir": "projects/batch-1", "mode": "final"},
             {"script": "scripts/video2.script.md",
              "project_dir": "projects/batch-2", "mode": "draft"}]}

Outputs (batches/<name>/):
  batch-report.json  per-item status, seconds, output, QC, error
  APPROVAL.md        one-sitting approval sheet (what to watch, what passed)
  history.json       (at batches/history.json) every batch ever run — the
                     record the 2-consecutive-weekly-batches M4 proof is
                     judged from (calendar time; cannot be faked in one run).

Usage:
  python3 lib/batch.py batches/week-1/queue.json [--mode final]
  studio batch <queue.json> [--mode final]
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))


def run_item(item, default_mode):
    """Produce one queue item. Returns a result dict (never raises)."""
    script = item.get("script", "")
    proj_dir = item.get("project_dir", "")
    mode = item.get("mode", default_mode)
    t0 = time.time()
    res = {"script": script, "project_dir": proj_dir, "mode": mode,
           "status": "failed", "seconds": 0, "output": None,
           "qc": None, "error": None, "log_tail": ""}
    script_abs = script if os.path.isabs(script) else os.path.join(STUDIO, script)
    proj_abs = proj_dir if os.path.isabs(proj_dir) else os.path.join(STUDIO, proj_dir)
    if not os.path.exists(script_abs):
        res["error"] = f"script not found: {script}"
        res["seconds"] = round(time.time() - t0, 1)
        return res
    try:
        r = subprocess.run(
            [sys.executable, os.path.join(STUDIO, "lib", "produce.py"),
             script_abs, "--project-dir", proj_abs, "--mode", mode],
            capture_output=True, text=True, timeout=1800)
        res["log_tail"] = (r.stdout + r.stderr)[-2000:]
        res["seconds"] = round(time.time() - t0, 1)
        if r.returncode != 0:
            res["error"] = f"produce failed (exit {r.returncode}): " + res["log_tail"][-500:]
            return res
        name = json.load(open(os.path.join(proj_abs, "project.json"),
                              encoding="utf-8")).get("name", "video")
        out = os.path.join(proj_abs, "out", f"{name}-{mode}.mp4")
        rep_path = os.path.join(proj_abs, "out", f"build-report-{mode}.json")
        qc_pass = None
        if os.path.exists(rep_path):
            qc_pass = json.load(open(rep_path, encoding="utf-8")).get("qc", {}).get("pass")
        if not os.path.exists(out):
            res["error"] = f"produce exited 0 but no output video at {out}"
            return res
        res["status"] = "passed" if qc_pass else "qc-failed"
        res["output"] = out
        res["qc"] = qc_pass
        if not qc_pass:
            res["error"] = "rendered but QC failed — do not approve"
        return res
    except subprocess.TimeoutExpired:
        res["seconds"] = round(time.time() - t0, 1)
        res["error"] = "produce timed out after 1800s"
        return res
    except Exception as e:
        res["seconds"] = round(time.time() - t0, 1)
        res["error"] = f"batch runner error: {e}"
        return res


def write_outputs(batch_dir, hist_path, name, queue_path, results, total,
                  complete):
    """Write the report + approval sheet + history entry. Called after
    EVERY item, not only at the end — a batch killed mid-run (timeout,
    crash, SIGTERM) still leaves an honest partial record instead of
    nothing. `complete` is False until the whole queue has been attempted."""
    passed = sum(1 for r in results if r["status"] == "passed")
    report = {"batch": name, "queue": queue_path,
              "ran_at": datetime.now(timezone.utc).isoformat(),
              "complete": complete,
              "seconds": total, "passed": passed,
              "failed": len(results) - passed,
              "items": results}
    with open(os.path.join(batch_dir, "batch-report.json"), "w") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(batch_dir, "APPROVAL.md"), "w") as fh:
        fh.write(approval_sheet(name, results, total, complete=complete))
    hist = json.load(open(hist_path, encoding="utf-8")) if os.path.exists(hist_path) else []
    entry = {"batch": name, "ran_at": report["ran_at"], "complete": complete,
             "seconds": total, "passed": passed, "failed": len(results) - passed,
             "items": [{"script": r["script"], "project_dir": r["project_dir"],
                        "status": r["status"], "seconds": r["seconds"]}
                       for r in results]}
    hist = [h for h in hist if h.get("batch") != name] + [entry]
    json.dump(hist, open(hist_path, "w"), ensure_ascii=False, indent=1)
    return report


def approval_sheet(name, results, total_s, complete=True):
    passed = [r for r in results if r["status"] == "passed"]
    failed = [r for r in results if r["status"] != "passed"]
    L = [f"# Weekly batch — {name}",
         "",
         f"Ran {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} — "
         f"{len(passed)} passed, {len(failed)} failed, "
         f"total render time {total_s:.0f}s (your sitting is only the "
         f"approval below, not the render).",
         ""]
    if not complete:
        L += ["**INCOMPLETE — this batch was interrupted before the whole "
              "queue was attempted. Items below it were NOT run. Re-run the "
              "batch to finish the queue.**",
              ""]
    L += ["",
          "## Approve in one sitting",
         "",
         "For each PASSED video: watch it once, check the hook lands in 3s,",
         "the demo footage is real, and nothing looks cheap or broken.",
         "Then tell Fiqh: approve / fix / drop, per video.",
         "",
         "| # | Video | Status | Time | Output |",
         "|---|---|---|---|---|"]
    for i, r in enumerate(results, 1):
        out = r["output"] or "—"
        L.append(f"| {i} | {r['project_dir']} | **{r['status'].upper()}** | "
                 f"{r['seconds']:.0f}s | `{out}` |")
    L += ["",
          "## Failed items — do NOT approve these",
          ""]
    if failed:
        for r in failed:
            L.append(f"- **{r['project_dir']}** ({r['script']}): {r['error']}")
    else:
        L.append("None — every item passed.")
    L += ["",
          "## QC frames to view",
          "",
          "Each passed video has thumbnails in `<project>/out/qc/` — "
          "view them before approving (automated QC is necessary, not "
          "sufficient).",
          ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(prog="studio batch")
    ap.add_argument("queue")
    ap.add_argument("--mode", choices=["final", "draft"], default="final")
    args = ap.parse_args()
    queue_path = os.path.abspath(args.queue)
    queue = json.load(open(queue_path, encoding="utf-8"))
    name = queue.get("name") or os.path.basename(os.path.dirname(queue_path))
    items = queue.get("items", [])
    if not items:
        print("BATCH: queue has no items")
        return 1
    batch_dir = os.path.join(STUDIO, "batches", name)
    os.makedirs(batch_dir, exist_ok=True)
    hist_path = os.path.join(STUDIO, "batches", "history.json")
    print(f"BATCH   {name}: {len(items)} items")
    t0 = time.time()
    results = []
    for i, item in enumerate(items, 1):
        print(f"== [{i}/{len(items)}] {item.get('script')} -> "
              f"{item.get('project_dir')} ({item.get('mode', args.mode)}) ...",
              flush=True)
        r = run_item(item, args.mode)
        results.append(r)
        print(f"   {r['status'].upper()} in {r['seconds']:.0f}s"
              + (f" — {r['error']}" if r["error"] else ""), flush=True)
        # Incremental write: a killed batch still leaves a partial record.
        write_outputs(batch_dir, hist_path, name, queue_path, results,
                      round(time.time() - t0, 1), complete=False)
    total = round(time.time() - t0, 1)
    report = write_outputs(batch_dir, hist_path, name, queue_path, results,
                           total, complete=True)
    passed = report["passed"]
    print(f"\nBATCH DONE: {passed}/{len(results)} passed in {total:.0f}s")
    print(f"  report:   {os.path.join(batch_dir, 'batch-report.json')}")
    print(f"  approval: {os.path.join(batch_dir, 'APPROVAL.md')}")
    print(f"  history:  {hist_path}")
    return 0 if passed == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
