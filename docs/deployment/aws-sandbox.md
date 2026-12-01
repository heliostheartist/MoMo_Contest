# Deploy lên AWS Sandbox bằng ECS Express Mode

Trạng thái hiện tại: app chạy local bằng Docker Compose; tài khoản đã mở được màn hình ECS Express Mode. Chưa có container image trong ECR, PostgreSQL trên AWS hay URL public. Không tạo tài nguyên trước khi xác nhận đúng Region Sandbox. ECS Express Mode tự tạo hạ tầng cho app và có thể phát sinh phí Fargate, load balancer, log và truyền dữ liệu.

## 1. Chuẩn bị mã nguồn

Từ thư mục gốc repo, đóng gói các file cần để build image (không gồm `.git`, `node_modules`, file bí mật hoặc PDF):

```bash
zip -r /tmp/momo-contest-deploy.zip Dockerfile backend frontend schemas aws -x '*/node_modules/*'
```

Đã chuẩn bị gói hiện tại tại `/tmp/momo-contest-deploy.zip`. Nếu mã nguồn đổi trước khi upload, tạo lại gói bằng lệnh trên.

## 2. Build image và đẩy lên ECR bằng CloudShell

1. Trong AWS Console, chọn Region chạy ứng dụng theo thông tin ban tổ chức. Region `us-east-1` dùng để đăng nhập IAM Identity Center không nhất thiết là Region chạy app.
2. Mở **CloudShell** từ thanh dưới cùng. Chọn **Actions → Upload file**, tải `/tmp/momo-contest-deploy.zip` lên.
3. Trong CloudShell, chạy:

```bash
mkdir -p ~/momo-contest && cd ~/momo-contest
unzip -o ~/momo-contest-deploy.zip
```

4. Đặt Region đúng theo Sandbox và kiểm tra danh tính AWS/quyền ECR (thay Region nếu ban tổ chức chỉ định khác):

```bash
TASK_AWS_REGION=us-east-1
aws sts get-caller-identity
aws ecr describe-repositories --region "$TASK_AWS_REGION"
```

Ví dụ trên khớp Region N. Virginia đang chọn trong ảnh Console. Chỉ dùng nếu Region này được ban tổ chức cho phép; nếu họ yêu cầu Sydney, đổi thành `ap-southeast-2`. Nếu lệnh báo `AccessDenied`, cần ban tổ chức cấp quyền ECR; không tạo access key.

5. Từ thư mục đã giải nén, chạy script để tạo ECR repository nếu chưa có, build image và push:

```bash
bash aws/push-image-to-ecr.sh "$TASK_AWS_REGION"
```

Ghi lại dòng **Image URI** cuối cùng để điền vào ECS Express Mode. CloudShell hỗ trợ build Docker image và push lên ECR, nhưng cần quyền ECR tương ứng.

## 3. PostgreSQL là điều kiện để app khởi động

Backend yêu cầu `DATABASE_URL` và tự tạo bảng `receipts` khi khởi động. PostgreSQL trong `docker-compose.yml` chỉ chạy local; ECS Express Mode không tự chuyển database đó lên AWS.

Trước khi tạo ECS service, cần PostgreSQL có thể truy cập riêng tư từ service (ví dụ RDS PostgreSQL cùng Region/VPC), rồi đặt `DATABASE_URL` và `DATABASE_SSL` trong cấu hình container. Không mở cổng database ra Internet. Nếu RDS hoặc networking báo `AccessDenied`, dừng và nhờ ban tổ chức cấp quyền.

## 4. Tạo ECS Express Mode service

Sau khi có Image URI và PostgreSQL:

1. Mở **ECS → Express Mode** ở Region đã chọn.
2. Điền **Image URI** từ ECR; chọn architecture `x86_64`.
3. Dùng tên service `momo-contest`; container port `3000`; health check path `/api/health`.
4. Đặt environment variables `PORT=3000`, `DATABASE_URL=...`, và `DATABASE_SSL=true` nếu PostgreSQL yêu cầu TLS. Mật khẩu chỉ nhập trực tiếp trong Console, không lưu trong repo hoặc gửi qua chat.
5. Chọn task execution role và infrastructure role theo chính sách Sandbox. Nếu chọn **Create new role**, thao tác này sẽ tạo quyền IAM mới.
6. Kiểm tra kỹ phần resources/costs rồi chọn **Create**. Thao tác này tạo Fargate service cùng hạ tầng truy cập công khai và có thể tính phí.
7. Khi trạng thái service là `ACTIVE`, dùng URL được cấp để mở `/api/health` và `/api/docs/`.

Tài liệu AWS: [ECS Express Mode](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-overview.html), [build/push image từ CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/tutorial-docker-cli.html).
