# **Trợ lý tiền chung của nhóm: agent chia, thu và theo dõi chi phí chung**

Đề xuất đề tài dự thi MoMo Tech Contest 2026

# **Tóm tắt**

Chia chi phí chung là việc lặp lại hằng tuần của nhóm bạn và người ở chung. Đề tài đề xuất một agent nhận ảnh hóa đơn và lời mô tả cách chia, tính phần của từng người, thu tiền qua một đường link kèm mã QR riêng cho từng người, theo dõi ai đã trả và ghi đúng phần chi thật của từng người. Mô hình ngôn ngữ đảm nhận việc đọc và hiểu; mọi con số do mã nguồn tính và kiểm tra. Bản dự thi triển khai phần lõi dưới dạng dịch vụ API, với việc thanh toán được giả lập. Sản phẩm thuộc chủ đề Trợ lý AI, nhóm trợ lý thanh toán và trợ lý tài chính \[1\].

# **1\. Vấn đề**

* Hóa đơn thực tế hiếm khi chia đều: có người không dùng một số món, có người đã ứng trước, có phí phục vụ, thuế và giảm giá. Theo các bài công bố từ 2022 đến 2024, tính năng Chia tiền trong ví chia đều theo số người và yêu cầu nhập tay \[2\], \[3\].  
* Người ứng tiền phải tự tính, tự nhắn từng người và tự dò ai đã trả.  
* Nếu thống kê chi tiêu ghi theo số tiền đã trả, người ứng tiền cho cả nhóm bị ghi mức chi cao hơn phần chi thật, làm sai các phân tích dựa trên số liệu đó \[4\].

# **2\. Giải pháp**

1. Người lập hóa đơn chụp ảnh và mô tả cách chia bằng lời thường, ví dụ: Nam không uống bia, Lan ứng trước 200 nghìn, còn lại chia đều.  
2. Agent đọc hóa đơn, đối chiếu các con số bằng mã nguồn và đánh dấu mức tin cậy cho từng món.  
3. Agent chuyển lời mô tả thành quy tắc chia. Mã nguồn tính phần của từng người và kiểm tra tổng; nếu sai, lỗi cụ thể được gửi lại cho mô hình để sửa.  
4. Hệ thống tạo cho mỗi người một mã định danh thanh toán riêng và một mã QR mang số tiền cùng mã định danh đó. Trong bản dự thi, mã QR và việc tiền về được giả lập.  
5. Khi có tín hiệu tiền về, hệ thống khớp theo mã định danh, cập nhật trạng thái thu tiền của từng người và của cả nhóm.  
6. Mỗi người có số liệu chi tiêu ghi phần chi thật, kể cả người ứng tiền.

# **3\. Phân công giữa mô hình và mã nguồn**

Nguyên tắc: mô hình đề xuất, mã nguồn quyết định con số.

| Thành phần | Do | Cách thực hiện |
| :---- | :---- | :---- |
| Đọc hóa đơn | AI | Mô hình thị giác (Gemini) đọc ảnh hai lần, trả dữ liệu theo schema cố định gồm tên món, số lượng, đơn giá, phí, thuế, giảm giá |
| Kiểm tra chéo hóa đơn | Mã nguồn | Đối chiếu phép cộng giữa các dòng, phí, thuế, giảm giá và tổng in trên hóa đơn. Món nghi ngờ được trả về với mức tin cậy thấp; nếu tổng không khớp, API trả lỗi kèm chi tiết |
| Hiểu cách chia | AI | Chuyển lời mô tả tự do thành quy tắc phân bổ từng món cho từng người. Đầu ra bị khóa theo schema; tên người phải là thành viên của hóa đơn |
| Tính tiền | Mã nguồn | Số nguyên đồng; phân bổ phí phục vụ, thuế, giảm giá theo tỷ lệ; phần dư chia theo phương pháp phần dư lớn nhất để tổng luôn khớp. Mô hình không làm phép tính |
| Kiểm tra phép chia | Mã nguồn | Tổng các phần bằng tổng hóa đơn; không ai âm; không món nào bị tính hai lần hoặc bỏ sót |
| Vòng sửa | AI và mã nguồn | Lỗi cụ thể được gửi lại cho mô hình, tối đa ba vòng; sau đó API trả lỗi 422 kèm danh sách lỗi |
| Chia lại theo phản hồi | AI và mã nguồn | Thành viên gửi phản hồi, mô hình đề xuất quy tắc mới, mã nguồn chặn thay đổi vượt phạm vi (đổi món không liên quan đến người gửi, đổi thành viên, người ứng tiền hoặc cách chia phí) rồi chia lại và kiểm tra |
| Mã QR | Mã nguồn | Mỗi người một mã định danh thanh toán riêng, nội dung QR giả lập mang số tiền và mã định danh |
| Đối soát | Mã nguồn | Khớp tiền về (giả lập) theo mã định danh, cập nhật trạng thái thu tiền cho cả nhóm; mã định danh lạ bị từ chối |
| Thống kê chi tiêu | Mã nguồn | Ghi phần chi thật của từng người, kể cả người ứng tiền, và tự cập nhật sau mỗi lần chia lại |

Ảnh hóa đơn và lời người dùng được coi là dữ liệu không đáng tin: chúng được đặt trong khung dữ liệu riêng khi gửi cho mô hình, đầu ra của mô hình bị khóa theo schema, và mọi thay đổi về số tiền đều phải qua bước kiểm tra bằng mã nguồn. Bước duyệt của người lập hóa đơn trước khi gửi yêu cầu thu tiền là hướng phát triển.

# **4\. Sản phẩm đầu ra và hình thức triển khai**

Bản dự thi là dịch vụ API lõi, chạy bằng Docker hoặc trực tiếp bằng Python; hướng dẫn chạy nằm trong `agent/README.md`.

* **Dịch vụ API lõi (REST, FastAPI):** nhận ảnh hóa đơn kèm mô tả cách chia bằng tiếng Việt; trả dữ liệu món có cấu trúc, bảng phân bổ đã qua kiểm tra, mã định danh và mã QR giả lập cho từng người; hỗ trợ chia lại khi có phản hồi, giả lập tiền về, xem trạng thái thu tiền và thống kê chi tiêu từng người.  
* **Tài liệu API tương tác (OpenAPI / Swagger UI tại `/docs`):** gửi yêu cầu thử với ảnh hóa đơn và kịch bản chia bất kỳ ngay trên trình duyệt khi chạy dịch vụ.  
* **Tình trạng triển khai:** image Docker của dịch vụ đã được đẩy lên kho ECR trong tài khoản Sandbox của đội. Chưa có đường dẫn công khai vì Sandbox không cấp quyền tạo vai trò IAM mà dịch vụ ECS Express Mode yêu cầu (lỗi AccessDenied ở thao tác `iam:GetRole`), còn AWS App Runner không nhận khách hàng mới. Có thể triển khai ngay khi được cấp quyền.  
* **Giao diện web cho người lập hóa đơn và từng thành viên:** nằm trong thiết kế đề xuất, chưa triển khai trong bản dự thi; Swagger UI thay thế để dùng thử.

# **5\. Kiểm chứng**

**Đã thực hiện**

* Chạy toàn bộ luồng bằng mô hình thật (Gemini `gemini-3.5-flash-lite`) trên ảnh hóa đơn thật tại Việt Nam: tạo hóa đơn, đọc món, chia theo mô tả, kiểm tra, chia lại theo phản hồi, giả lập thanh toán, xem trạng thái thu tiền và thống kê chi tiêu. Kịch bản kiểm thử tự động `test_flow.py` báo đạt toàn bộ.  
* Với hóa đơn thử gồm 5 món, tổng 540.000 đồng, ba người chia đều: tổng các phần bằng đúng tổng hóa đơn, không ai âm, chênh lệch làm tròn tối đa 2 đồng mỗi người. Sau phản hồi "không ăn một món", phần của người đó giảm đúng và tổng vẫn khớp.  
* Vòng sửa và các trường hợp lỗi (mô hình trả quy tắc sai, mô hình sai liên tục, mã thanh toán lạ) được kiểm bằng mô hình giả lập: mã nguồn từ chối kết quả sai, gửi lại lỗi cụ thể, và dừng sau ba vòng.  
* Độ ổn định: mô hình bên ngoài từng trả lỗi quá tải và hết hạn mức; dịch vụ thử lại có chờ, có timeout và có thể chuyển sang mô hình dự phòng.

**Chưa thực hiện, là kế hoạch tiếp theo**

* Bộ đo quy mô lớn: 60 đến 100 hóa đơn thật có đáp án soạn trước (có thể bổ sung từ bộ MC-OCR 2021 \[10\]), giữ riêng khoảng 30% số ca chạy một lần; chỉ số gồm độ chính xác đọc món và giá, tỷ lệ chia đúng đến từng đồng, tỷ lệ dòng sai được gắn cờ, số vòng sửa, thời gian và chi phí mỗi lần chia. Số hóa đơn đã chạy hiện chưa đủ để báo cáo các chỉ số này.  
* Đối chứng có và không có bước kiểm tra bằng mã nguồn, và so sánh giữa các mô hình.  
* Đo khả năng chống chỉ thị ẩn trong ảnh hoặc lời mô tả bằng mô hình thật; hiện mới kiểm bằng mô hình giả lập.  
* Thử nghiệm với người dùng cho các bữa ăn thật, đo thời gian từ lúc chụp hóa đơn đến lúc thu đủ tiền so với nhắn tay.

# **6\. Khác biệt so với giải pháp hiện có**

* **So với Chia tiền trong ví \[2\], \[3\]:** chia theo món và theo lời mô tả thay vì chia đều; đọc hóa đơn thay vì nhập tay; ghi phần chi thật.  
* **So với các ứng dụng chia hóa đơn bằng AI \[6\], \[7\], \[8\], \[9\]:** agent đối chiếu số bằng mã nguồn, sửa theo phản hồi của từng người, theo dõi được ai đã trả và nối kết quả với thống kê chi tiêu; việc đo độ chính xác công khai là bước tiếp theo.  
* **Về định hướng:** MoMo mô tả bước tiếp theo của trợ lý là chuyển từ trả lời sang hành động thay người dùng \[5\]. Tạo yêu cầu thu tiền là hành động có rủi ro thấp vì agent không chi tiền của ai, nên phù hợp làm bước đầu.

# **7\. Giới hạn**

* Ví, mã QR và việc tiền về đều là giả lập; sản phẩm chưa tích hợp với ví MoMo. Việc tự động biết tiền đã về và nối với thống kê của Moni là hướng tích hợp.  
* Chưa có giao diện web và chưa có địa chỉ công khai (xem mục 4); dùng thử qua Swagger UI khi chạy cục bộ.  
* Dữ liệu lưu trong bộ nhớ nên mất khi dịch vụ khởi động lại; bản dùng thật cần cơ sở dữ liệu.  
* Chất lượng và độ sẵn sàng phụ thuộc dịch vụ mô hình bên ngoài; trong quá trình thử đã gặp lỗi quá tải và hết hạn mức, có thể làm thời gian phản hồi dài hoặc yêu cầu thất bại.  
* Bước kiểm tra tổng không bắt được lỗi đọc bù trừ nhau (ví dụ sai số lượng nhưng tổng vẫn khớp); hệ thống chỉ gắn mức tin cậy cho từng món và chưa chặn.  
* Chia lại theo phản hồi mới chặn thay đổi sai phạm vi, chưa phát hiện trường hợp mô hình không đổi gì dù phản hồi hợp lệ.  
* Chưa có bước duyệt của người lập hóa đơn, chưa có kiểm soát chi phí theo ngày và giới hạn tần suất cho mô hình.  
* Mô tả về tính năng Chia tiền dựa trên các bài công bố từ 2022 đến 2024, và nhận định về thống kê chi tiêu là suy luận từ mô tả công khai; cả hai cần được xác nhận trên ứng dụng hiện tại.  
* Mỗi lần sử dụng có giá trị nhỏ; tác động đến từ tần suất và số người dùng.  
* Đường link kèm mã QR là hình thức kẻ lừa đảo cũng dùng. Trang trả tiền phải hiện tên người lập hóa đơn và tên chủ tài khoản nhận.  
* Cỡ mẫu kiểm chứng hiện rất nhỏ, chỉ đủ để cho thấy luồng chạy được, chưa đủ để kết luận về độ chính xác.

# **Tài liệu tham khảo**

\[1\] MoMo Tech Contest 2026\. Đề bài. [https\://techday.momo.vn/topic.html](https://techday.momo.vn/topic.html)

\[2\] MoMo. Ra mắt tính năng Chia tiền với QR. [https\://www\.momo.vn/tin-tuc/thong-bao/ra-mat-tinh-nang-chia-tien-voi-qr-nhan-tu-moi-app-6952](https://www.momo.vn/tin-tuc/thong-bao/ra-mat-tinh-nang-chia-tien-voi-qr-nhan-tu-moi-app-6952)

\[3\] MoMo (2022). Tha hồ ăn chơi cùng hội bạn, chia tiền đã có MoMo lo. [https\://www\.momo.vn/tin-tuc/thong-bao/tha-ho-an-choi-cung-hoi-ban-chia-tien-da-co-momo-2965](https://www.momo.vn/tin-tuc/thong-bao/tha-ho-an-choi-cung-hoi-ban-chia-tien-da-co-momo-2965)

\[4\] GenK (09/2026). MoMo AI Moni: lớp trợ thủ tài chính tiếng Việt xuyên suốt ứng dụng. [https\://genk.vn/momo-ai-moni-lop-tro-thu-tai-chinh-tieng-viet-xuyen-suot-ung-dung-ho-tro-giao-dich-24-7-va-bao-mat-99999-do-chinh-xac-16526092913431772.chn](https://genk.vn/momo-ai-moni-lop-tro-thu-tai-chinh-tieng-viet-xuyen-suot-ung-dung-ho-tro-giao-dich-24-7-va-bao-mat-99999-do-chinh-xac-16526092913431772.chn)

\[5\] Brands Vietnam (09/07/2026). Tech Talks: Head of AI & Data MoMo. [https\://www\.brandsvietnam.com/congdong/topic/tech-talks-head-of-ai-data-momo-va-hanh-trinh-dua-ai-tro-thanh-ban-nang-doanh-nghiep](https://www.brandsvietnam.com/congdong/topic/tech-talks-head-of-ai-data-momo-va-hanh-trinh-dua-ai-tro-thanh-ban-nang-doanh-nghiep)

\[6\] ChiaHoaDon. [https\://chiahoadon.com/blog/gioi-thieu-chia-hoa-don](https://chiahoadon.com/blog/gioi-thieu-chia-hoa-don)

\[7\] Share Money. [https\://sharemoney.io.vn/](https://sharemoney.io.vn/)

\[8\] Clust. [https\://joinclust.com/](https://joinclust.com/)

\[9\] Poco Biller (mã nguồn mở). [https\://github.com/huyngo92/poco-biller](https://github.com/huyngo92/poco-biller)

\[10\] Vietnamese Receipts MC-OCR 2021\. [https\://www\.kaggle.com/datasets/domixi1989/vietnamese-receipts-mc-ocr-2021](https://www.kaggle.com/datasets/domixi1989/vietnamese-receipts-mc-ocr-2021)
