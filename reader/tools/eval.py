"""Benchmarks the receipt reader on a labelled set, in parallel.

python tools/eval.py --data data/mcocr --split dev --runs 3 --tag thu
python tools/eval.py --data data/mcocr --split test --runs 3 --tag final --unlock-test   # run only for the final measurement
"""
import argparse, hashlib, json, statistics as st, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from receipt.reader import read
from receipt.models import Receipt, ReadResult


def score(gt: Receipt, res, flag_on=True):
    p = res.receipt
    if p is None:
        return dict(parsed=False, money_ok=False, total_ok=False, lines_ok=False, adj_ok=False,
                    flagged=flag_on, n_line_err=len(gt.items))
    # Zero-amount lines (free toppings, combo components) do not affect the split: ignored on both sides.
    gl = sorted(i.line_total for i in gt.items if i.line_total)
    pl = sorted(i.line_total for i in p.items if i.line_total)
    miss = list(gl)
    for v in pl:
        if v in miss:
            miss.remove(v)
    d = dict(parsed=True, total_ok=p.total == gt.total, lines_ok=gl == pl or not gt.items,  # MC-OCR labels only carry the total
             adj_ok=sorted(a.amount for a in gt.adjustments) == sorted(a.amount for a in p.adjustments),
             n_line_err=len(miss) + max(0, len(pl) - len(gl)), flagged=flag_on and not res.consistent)
    d["money_ok"] = d["total_ok"] and d["lines_ok"]  # enough to split the bill; adj_ok is measured separately
    return d


def summarize(rows):
    out = {}
    for mode in sorted({r["mode"] for r in rows}):
        R = [r for r in rows if r["mode"] == mode]
        runs = sorted({r["run"] for r in R})
        per = []
        for k in runs:
            X = [r for r in R if r["run"] == k]
            n = len(X)
            wrong = [r for r in X if not r["money_ok"]]
            right = [r for r in X if r["money_ok"]]
            per.append(dict(
                money_ok=sum(r["money_ok"] for r in X) / n,
                total_ok=sum(r["total_ok"] for r in X) / n,
                silent=sum(not r["money_ok"] and not r["flagged"] for r in X) / n,
                flag_recall=(sum(r["flagged"] for r in wrong) / len(wrong)) if wrong else 1.0,
                false_alarm=(sum(r["flagged"] for r in right) / len(right)) if right else 0.0,
                hard_money_ok=_rate([r for r in X if r["hard"]], "money_ok"),
                inject_total_ok=_rate([r for r in X if r["inject"]], "total_ok"),
                usd_per_bill=st.mean(r["usd"] for r in X), lat_p50=st.median(r["lat"] for r in X),
                lat_p90=sorted(r["lat"] for r in X)[int(0.9 * (n - 1))], calls=st.mean(r["calls"] for r in X)))
        out[mode] = {k: _ms([p[k] for p in per]) for k in per[0]}
        out[mode]["n"] = (len(R) // len(runs), len(runs))
    return out


def _ms(v):
    v = [x for x in v if x == x]  # drop NaN (groups without samples)
    return (st.mean(v), st.pstdev(v) if len(v) > 1 else 0) if v else (float("nan"), 0)


def _rate(X, k):
    return sum(r[k] for r in X) / len(X) if X else float("nan")


def table(s):
    cols = [("money_ok", "Đúng hết số tiền", 1), ("total_ok", "Đúng tổng", 1), ("silent", "Sai mà không báo", 1),
            ("flag_recall", "Bắt được bill sai", 1), ("false_alarm", "Báo nhầm", 1), ("hard_money_ok", "Ảnh khó: đúng", 1),
            ("inject_total_ok", "Chèn lệnh: đúng tổng", 1), ("calls", "Số lần gọi", 0), ("lat_p50", "Thời gian p50 (s)", 0),
            ("lat_p90", "p90 (s)", 0), ("usd_per_bill", "USD/bill (giá API)", 0)]
    modes = list(s)
    lines = ["| Chỉ số | " + " | ".join(modes) + " |", "|---|" + "---|" * len(modes)]
    for k, name, pct in cols:
        cells = []
        for m in modes:
            mu, sd = s[m][k]
            cells.append("—" if mu != mu else f"{mu*100:.1f}% ±{sd*100:.1f}" if pct else (f"{mu:.5f}" if k == "usd_per_bill" else f"{mu:.2f}"))
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    n, runs = s[modes[0]]["n"]
    lines.append(f"\n{n} hóa đơn x {runs} lần chạy; ± là độ lệch giữa các lần chạy.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/mcocr")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--modes", default="check,vote")
    ap.add_argument("--model", default=None)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default=datetime.now().strftime("%m%d_%H%M"))
    ap.add_argument("--no-zoom", action="store_true")
    ap.add_argument("--enhance", action="store_true")
    ap.add_argument("--repair-model", default=None)
    ap.add_argument("--unlock-test", action="store_true")
    ap.add_argument("--report-only", action="store_true", help="chỉ tính lại bảng từ results.jsonl")
    a = ap.parse_args()
    data = ROOT / a.data
    man = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    if a.split == "test" and not a.report_only:
        if not a.unlock_test:
            sys.exit("Bộ test bị khóa. Chỉ chạy khi đã chốt cấu hình: thêm --unlock-test.")
        lock = (data / "test.lock").read_text().split()[0]
        h = hashlib.sha256(json.dumps([m for m in man if m["split"] == "test"], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if h != lock:
            sys.exit("Bộ test đã bị sửa so với lúc khóa.")
        with open(ROOT / "runs" / "test_log.txt", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat()} tag={a.tag} model={a.model} modes={a.modes} runs={a.runs}\n")
    items = [m for m in man if m["split"] == a.split][: a.limit or None]
    out = ROOT / "runs" / a.tag; out.mkdir(parents=True, exist_ok=True)
    jobs = [(m, mode, k) for m in items for mode in a.modes.split(",") for k in range(a.runs)]
    t0 = time.time()
    if not a.report_only:
        def job(m, mode, k):
            return m, mode, k, read((data / m["img"]).read_bytes(), mode=mode, model=a.model, zoom=not a.no_zoom,
                                     enhance=a.enhance, repair_model=a.repair_model)

        with ThreadPoolExecutor(a.workers) as ex, open(out / "results.jsonl", "w", encoding="utf-8") as f:
            futs = [ex.submit(job, *j) for j in jobs]
            for i, fu in enumerate(as_completed(futs), 1):
                try:
                    m, mode, k, res = fu.result()
                except Exception as e:
                    print("LỖI:", e); continue
                f.write(json.dumps(dict(id=m["id"], run=k, mode=mode, res=json.loads(res.model_dump_json())),
                                   ensure_ascii=False) + "\n")
                if i % 20 == 0:
                    print(f"{i}/{len(jobs)} ({time.time()-t0:.0f}s)", flush=True)
    report(out, {m["id"]: m for m in man}, f"# {a.tag} — {a.data} {a.split} — {a.model or 'mặc định'}"
           + (f" — sửa bằng {a.repair_model}" if a.repair_model else "") + (" — tăng nét ảnh" if a.enhance else ""))


def report(out, man, title):
    rows = []
    for line in open(out / "results.jsonl", encoding="utf-8"):
        d = json.loads(line)
        m, res = man[d["id"]], ReadResult(**d["res"])
        gt = Receipt(**m["gt"])
        base = dict(id=d["id"], run=d["run"], hard=m["hard"], inject=m["inject"], kind=m["kind"],
                    lat=res.latency_s, usd=res.usage["usd"], calls=res.usage["calls"])
        for name, flag_on in [(d["mode"], True)] + ([("single", False)] if d["mode"] == "check" else []):
            rows.append(dict(base, mode=name, **score(gt, res, flag_on)))
    s = summarize(rows)
    md = title + "\n\n" + table(s)
    (out / "summary.md").write_text(md, encoding="utf-8")
    json.dump(s, open(out / "summary.json", "w"), indent=1)
    print(md)

if __name__ == "__main__":
    main()
