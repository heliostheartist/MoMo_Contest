# Triển khai lên VPS k3s

App (backend + frontend + bộ đọc hóa đơn DS1, Claude Haiku 5.5, chế độ `vote`) và PostgreSQL chạy trong namespace `momo` trên VPS dùng chung. Link: https://momo.103-110-33-52.sslip.io (Traefik tự cấp chứng chỉ Let's Encrypt).

## Lần đầu

```bash
kubectl apply -f deploy/k3s/momo.yaml
kubectl -n momo create secret generic db --from-literal=POSTGRES_PASSWORD=$(openssl rand -hex 24)
# Key Anthropic: người giữ key tự chạy trên VPS, không commit, không gửi qua chat
kubectl -n momo create secret generic app-env --from-literal=ANTHROPIC_API_KEY=<key>
kubectl -n momo rollout restart deploy/app
```

## Cập nhật bản mới

Chạy từ thư mục gốc repo trên máy có SSH vào VPS. VPS ít đĩa nên build xong thì xóa bản Docker và cache.

```bash
TAG=$(git rev-parse --short HEAD)
git ls-files -z | tar --null -T - -czf - | ssh root@<VPS> "rm -rf /opt/momo/src && mkdir -p /opt/momo/src && tar -xzf - -C /opt/momo/src"
ssh root@<VPS> "cd /opt/momo/src && docker build -t momo-app:$TAG . && docker save momo-app:$TAG | k3s ctr images import - && docker rmi momo-app:$TAG && docker builder prune -af"
ssh root@<VPS> "kubectl -n momo set image deploy/app app=momo-app:$TAG && kubectl -n momo rollout status deploy/app"
```

## Kiểm tra

- `https://momo.103-110-33-52.sslip.io/api/health/`: backend sống.
- `kubectl -n momo logs deploy/app`: log backend và bộ đọc.
- Giới hạn tài nguyên: app 384 MB RAM, PostgreSQL 160 MB RAM và 1 GB đĩa. VPS dùng chung với dự án khác, đừng nâng khi chưa xem `kubectl top nodes`.
