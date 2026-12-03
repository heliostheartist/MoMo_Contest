# MoMo Contest

Tài liệu dự án được sắp xếp trong [`docs/`](docs/README.md). Bắt đầu từ [tổng quan sản phẩm](docs/product/overview.md).

## Quy tắc làm việc

### Đặt tên nhánh

Dùng chữ thường, kebab-case, theo dạng `<loại>/<mô-tả-ngắn>`:

- `feat/<mo-ta>`: thêm tính năng
- `fix/<mo-ta>`: sửa lỗi
- `docs/<mo-ta>`: cập nhật tài liệu
- `refactor/<mo-ta>`: chỉnh cấu trúc mã, không đổi hành vi
- `chore/<mo-ta>`: việc bảo trì khác

Ví dụ: `feat/receipt-upload`, `docs/branch-commit-rules`.

### Nội dung commit

Theo dạng `<loại>: <mô tả ngắn>`; dùng cùng các loại ở trên. Mô tả bằng động từ, nêu đúng thay đổi và không kết thúc bằng dấu chấm.

Ví dụ: `feat: thêm tải ảnh hóa đơn`, `docs: bổ sung quy tắc commit`.

## Quy tắc tính tiền và lưu trữ

### Làm tròn và phân bổ

- Mọi phép tính tiền dùng số nguyên đồng (VND); không dùng số thực dấu phẩy động.
- Khi chia một khoản nguyên đồng theo tỷ trọng, tính phần chính xác bằng số nguyên, lấy phần nguyên xuống trước, rồi phân các đồng còn dư theo thứ tự phần dư lớn nhất. Nếu phần dư bằng nhau, ưu tiên khóa thành viên ổn định theo tên chuẩn hóa tăng dần; không dùng thứ tự thành viên trong đầu vào. Với phân bổ theo món, xử lý từng `item_index` riêng và dùng cùng quy tắc khóa thành viên.
- Chia đều và chia theo số phần cũng dùng quy tắc số dư lớn nhất. Với `exact`, các số tiền nhập phải cộng đúng thành tiền món; nếu không khớp thì báo lỗi, không tự sửa.
- Phân bổ theo thứ tự: giảm giá, phí phục vụ, thuế. Mỗi khoản được chia theo tỷ trọng phần món của thành viên (hoặc chia đều khi `extra_charges_split = equal`). Tổng mỗi khoản phân bổ phải bằng đúng khoản trên hóa đơn; tổng `gross` phải bằng tổng hóa đơn. Trừ tiền ứng trước sau cùng; số dư âm chỉ biểu thị thành viên đã ứng nhiều hơn phần phải chịu.

### Cơ sở dữ liệu bền

- Dùng PostgreSQL lưu các bản ghi hóa đơn, quy tắc chia, kết quả phân bổ và trạng thái thanh toán. Kết nối tới cơ sở dữ liệu PostgreSQL qua cấu hình môi trường; không ghi thông tin kết nối hoặc mật khẩu vào mã nguồn.
- Sao lưu cơ sở dữ liệu hằng ngày và kiểm tra khả năng khôi phục trước khi vận hành công khai.
- Tệp ảnh hóa đơn là dữ liệu tạm, xóa sau khi đọc theo chính sách dữ liệu của dự án; không đưa ảnh vào bản sao lưu cơ sở dữ liệu.

### Chạy ứng dụng cùng PostgreSQL

- Cần Docker và Docker Compose. Chạy `docker compose up --build`; ứng dụng ở `http://localhost:3000`, tài liệu API ở `/api/docs/`.
- Compose tạo PostgreSQL local với dữ liệu được giữ trong volume `postgres_data`. Mật khẩu trong Compose chỉ dành cho máy phát triển, không dùng khi triển khai công khai.
- Khi chạy backend trực tiếp, đặt `DATABASE_URL` trỏ tới PostgreSQL trước `npm start`. Với dịch vụ yêu cầu TLS, đặt thêm `DATABASE_SSL=true`.
- Docker image khởi chạy cả backend và dịch vụ đọc ảnh DS1. Khi triển khai, cấu hình `ANTHROPIC_API_KEY` (và tùy chọn `RECEIPT_MODEL`) trong môi trường bảo mật của dịch vụ để bật đọc ảnh; giao diện cho phép chụp bằng camera hoặc chọn ảnh từ máy. Nếu reader hoặc API mô hình không khả dụng, vẫn nhập món thủ công được.
- Khi triển khai công khai, tạo PostgreSQL riêng trên hosting, đặt `DATABASE_URL` trong cấu hình bí mật của dịch vụ app, rồi triển khai Dockerfile ở thư mục gốc repo.
- Nếu dùng Vercel và Supabase, xem [hướng dẫn triển khai Vercel/Supabase](docs/deployment/vercel-supabase.md). Backend dùng PostgreSQL chuẩn qua `DATABASE_URL`; Vercel phục vụ frontend tĩnh và API function cùng origin.

### Luồng hiện có

- Mở trang chủ để chụp/tải ảnh bill và đọc hóa đơn (khi dịch vụ reader được cấu hình), hoặc nhập món thủ công; thêm thành viên và tính phần chia. Hóa đơn được lưu trong PostgreSQL.
- API `POST /api/receipts/:id/allocation/preview` nhận quy tắc `SplitRule` và trả kết quả xem trước. Bộ tính dùng số nguyên đồng, quy tắc phần dư lớn nhất và khóa tên thành viên ổn định; quy tắc `equal`, `by_person`, `exact`, `exclude` được hỗ trợ.
- Phí phục vụ, thuế và giảm giá được phân bổ theo tỷ lệ món hoặc chia đều. API từ chối tổng món, tổng hóa đơn hoặc quy tắc phân bổ không khớp.
- API đầy đủ ở `/api/docs/`.

Lưu kết quả phân bổ và trạng thái thanh toán, link riêng cho thành viên, QR VietQR theo tài khoản thật, và luồng sửa quy tắc từ phản hồi chưa được nối vào ứng dụng. Không nhập thông tin tài khoản thật vào mã nguồn; các mục này cần cấu hình và xác nhận từ nhóm trước khi bật.

## Làm việc với agent

Hướng dẫn dành cho agent nằm trong [`AGENTS.md`](AGENTS.md).
