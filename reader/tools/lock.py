"""Hash-locks a test split. If test.lock already exists, the regenerated split must reproduce the same hash."""
import hashlib, json
from pathlib import Path


def lock_test(folder: Path, test_items: list):
    h = hashlib.sha256(json.dumps(test_items, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    p = Path(folder) / "test.lock"
    if p.exists() and p.read_text().split()[0] != h:
        raise SystemExit(f"Bộ test tạo ra khác {p}: dữ liệu nguồn hoặc cách chuyển đã đổi")
    p.write_text(h + "\n" + " ".join(m["id"] for m in test_items) + "\n")
