"""Converts CORD-v2 (real receipts, human labels) to the Receipt schema.

python tools/cord.py data/cord/raw/test.parquet data/cord
Keeps only receipts whose labels are arithmetically consistent (so the ground truth does not contradict itself); the dropped ones are listed at the end.
"""
import hashlib, io, json, random, re, sys
from pathlib import Path
import pyarrow.parquet as pq
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from receipt.models import Receipt
from receipt.check import check, is_money_ok
from receipt.repair import normalize
from lock import lock_test


def num(s):
    if s is None:
        return None
    if isinstance(s, list):
        s = s[0]
    s = str(s).strip()
    neg = s.startswith("-") or s.startswith("(")
    if len(re.findall(r"[.,]", s)) > 1 or re.search(r"\d{4,}[.,]\d{2}$", s):
        s = re.sub(r"[.,]\d{2}$", "", s)  # drop the decimal ",00"
    d = re.sub(r"\D", "", s)
    return (-int(d) if neg else int(d)) if d else None


def qty(s):
    m = re.search(r"\d+(?:[.,]\d+)?", str(s or "1"))
    return float(m.group(0).replace(",", ".")) if m else 1.0


def as_list(x):
    return [x] if isinstance(x, dict) else (x or [])


def convert(p):
    items, adjs = [], []
    for it in as_list(p.get("menu")):
        price = num(it.get("price"))
        q = qty(it.get("cnt"))
        up = num(it.get("unitprice"))
        if price is None and up:
            price = round(up * q)
        if price is None:
            continue
        if q >= 1000:  # a count such as "1.00" is parsed as 100
            q = 1.0
        items.append(dict(name=" ".join(it["nm"]) if isinstance(it.get("nm"), list) else str(it.get("nm", "")),
                          qty=q, unit_price=up, line_total=price))
        for sub in as_list(it.get("sub")):
            sp = num(sub.get("price"))
            if sp:
                items.append(dict(name=str(sub.get("nm", "")), qty=qty(sub.get("cnt")), unit_price=None, line_total=sp))
        if num(it.get("discountprice")):
            adjs.append(dict(label=f"Disc {it.get('nm')}", kind="discount", amount=-abs(num(it["discountprice"]))))
    st = p.get("sub_total") if isinstance(p.get("sub_total"), dict) else {}
    tt = p.get("total") if isinstance(p.get("total"), dict) else {}
    total = num(tt.get("total_price"))
    sub = num(st.get("subtotal_price"))
    if num(st.get("discount_price")):
        adjs.append(dict(label="Discount", kind="discount", amount=-abs(num(st["discount_price"]))))
    if num(st.get("service_price")):
        adjs.append(dict(label="Service", kind="service", amount=num(st["service_price"])))
    tax = num(st.get("tax_price"))
    if not items or total is None:
        return None, "thiếu món/tổng"
    # Tax may already be included in the prices: try both interpretations and keep the one that balances.
    for with_tax in (True, False):
        a = adjs + ([dict(label="Tax", kind="tax", amount=tax)] if tax and with_tax else [])
        r = normalize(Receipt(items=items, subtotal=sub, adjustments=a, total=total))
        if is_money_ok(check(r)):
            return r, None
    return None, "; ".join(i.code for i in check(r))


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    (out / "img").mkdir(parents=True, exist_ok=True)
    rows = (r for b in pq.ParquetFile(src).iter_batches(batch_size=8) for r in b.to_pylist())  # batch reading keeps memory low
    man, dropped = [], []
    for i, row in enumerate(rows):
        im, g = row["image"], row["ground_truth"]
        r, why = convert(json.loads(g)["gt_parse"])
        rid = f"c{i:03d}"
        if r is None:
            dropped.append((rid, why)); continue
        img = Image.open(io.BytesIO(im["bytes"])).convert("RGB")
        img.save(out / "img" / f"{rid}.jpg", quality=92)
        # discount_total was added after the test split was locked and CORD has no such field: exclude it so labels stay as locked
        man.append(dict(id=rid, img=f"img/{rid}.jpg", kind="cord", hard=False, inject=False,
                        gt=r.model_dump(exclude={"discount_total"})))
    idx = list(range(len(man))); random.Random(7).shuffle(idx)
    test = set(idx[: len(man) // 2])
    for i, m in enumerate(man):
        m["split"] = "test" if i in test else "dev"
    T = [m for m in man if m["split"] == "test"]
    lock_test(out, T)
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"giữ {len(man)} (dev {len(man) - len(T)}, test {len(T)}), loại {len(dropped)}:")
    for d in dropped:
        print(" ", d)


if __name__ == "__main__":
    main()
