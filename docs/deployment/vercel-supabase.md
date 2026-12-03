# Triển khai Vercel và Supabase

Ứng dụng dùng PostgreSQL qua thư viện `pg`. Supabase cung cấp PostgreSQL tương thích. Vercel chạy Dockerfile ở repo gốc; container Express phục vụ frontend và API cùng origin.

## Cấu hình Vercel

1. Import repository vào Vercel và giữ **Root Directory** là thư mục gốc repo. Chọn app ở thư mục `/` nếu Vercel hỏi chọn ứng dụng.
2. Thêm biến môi trường cho Production (và Preview nếu cần):
   - `DATABASE_URL`: URI **Transaction pooler** của Supabase (thường dùng cổng `6543` cho Vercel Functions); sao chép nguyên host, user, port và database mà Supabase cấp.
   - `DATABASE_SSL`: `true`.
   - `ANTHROPIC_API_KEY`: API key của Anthropic để dịch vụ đọc bill DS1 gọi mô hình. Đặt trong Environment Variables dạng secret; không đưa vào mã nguồn.
3. Deploy. `vercel.json` chọn Container runtime và Vercel build Dockerfile gốc. Container khởi động Express backend, phục vụ `frontend/public`, và xử lý mọi đường dẫn, gồm cả `/api/...`. Không thêm Vercel Function trong thư mục gốc `api/`; Container là tuyến xử lý duy nhất để các API nhiều cấp như `/api/docs/` và `/api/receipts/:id/allocation/preview` đều vào Express.
4. Image khởi chạy cả backend và dịch vụ reader DS1 trong cùng container. Mở `/api/health/` để kiểm tra backend và `/api/docs/` để xem tài liệu API. Đọc ảnh cần `ANTHROPIC_API_KEY` hợp lệ.

## Cấu hình Supabase

Trong Supabase, mở **Connect → Transaction pooler** để lấy URI. Đây là chế độ phù hợp với các function ngắn hạn; không tự ghép hostname hoặc username vì chúng phụ thuộc project. Thay placeholder mật khẩu bằng database password; nếu mật khẩu có ký tự dành riêng trong URL thì phải URL-encode. Backend dùng `pg` với pool một kết nối mỗi Vercel instance và không dùng prepared statement có tên. Đặt URI trong Vercel Project Settings → Environment Variables dưới tên `DATABASE_URL`; không dùng `NEXT_PUBLIC_` và không đặt trong mã frontend.

Khi container khởi động, backend tự tạo bảng `receipts` và index nếu chưa có. Dữ liệu hóa đơn lưu trong PostgreSQL; frontend hiện không tải ảnh lên storage.

## Giới hạn hiện tại

- Supabase đang chỉ được dùng làm PostgreSQL; chưa dùng Auth, Storage hay Row Level Security.
- API hiện chưa có xác thực, link thành viên riêng, lưu kết quả chia tiền hoặc trạng thái thanh toán. Không đưa dữ liệu hóa đơn nhạy cảm lên môi trường công khai trước khi bổ sung các phần này.
- Khi đổi schema hoặc cần migration có kiểm soát, tạo migration SQL và chạy từ Supabase SQL Editor trước khi deploy thay vì mở rộng khởi tạo tự động trong ứng dụng.
