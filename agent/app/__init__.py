import sys
from pathlib import Path

# Dùng lại gói `receipt` của reader/ (đọc ảnh, đối chiếu phép cộng) mà không sửa nó.
_READER = str(Path(__file__).resolve().parents[2] / "reader")
if _READER not in sys.path:
    sys.path.insert(0, _READER)
