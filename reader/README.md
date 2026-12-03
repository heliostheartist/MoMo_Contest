# Đọc hóa đơn (DS1)

Ảnh hóa đơn → danh sách món, giảm giá/phí/thuế, tổng (số nguyên đồng). Model chỉ chép số; **code đối chiếu phép cộng và quyết định số nào tin được**, dòng nào phải hỏi lại người dùng. Kết quả đo và các bước cải tiến: [KET_QUA_DS1.md](KET_QUA_DS1.md).

## Chạy

```bash
cd reader
pip install -r requirements.txt
cp .env.example .env                            # điền ANTHROPIC_API_KEY
python -m tests.test_check && python -m tests.test_team && python -m tests.test_rules
python -m receipt.reader anh.jpg vote           # đọc 1 ảnh, in ReadResult
python -m uvicorn receipt.api:app --port 8100   # dịch vụ đọc + trang sửa: http://localhost:8100
```

Model chọn bằng `RECEIPT_MODEL`:
- `anthropic:claude-haiku-5-5` (mặc định): gọi API bằng `ANTHROPIC_API_KEY`. **Dùng cho bản chạy thật.**
- `claudecli:claude-haiku-5-5`: gọi Claude CLI trên máy. Chỉ để đo lúc phát triển.

## Nối với backend

`POST /read` (multipart: `image`, `mode=vote`) trả kết quả đọc kèm `receipt_team`, đúng phần ghi được của [`schemas/receipt.schema.json`](../schemas/receipt.schema.json):

- `ready: true`: các phép cộng khớp. Gửi thẳng `receipt_team` (bỏ `ready`, `issues`) vào `POST /api/receipts`. Backend kiểm lại cùng các ràng buộc.
- `ready: false`: mở trang sửa. Các dòng `confidence: "low"` kèm `note` là câu hỏi cho người dùng; `issues` là lý do.

`POST /rules` (JSON: `text`, `items`, `members`, `total`) nhận lời mô tả cách chia, nói hoặc gõ, ví dụ "Bia chỉ An với Bình uống, An ứng trước 200 nghìn, phí thuế chia đều". Model chuyển lời thành `members` (kèm tiền đã ứng), `items` (ai ăn món nào), `extra_charges_split`. Code kiểm tra tên, số thứ tự món và tổng tiền ứng; điểm mơ hồ trả về trong `questions` (`ready: false`) thay vì đoán. Giao diện web có nút micro dùng nhận dạng giọng nói của trình duyệt (Chrome, Edge).

Khác biệt với schema chung (cần SE quyết nếu muốn đổi):

| Trên hóa đơn | Cách đưa vào schema chung |
|---|---|
| Hàng cân ký (0,248 kg) | `quantity = 1`, `unit_price = amount`, số kg × đơn giá ghi ở `note` (schema đòi `quantity` nguyên ≥ 1) |
| Làm tròn, phụ thu khác | Gộp vào `discount` (nếu âm) hoặc `service_charge` (nếu dương); schema chưa có trường riêng |
| Phiếu cà thẻ không có món | Một dòng "Tổng hóa đơn", `confidence: "low"`, `ready: false` để người dùng xác nhận tổng |

## Cấu trúc

```
reader/
  receipt/
    prompts/          prompt hệ thống và mẫu lời nhắn (tiếng Anh), nạp qua resources.py
    schemas/          JSON Schema đầu ra của mô hình
    config.py         ngưỡng, giới hạn, model (chỉ RECEIPT_MODEL đọc từ môi trường)
    models.py         mô hình dữ liệu (Receipt, Issue, ReadResult)
    check.py          bất biến số học và mã lỗi
    repair.py         chuẩn hóa và sửa khi chỉ có một cách làm mọi số khớp
    consensus.py      giao thức đồng thuận đọc độc lập
    extraction.py     một phiên đọc: gọi mô hình, cộng token và chi phí
    reader.py         luồng đọc theo chế độ single, check, vote, agent
    rules.py          lời mô tả cách chia -> quy tắc chia đã kiểm tra
    team.py           chuyển sang schemas/receipt.schema.json của nhóm
    llm/              nhà cung cấp (Anthropic API, Claude CLI), giá, thử lại
    imaging.py        giải mã, thu nhỏ, cắt ảnh
    cache.py          bộ nhớ đệm kết quả theo mã băm ảnh
    messages.py       thông điệp hiển thị cho người dùng (tiếng Việt)
    api.py, edit.html dịch vụ HTTP và trang sửa hóa đơn
  tools/              tạo bộ đo (mcocr, cord, degrade), chạy đo song song (eval)
  tests/              kiểm tra bất biến, schema nhóm, quy tắc chia
  results/            bảng kết quả các lần chạy test, nhật ký mở khóa test
```

Muốn đổi prompt chỉ cần sửa file trong `receipt/prompts/`; không có prompt nào nằm trong mã Python.

## Tạo lại bộ đo

Ảnh và dữ liệu gốc không đưa vào repo; các lệnh dưới tải về `data/` (đã bỏ qua trong git). Bộ test tạo ra phải khớp `data/*/test.lock` trong repo, lệch thì công cụ dừng.

```bash
python tools/mcocr.py                                   # ~70 MB ảnh từ huggingface.co
curl -L -o data/cord/raw/test.parquet https://huggingface.co/datasets/naver-clova-ix/cord-v2/resolve/main/data/test-00000-of-00001-9c204eb3f4e11791.parquet
python tools/cord.py data/cord/raw/test.parquet data/cord
python tools/degrade.py data/cord data/cord_hard
```

## Đo

```bash
python tools/eval.py --data data/mcocr --split dev --runs 3 --modes check,vote --model claudecli:claude-haiku-5-5 --tag thu
python tools/eval.py --data data/mcocr --split test --unlock-test ...       # chỉ khi chốt; ghi vào runs/test_log.txt
python tools/eval.py --data data/mcocr_audited --split test --tag thu --report-only   # chấm lại với nhãn đã soát
```
