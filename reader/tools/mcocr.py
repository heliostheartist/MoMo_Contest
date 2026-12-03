"""MC-OCR 2021 (Vietnamese receipts photographed with phones, human TOTAL_COST labels) -> manifest.

python tools/mcocr.py --n 300
Images: huggingface.co/datasets/wuiynosuy/Bill_dataset_vietnamese; labels: tqhuyen/MC_OCR2021 (mcocr_train_df.csv).
Only the TOTAL is labelled (no line items), so the benchmark measures "total correct" and "silent error".
Writes data/mcocr/manifest.json (dev labels fixed per label_fixes.json) and data/mcocr_audited/manifest.json
(test labels also corrected per label_audit_test.json). The test split must match data/mcocr/test.lock.
"""
import argparse, csv, hashlib, json, random, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from lock import lock_test

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "mcocr"
IMG_URL = "https://huggingface.co/datasets/wuiynosuy/Bill_dataset_vietnamese/resolve/main/{}"
CSV_URL = "https://huggingface.co/datasets/tqhuyen/MC_OCR2021/resolve/main/mcocr_train_df.csv"
TREE_URL = "https://huggingface.co/api/datasets/wuiynosuy/Bill_dataset_vietnamese/tree/main"


def curl(*args):
    return subprocess.run(["curl", "-sSL", "--ssl-no-revoke", "--retry", "3", "-m", "120", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout


def list_images():
    """Names of all images on the Hugging Face dataset (the API paginates through the Link header)."""
    names, url = [], TREE_URL
    while url:
        head, body = re.split(r"\r?\n\r?\n", curl("-i", url), maxsplit=1)
        names += [f["path"] for f in json.loads(body) if f["path"].endswith(".jpg")]
        nxt = [l for l in head.splitlines() if l.lower().startswith("link:") and 'rel="next"' in l]
        url = nxt[0].split("<", 1)[1].split(">", 1)[0] if nxt else None
    return names


def money(t):
    """All amounts in a string ('74,000', '74.000 VND', '685000 685000'); the decimal ',00' is dropped."""
    out = set()
    if re.search(r"\d{1,2}/\d{1,2}/\d{2,4}", t):  # annotators sometimes labelled the date as the total
        return out
    t = re.sub(r"(\d)\s*([.,])\s*(\d)", r"\1\2\3", t)  # "47 . 500" -> "47.500"
    for tok in re.findall(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|\d{1,3}(?: \d{3})+|\d{3,}", t):
        tok = re.sub(r"[.,]\d{2}$", "", tok) if re.search(r"[.,]\d{3}[.,]\d{2}$|^\d{4,}[.,]\d{2}$", tok) else tok
        out.add(int(re.sub(r"\D", "", tok)))
    return out


def total_of(row):
    vals = set().union(*[money(t) for t, l in zip(row["anno_texts"].split("|||"), row["anno_labels"].split("|||"))
                         if l == "TOTAL_COST"] or [set()])
    return vals.pop() if len(vals) == 1 else None  # zero or several distinct numbers -> ambiguous label, skip


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    a = ap.parse_args()
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    if not (OUT / "raw" / "mcocr_train_df.csv").exists():
        curl("-o", str(OUT / "raw" / "mcocr_train_df.csv"), CSV_URL)
    if not (OUT / "raw" / "hf_images.json").exists():
        json.dump(list_images(), open(OUT / "raw" / "hf_images.json", "w"))
    rows = list(csv.DictReader(open(OUT / "raw" / "mcocr_train_df.csv", encoding="utf-8")))
    have = set(json.load(open(OUT / "raw" / "hf_images.json")))
    good = [(r, total_of(r)) for r in rows if r["img_id"] in have and "TOTAL_COST" in r["anno_labels"]]
    amb = sum(t is None for _, t in good)
    good = sorted([(r, t) for r, t in good if t], key=lambda x: x[0]["img_id"])
    pick = random.Random(2026).sample(good, min(a.n, len(good)))
    (OUT / "img").mkdir(parents=True, exist_ok=True)

    def get(r):
        p = OUT / "img" / r["img_id"]
        if not p.exists():
            curl("-o", str(p), IMG_URL.format(r["img_id"]))
        return p.stat().st_size

    with ThreadPoolExecutor(16) as ex:
        size = sum(ex.map(get, [r for r, _ in pick]))
    man = [dict(id=r["img_id"].removesuffix(".jpg").replace("mcocr_public_", "m"), img=f"img/{r['img_id']}",
                kind="mcocr", hard=float(r["anno_image_quality"] or 1) < 0.5, inject=False,
                quality=float(r["anno_image_quality"] or 0),
                gt=dict(merchant=None, date=None, items=[], subtotal=None, adjustments=[], total=t))
           for r, t in pick]
    idx = list(range(len(man))); random.Random(7).shuffle(idx)
    test = set(idx[: len(man) // 2])
    for i, m in enumerate(man):
        m["split"] = "test" if i in test else "dev"
    T = [m for m in man if m["split"] == "test"]
    lock_test(OUT, T)
    # Hand corrections carry a reason: dev labels are fixed in place; the test split keeps the original labels and the audited copy goes to data/mcocr_audited/
    fixes = json.loads((OUT / "label_fixes.json").read_text(encoding="utf-8"))
    for m in man:
        if m["id"] in fixes and m["split"] == "dev":
            m["gt"]["total"], m["label_fixed"] = fixes[m["id"]]["total"], fixes[m["id"]]["why"]
    (OUT / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    audit = json.loads((OUT / "label_audit_test.json").read_text(encoding="utf-8"))
    for m in man:
        if m["id"] in audit:
            m["label_audit"] = f"{m['gt']['total']} -> {audit[m['id']]['total']}"
            m["gt"]["total"] = audit[m["id"]]["total"]
    (OUT.parent / "mcocr_audited").mkdir(exist_ok=True)
    (OUT.parent / "mcocr_audited" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")
    print(f"{len(good)} bill có tổng rõ ràng (bỏ {amb} nhãn mơ hồ); lấy {len(man)} ({size/1e6:.0f} MB): "
          f"dev {len(man)-len(T)}, test {len(T)}; ảnh chất lượng thấp (<0.5): {sum(m['hard'] for m in man)}")


if __name__ == "__main__":
    main()
