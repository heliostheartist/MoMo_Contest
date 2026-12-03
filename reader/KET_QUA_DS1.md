# Kết quả DS1: Đọc hóa đơn

## 1. Kết luận

**Cấu hình chốt (`vote`, bản v7):**
- Claude Haiku 5.5 đọc ảnh 2 lần độc lập; hai lần khác nhau thì đọc lần 3.
- Code đối chiếu phép cộng và tự sửa khi chỉ có đúng một cách làm mọi số khớp.
- Số nào không kiểm được thì hỏi người dùng, và hỏi đúng dòng đó.

**Kết quả trên bộ test khóa, ảnh thật, mỗi bill chạy 3 lần:**

| Bộ test | Đúng tổng | Sai mà không báo: gọi 1 lần, tin luôn | **Sai mà không báo: bản chốt** | Bắt được bill sai | Báo nhầm | USD/bill |
|---|---|---|---|---|---|---|
| **Hóa đơn Việt (MC-OCR, 150 bill)**, nhãn đã soát | 98,4% | 2,0% | **0,0%** | 100% | 5,2%* | 0,0017 |
| Ảnh rõ, có từng dòng món (CORD, 44 bill) | 99,2% | 0,8% | **0,0%** | 100% | 0,0% | 0,0015 |
| Ảnh mờ, chụp vội (CORD làm xấu, 44 bill) | 57,6% | 56,8% | **1,5%** | 97,3% | 3,4% | 0,0022 |

\* 7/9 bill bị báo là phiếu cà thẻ và báo cáo ca, không có danh sách món. Hệ thống hỏi "Tổng có đúng X không?", đúng như thiết kế. Báo nhầm thật khoảng 0,4%.

**Ba điều rút ra:**
1. **Đừng để model sửa số cho khớp.** Đưa model "phép cộng lệch X" để nó sửa thì nó bịa số cho khớp: bill sai mà không báo tăng từ 9,6% lên 20%. Model còn tự thêm dòng "chênh lệch" không có trên bill. Bản chốt không bao giờ gợi ý số. Nó so các lần đọc độc lập, và bắt các dòng model tự thêm.
2. **Giá trị chính nằm ở việc code đối chiếu.** Với ảnh mờ, model nào cũng chỉ đọc đúng khoảng một nửa bill (Sonnet 5.5 không hơn Haiku mà đắt gấp ~13 lần). Khác biệt là bill sai bị bắt để hỏi lại (sai mà không báo: 57% → 1,5%), thay vì người dùng nhận số sai.
3. **Nhãn của bộ dữ liệu công khai cũng sai.** 7/11 bill "sai" trên test MC-OCR thực ra là nhãn gõ nhầm, model đọc đúng. Báo cáo ghi cả số theo nhãn gốc lẫn số đã soát (mục 4).

## 2. Dữ liệu (chỉ ảnh thật)

| Bộ | Nguồn | Nhãn | Dev / test khóa | Đo được gì |
|---|---|---|---|---|
| **MC-OCR 2021** | Hóa đơn Việt Nam chụp bằng điện thoại. Ảnh: [wuiynosuy/Bill_dataset_vietnamese](https://huggingface.co/datasets/wuiynosuy/Bill_dataset_vietnamese); nhãn: [tqhuyen/MC_OCR2021](https://huggingface.co/datasets/tqhuyen/MC_OCR2021) | Người gán, chỉ có **tổng tiền** | 150 / 150 (chọn ngẫu nhiên từ 1.003 bill có nhãn tổng rõ ràng) | Đúng tổng, bắt bill sai trên bill Việt thật |
| **CORD-v2** | [naver-clova-ix/cord-v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2), bộ test, CC-BY-4.0 | Người gán **từng dòng món**, tạm tính, phí, thuế, giảm giá, tổng | 45 / 44 (bỏ 11/100 bill có nhãn tự mâu thuẫn) | Đúng từng dòng; bill có phí phục vụ, thuế, làm tròn |
| **CORD ảnh mờ** | Cùng ảnh và nhãn CORD, làm nhỏ còn 560–760px, mờ, nghiêng, JPEG chất lượng 30–50 | Như CORD | 45 / 44 | Ảnh chụp vội, gửi qua chat |

- Bộ test khóa bằng hash (`test.lock`). Mỗi lần mở khóa ghi vào `runs/test_log.txt`.
- Nhãn MC-OCR được làm sạch có quy tắc trong `tools/mcocr.py`: số có dấu cách ("70 200", "47 . 500"), cùng một số ghi hai lần, nhãn gán nhầm ngày thành tổng.
- Sửa tay có ghi lý do: `data/mcocr/label_fixes.json` (2 bill dev) và `data/mcocr/label_audit_test.json` (7 bill test; nhãn gốc vẫn giữ trong bộ test khóa).
- Bộ giả lập chỉ dùng lúc dựng code, không dùng để chọn cấu hình hay báo cáo, và không đưa vào repo.

## 3. Cách đo

| Chỉ số | Định nghĩa |
|---|---|
| Đúng tổng / đúng hết số tiền | Tổng (và với CORD, mọi dòng có tiền) đúng từng đồng. Bỏ qua dòng 0đ (topping miễn phí, thành phần combo) vì không ảnh hưởng việc chia tiền |
| **Sai mà không báo** | Bill sai nhưng hệ thống nói "khớp". **Chỉ số quan trọng nhất**, vì người dùng sẽ tin và chuyển tiền theo |
| Bắt được bill sai | Trong các bill sai, tỉ lệ được đánh dấu để hỏi lại |
| Báo nhầm | Trong các bill đúng, tỉ lệ bị đánh dấu |
| USD/bill | Giá API Haiku 5.5: 0,10 / 0,50 USD mỗi 1 triệu token vào/ra |

Các chế độ:
- `single`: gọi 1 lần, tin luôn.
- `check`: gọi 1 lần + code đối chiếu.
- `agent`: đối chiếu + gửi lỗi cho model tự sửa. Đã bỏ.
- `vote`: đọc độc lập + đối chiếu. Đây là bản chốt.

## 4. Kết quả đầy đủ trên test (v7)

**MC-OCR, hóa đơn Việt** (150 bill × 3 lần)

| | `single` | `check` | `vote` |
|---|---|---|---|
| Đúng tổng, theo nhãn gốc | 93,6% | 93,6% | 93,8% |
| Đúng tổng, **nhãn đã soát** | 98,0% | 98,0% | 98,4% |
| Sai mà không báo, nhãn đã soát | 2,0% | 0,0% | 0,0% |
| Báo nhầm, nhãn đã soát (gồm hỏi xác nhận phiếu cà thẻ) | 0% | 6,8% | 5,2% |
| USD/bill · thời gian p50 | 0,0008 · 6,2s | 0,0008 · 6,2s | 0,0017 · 6,9s |

Soát 11 bill "sai" theo nhãn gốc:

| Kết quả soát | Số bill | Bill |
|---|---|---|
| **Nhãn gốc sai**, model đọc đúng | 7 | vyosv, bbnco, mjhvf, euhfv, pedoz, udhjy, nazga |
| Model sai, **luôn bị báo** | 2 | zibrj (cột in lệch dòng), aecqi (đọc 6 thành 8) |
| Model sai, `vote` bắt được | 1 | seqfm (nhầm tiền khách đưa thành tổng) |
| Model **tự thêm dòng "chênh lệch"** cho khớp | 1 | kvtrh. Bản v7 đã bắt (quy tắc `ADJ_UNPRINTED`) |

**CORD ảnh rõ** (44 bill × 3 lần): mọi chế độ đúng hết số tiền 99,2%. `check` và `vote` có 0% sai mà không báo và 0% báo nhầm; `single` có 0,8% sai mà không báo.

**CORD ảnh mờ** (44 bill × 3 lần)

| | `single` | `check` | `vote` |
|---|---|---|---|
| Đúng hết số tiền | 43,2% | 43,2% | 43,9% |
| **Sai mà không báo** | **56,8%** | 3,8% | **1,5%** |
| Bắt được bill sai | 0% | 93,4% | 97,3% |
| Báo nhầm | 0% | 0% | 3,4% |
| USD/bill · thời gian p50 | 0,0008 · 8,3s | 0,0008 · 8,3s | 0,0022 · 15,8s |

**Minh bạch về bộ test:** hai quy tắc được thêm sau khi soát lỗi trên test, nên số test v7 có phần lạc quan hơn một bộ test hoàn toàn mới:
- `ADJ_UNPRINTED` (bắt dòng model tự thêm): tìm ra khi soát test MC-OCR. Kiểu lỗi này cũng có trên CORD dev (c007).
- `NO_ITEMS` phải xác nhận: sửa hồi quy của chính bản v5, thấy trên test CORD ảnh mờ.

Số trước hai thay đổi (v4/v5) lưu trong [`results/`](results/) (các file không có `_v7`). Để có con số sạch cho bài nộp, cần một bộ test mới hoàn toàn: bill nhóm tự chụp (mục 7).

## 5. Quá trình cải tiến (trên dev)

| Bản | Thay đổi | Tác dụng |
|---|---|---|
| v1 | Gốc: Haiku 5.5 + đối chiếu | Ảnh mờ: `single` sai mà không báo 53%, `check` 9,6% |
| | Thuế tính trên số sau giảm giá/phí; tổng làm tròn (364.999,68 → 365.000) | Hết báo nhầm ở bill có thuế/làm tròn |
| | Nhãn % bị cắt ("Service 5% +") chỉ là lỗi nhẹ khi tổng đã khớp; code bỏ thuế "đã bao gồm" bị cộng thêm | Báo nhầm ảnh rõ 3,7% → 0% |
| A | Phóng to + tăng tương phản + làm nét ảnh | **Tệ hơn**: 48,9% → 33,3%. Bỏ |
| B | Vòng sửa bằng Sonnet 5.5, gửi kèm chỗ lệch | Đúng hơn (57,8%) nhưng **sai mà không báo 20%** vì bịa số. Bỏ |
| C | Sonnet 5.5 đọc 1 lần | 48,9%, bằng Haiku, đắt ~13 lần. Bỏ |
| D | **Đọc độc lập 2–3 lần, code so** | Sai mà không báo 9,6% → 3,7% |
| v4 | Làm tròn chỉ khi số tính ra lẻ (54.500 khác 54.000 là đọc sai); tạm tính là số duy nhất lệch thì code sửa | Ảnh mờ dev: sai mà không báo 0% |
| v5 | Bill Việt: model chép dòng "Tổng tiền đã giảm"; code chỉ giữ các dòng giảm giá cộng đúng bằng số đó ("KM Masan" của VinMart in để biết, không trừ vào tổng) | Báo nhầm MC-OCR dev 4,3% → 0,4% |
| v6 | `ADJ_UNPRINTED`: dòng model tự thêm "chênh lệch / không có nhãn" bị đánh dấu | Bắt ca kvtrh |
| v7 | Bill không có món luôn hỏi xác nhận tổng (v5 coi là hợp lệ nên ảnh mờ lọt qua: sai mà không báo lên 12%) | Ảnh mờ test: 12,1% → 1,5% |

Bảng các lần chạy test: [`results/`](results/); nhật ký mở khóa test: [`results/test_log.txt`](results/test_log.txt).

## 6. Chi phí, tốc độ, triển khai

- 1.000 bill dùng `vote` tốn khoảng 1,5–2,2 USD theo giá API Haiku 5.5. Rẻ nhất là `check`, khoảng 0,8 USD.
- Hai lần đọc đầu chạy song song, nên thời gian chỉ tăng khi bill khó cần lần đọc thứ 3.
- Thời gian ở trên đo qua Claude CLI trên máy cá nhân (có thời gian khởi động CLI). Gọi API trực tiếp sẽ nhanh hơn.
- **Bản cho giám khảo** phải dùng `RECEIPT_MODEL=anthropic:claude-haiku-5-5` với `ANTHROPIC_API_KEY` trong `.env`. Claude CLI chỉ để đo.
- Trang sửa hóa đơn (`python -m uvicorn receipt.api:app --port 8100`):
  - Tô vàng dòng nghi ngờ và hiện số đọc khác.
  - Đối chiếu lại ngay khi người dùng sửa, bằng cùng code ở server.
  - Nút "Xác nhận đúng" lưu ảnh và số đã xác nhận vào `data/real/`, thành dữ liệu đo.

## 7. Việc còn lại

1. **Bộ test mới hoàn toàn:** 40–60 bill quán ăn/cà phê nhóm tự chụp, gán nhãn bằng trang sửa. Chạy một lần duy nhất để lấy con số nêu trong bài nộp.
2. MC-OCR chỉ có nhãn tổng tiền, và chủ yếu là siêu thị. Từng dòng món trên bill Việt chưa được đo bằng nhãn người; bộ ở việc 1 sẽ bù phần này.
3. Gắn API key cho bản chạy thật và đo lại thời gian khi gọi API trực tiếp.
4. Ảnh quá mờ có thể cho cả 3 lần đọc trùng nhau mà vẫn sai (vd c020: 377.059 so với 377.859). Đây là giới hạn còn lại; ứng dụng nên nhắc người dùng chụp rõ, đủ sáng.
