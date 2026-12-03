# Tài liệu dự án

## Bắt đầu

- [Tổng quan sản phẩm](product/overview.md)
- [Đề xuất sản phẩm](product/proposal.md)

## Cuộc thi

- [Đề bài và thể lệ](contest/brief.md)
- [Yêu cầu sản phẩm và bài nộp](contest/requirements.md)

## Sản phẩm

- [Phân tích quyết định và rủi ro](product/analysis.md)

## Schema

- [Receipt](../schemas/receipt.schema.json): hóa đơn đã đọc từ ảnh
- [SplitRule](../schemas/splitrule.schema.json): quy tắc chia tiền
- [Allocation](../schemas/allocation.schema.json): kết quả phân bổ
- [File mẫu](../schemas/examples/): dữ liệu minh họa cho cả 3 schema

## Kế hoạch

- [Kế hoạch chung](planning/plan.md)
- [SE: nền tảng, tính tiền, thanh toán](planning/team/se.md)
- [DS1: đọc hóa đơn](planning/team/ds1.md)
- [DS2: hiểu cách chia và đánh giá](planning/team/ds2.md)

## Đọc hóa đơn (DS1)

- [Dịch vụ đọc hóa đơn và cách nối với backend](../reader/README.md)
- [Kết quả đo trên ảnh thật](../reader/KET_QUA_DS1.md)

## API

- [Đặc tả OpenAPI](../backend/src/docs/openapi.yaml)
- [Giao diện tài liệu API](../backend/src/docs/index.html) (phục vụ tại `/api/docs/` khi chạy ứng dụng)
- [Hướng dẫn chạy ứng dụng và PostgreSQL](../README.md#chạy-ứng-dụng-cùng-postgresql)
- [Triển khai lên VPS k3s](../deploy/k3s/README.md): bản đang chạy tại https://momo.103-110-33-52.sslip.io
- [Hướng dẫn đăng nhập và deploy lên AWS Sandbox](deployment/aws-sandbox.md)
- [Triển khai Vercel và Supabase](deployment/vercel-supabase.md)
