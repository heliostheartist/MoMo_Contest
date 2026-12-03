# Agent chia hóa đơn (MoMo Contest)

API FastAPI cho agent chia, thu và đối soát chi phí chung. Người dùng gửi ảnh hóa đơn và mô tả cách chia bằng tiếng Việt, API trả phần phải trả của từng người kèm `payment_id` và nội dung QR giả lập.
Gemini chỉ đọc ảnh và đề xuất quy tắc chia. Mọi phép tính tiền (số nguyên VND, phần dư lớn nhất) và bước kiểm tra do code Python thực hiện; kết quả sai sẽ được gửi lại cho model sửa, tối đa 3 vòng.
Ví và thanh toán là giả lập. Trạng thái lưu trong bộ nhớ, mất khi khởi động lại.

## Chạy local

Chạy từ thư mục `agent/`. Cần Python 3.12 và thư mục `../reader` (code đọc hóa đơn dùng chung).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export GEMINI_API_KEY=<key-cua-ban>
export GEMINI_MODEL=gemini-3.5-flash-lite
export GEMINI_FALLBACK_MODEL=gemini-3.5-flash   # tùy chọn
.venv/bin/uvicorn app.main:app --port 8000
```

Mở http://localhost:8000/docs. Mẫu biến môi trường nằm ở `.env.example`; không commit file `.env`.

Tên model Gemini thay đổi theo thời gian. Nếu gặp lỗi 404 "no longer available", chọn model còn hiệu lực trong Google AI Studio và đặt lại `GEMINI_MODEL`.

## Chạy bằng Docker

Chạy từ thư mục gốc repo (image cần cả `agent/` và `reader/receipt`):

```bash
docker build --platform linux/amd64 --build-context reader=reader -f agent/Dockerfile -t momo-agent:latest agent
docker run --rm -p 8080:8080 \
  -e GEMINI_API_KEY=<key-cua-ban> \
  -e GEMINI_MODEL=gemini-3.5-flash-lite \
  -e GEMINI_FALLBACK_MODEL=gemini-3.5-flash \
  momo-agent:latest
```

Mở http://localhost:8080/docs.

## Chạy test_flow.py

```bash
.venv/bin/python test_flow.py                                   # mock: không cần key, không gọi mạng
.venv/bin/python test_flow.py --live hoa_don.jpg                # model thật, gọi trong tiến trình (cần GEMINI_API_KEY)
.venv/bin/python test_flow.py --live hoa_don.jpg --url https://<url-cong-khai>   # gọi server đã deploy
```

Test chạy cả luồng: tạo hóa đơn, chia, feedback, giả lập thanh toán, trạng thái, chi tiêu. Bản mock có cho model trả sai ở vòng 1 để kiểm tra vòng sửa. Bản `--live` dùng người `Nam`, `Lan`, `Minh`.

## Endpoint chính

| Method | Đường dẫn | Việc |
|---|---|---|
| POST | `/bills` | Tải ảnh hóa đơn (`image`) và mô tả cách chia (`description`), trả `bill_id` |
| GET | `/bills/{id}/share` | Phần chia của từng người, `payment_id`, `pay_link`, `qr_content` |
| POST | `/bills/{id}/feedback` | Một người sửa món của mình, chia lại cho cả nhóm |
| POST | `/payments/simulate` | Giả lập tiền về theo `payment_id` |
| GET | `/payments/{payment_id}` | Trang thanh toán giả lập của một người |
| GET | `/bills/{id}/status` | Ai đã trả, ai chưa |
| GET | `/users/{user}/spending` | Chi tiêu cá nhân: phần chi thật, kể cả người ứng tiền |

## Giới hạn

- Dữ liệu trong bộ nhớ: chỉ chạy 1 instance, khởi động lại là mất.
- Hóa đơn đọc ra không khớp phép cộng thì `POST /bills` trả 422, chưa có bước sửa tay.
- Một lần `POST /bills` gọi Gemini nhiều lần (2 lần đọc ảnh, 1 đến 3 lần rules) và có thể chậm khi gặp lỗi 429/5xx. Mỗi lần gọi có timeout 40 giây (`GEMINI_TIMEOUT_S`), thử lại tối đa 3 lần, rồi chuyển sang model dự phòng.
- Cần `reader/receipt` cạnh `agent/`; không dùng riêng thư mục `agent/`.
- Không có xác thực người dùng; tên người trong mô tả là định danh.
