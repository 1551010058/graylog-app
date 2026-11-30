# Hướng dẫn sử dụng

## 1. Đối tác

![Đối tác](img/doi-tac.png)

- **Thêm đối tác**: nhập tên, địa chỉ Graylog (vd `http://10.0.0.1:9000`), tài khoản và mật khẩu. Có nút thử kết nối trước khi lưu.
- **Tìm log**: sang màn hình tìm kiếm của đối tác đó.
- Nút mũi tên: mở Graylog của đối tác trong Chrome. Trên macOS tool tự điền đăng nhập; trên Windows mật khẩu được copy vào clipboard và tự xoá sau 45 giây.
- Nút `…`: sửa hoặc xoá đối tác. Trong form sửa, biểu tượng con mắt hiện mật khẩu đã lưu.

Bản macOS mở được nhiều đối tác cùng lúc bằng tab: dải tab nằm trên cùng cửa sổ, tên tab là tên đối tác đang mở trong tab đó, tab đang xem được tô màu. Nút "＋ Mở thêm đối tác" ở cuối dải tab (hoặc Cmd+T) mở tab mới; Cmd+Shift+] và Cmd+Shift+[ chuyển tab; Cmd+W hoặc nút ✕ đóng tab. Cmd+N mở cửa sổ riêng.

## 2. Tìm log

![Tìm log](img/tim-log.png)

1. **Phạm vi**: chọn một hay nhiều stream, hoặc lọc theo application. Không chọn nghĩa là tất cả stream.
2. **Thời gian**: 15 phút đến 7 ngày, hoặc tuỳ chỉnh từ – đến.
3. **Nội dung**: từ khoá, trace id, hoặc cú pháp Graylog (`field:giá_trị`, `AND` / `OR` viết hoa, cụm từ chính xác đặt trong ngoặc kép). Để trống là xem mọi log.

Dán thẳng link một log của Graylog (`http://10.0.0.1:9000/messages/<index>/<id>`) vào ô nội dung, hoặc vào ô "Tìm đối tác…" ở màn hình Đối tác rồi Enter, cũng được: tool mở toàn bộ trace của log đó trong khoảng 30 phút trước và sau, bỏ qua phạm vi và thời gian đang chọn. Link của đối tác khác cũng được: tool tự chuyển sang đối tác có cùng địa chỉ Graylog.

Cột bên phải giữ các lần tìm và các hội thoại AI gần đây trong 30 ngày.

## 3. Kết quả

Kết quả có ba tab.

### Theo trace

![Theo trace](img/trace.png)

Mỗi dòng bên trái là một lượt gọi (một trace id) kèm kết quả cuối, số log và thời lượng. Chọn một trace để xem từng bước bên phải; bấm một bước để xem URL, header, request body và response. Lọc được theo "Có lỗi" / "Cảnh báo".

Trace không thành công được ghi là "Nghiệp vụ từ chối" (status `BUSINESS_ERROR`: hệ thống chạy đúng luồng và từ chối yêu cầu) hoặc "Lỗi kỹ thuật" (status `ERROR`), kèm dòng "Lỗi đầu tiên: (bước) — (lý do)". Mở trace ra có khung tóm tắt lỗi đầu tiên, lý do hệ thống ghi và phân loại; bấm khung để tới log đó. Lỗi đầu tiên là log lỗi sớm nhất của trace: điểm bắt đầu điều tra, chưa chắc là nguyên nhân gốc; lý do lấy từ `message`, `toastMessage` hoặc `errorReason` trong response, không có thì lấy exception.

- **Bấm một giá trị trong JSON** (chuỗi hoặc số ở tab Request, Response, JSON): chọn "Tìm theo giá trị này", "Thêm vào bộ lọc" (từ khoá đang tìm AND giá trị) hoặc "Loại trừ" (AND NOT giá trị). Tool tìm lại trên Graylog trong cùng phạm vi và thời gian.
- **Vì sao lỗi?**: với trace không thành công, nút "Phân tích" đổi thành "Vì sao lỗi?" và AI trả lời theo 4 phần: điều đã quan sát được, nguyên nhân nghi ngờ, log làm bằng chứng, bước kiểm tra tiếp theo.
- Request và Response dạng JSON luôn được xuống dòng, thụt lề, kể cả khi log bị cắt giữa chừng nên không còn là JSON hợp lệ; bản gốc nằm ở tab Raw.
- **Copy báo cáo**: copy bản tóm tắt trace (môi trường, thời gian, trace ID, các bước, kết quả thực tế, link log Graylog) để dán vào ticket.
- **Copy cURL** (trong chi tiết một log API): copy request thành lệnh `curl`, dán vào Postman bằng Import. Header trong log được ghi nguyên, kể cả `authorization`; chỉ bỏ các header do proxy sinh ra (`content-length`, `host`, `accept-encoding`, `forwarded`, `x-forwarded-*`, `x-real-ip`). Khi kết quả có từ hai application trở lên, mỗi trace ghi tên application của nó, và ô "Mọi application" cạnh số đếm cho xem riêng một application trong số log đã tải.

Mỗi lần tìm tải 500 bản ghi mới nhất; nếu còn nhiều hơn, tool tải thêm 500 bản ghi có trace ID mới nhất để log lẻ của một service không che hết trace của service khác, và ghi chú cuối trang cho biết đang xem một phần. Các log còn thiếu của những trace đang hiện được tìm thêm trong khoảng 30 phút trước và sau khoảng thời gian đã chọn.

Tool nhận log API theo khuôn sau (các service ghi log khác khuôn vẫn hiện ở tab "Tất cả log"):

```
== INFO API ==
Trace ID: …
Step: …
URL: POST http://…
Description: …
Headers: …
Request Body: …
Duration: … ms
Status: SUCCESS | BUSINESS_ERROR | ERROR
Response: …
```

### Tất cả log

Mọi log theo thứ tự thời gian, kể cả log không thuộc trace nào.

### Dashboard

![Dashboard](img/dashboard.png)

Số liệu do Graylog đếm trên toàn bộ phạm vi đang chọn, không phải chỉ trên các log đã tải.

- **Câu kết luận** ở đầu: số lượt gọi lỗi kỹ thuật và bị nghiệp vụ từ chối, lỗi gần nhất lúc nào, lỗi nhiều nhất (bấm để mở các log đó); không có lỗi thì ghi "Chưa ghi nhận lỗi trong log đã nhận". Kết luận chỉ dựa trên log: service ngừng gửi log thì không hiện ở đây.
- **Theo application**: hiện khi có từ hai application trở lên. Bấm một application để xem riêng biểu đồ và bảng API của nó.
- **Status**: bấm một status để chỉ xem các API có status đó.
- **Lỗi là gì**: biểu đồ tròn và danh sách 10 loại lỗi nhiều nhất, mỗi loại kèm application và API bị nhiều nhất (rê chuột vào dòng đó để xem 5 nơi bị nhiều nhất, kèm số lần và lần gần nhất). Lỗi được gộp theo câu báo lỗi trong response (`message`, `toastMessage` hoặc `errorReason`); lỗi không có response thì gộp theo tên exception. Bấm một dòng để mở các log đó. Phần này cần field `response_body` / `api_exception`, tức chỉ có với log theo khuôn `api_status`.
- **Theo API**: bấm tiêu đề cột để sắp xếp; bấm thêm cột khác để sắp xếp tiếp trên kết quả đang có (số nhỏ cạnh mũi tên là thứ tự bấm); "Bỏ sắp xếp" để về mặc định. Bấm tên API hoặc một con số để mở các log tương ứng, rồi "← Quay lại Dashboard" để về đúng trạng thái trước đó.
- **Ngưỡng chậm**: chọn sẵn từ 200 ms đến 10 giây, hoặc tự nhập số ms. Cột cuối đếm số call có `duration_ms` từ ngưỡng đó trở lên.

Dashboard đếm theo các field `api_status`, `url_path`, `application`, `duration_ms`. Nếu phạm vi đang xem không có log nào mang `api_status`, tool tự dò field khác đang có log để thay:

| Vai | Thứ tự dò |
|---|---|
| Status | `http_status`, `http_status_code`, `status_code`, `http_response_code`, `response_code`, `response_status`, `status`, `level` |
| API | `request_path`, `http_path`, `path`, `uri`, `request_uri`, `url`, `endpoint`, `logger_name`, `source` |
| Application | `app`, `service`, `service_name`, `app_name`, `container_name`, `facility`, `source` |
| Thời gian xử lý | `took_ms`, `elapsed_ms`, `response_time_ms`, `duration`, `response_time`, `request_time` |

Khi đó status được gộp về ba nhóm: mã HTTP 5xx (hoặc `level` 0–3) là Error, 4xx (hoặc `level` 4, tức cảnh báo) là Business error, còn lại là Success. Graylog chỉ có `level` và `source` thì Dashboard thành bảng đếm log theo mức độ và theo máy gửi log.

"Làm mới" tải lại số liệu; "Tự động" làm mới theo chu kỳ. Để app treo quá 30 phút thì tự lấy dữ liệu mới (tab đang ẩn thì lấy ngay khi mở lại).

Trong app macOS, bấm Cmd+F để tìm chữ: đang mở "Chi tiết log" thì tìm trong đó, không thì tìm cả trang. Enter / Shift+Enter nhảy tới kết quả sau / trước, Esc để đóng. Ba nút trong ô tìm: `Aa` phân biệt hoa thường, `ab` khớp nguyên từ, `.*` tìm bằng regex. Khối JSON đang thu gọn thì không tìm tới, mở ra rồi Enter lại. (Bản chạy trong trình duyệt dùng Ctrl+F sẵn có.)

## 4. Phân tích với AI

Mặc định dùng Claude: cần cài [`claude`](https://claude.com/claude-code) và [`uv`](https://docs.astral.sh/uv/). Đổi nhà cung cấp trong hộp cài đặt: app macOS mở bằng menu Graylog > Settings… (Cmd+,), bản chạy trong trình duyệt bấm nút bánh răng góc trên bên phải:

| Lựa chọn | Cần có trên máy |
|---|---|
| Claude | lệnh `claude` (Claude Code) đã đăng nhập |
| OpenAI | lệnh `codex` (Codex CLI) đã đăng nhập |
| Gemini | lệnh `gemini` (Gemini CLI) đã đăng nhập |
| Tuỳ chỉnh | một lệnh bất kỳ nhận câu hỏi ở stdin và in câu trả lời ra stdout, vd `ollama run llama3` |

Hộp cài đặt (trên macOS mở được bằng menu Graylog → Settings…, ⌘,) còn có lựa chọn giao diện Sáng / Tối / Theo hệ thống. Hộp cài đặt cho biết lệnh của từng nhà đã cài chưa và hiện sẵn lệnh cài, lệnh đăng nhập. "Lưu và kiểm tra" lưu lựa chọn rồi hỏi thử một câu thật. App không giữ API key nào. Chỉ Claude nối được phiên cũ khi hỏi tiếp; các lựa chọn khác nhận lại phần cuối hội thoại trong mỗi câu hỏi. Lệnh tuỳ chỉnh không tự truy vấn Graylog, chỉ đọc log app gửi kèm. OpenAI và Gemini chưa được thử trên máy thật.

Với Claude, hộp cài đặt có ô chọn "Model": Sonnet (mặc định, nhanh và tốn ít token), Haiku (tốn ít token nhất, phân tích nông hơn), Opus (kỹ hơn, chậm và tốn hơn Sonnet), Fable (mạnh nhất, chậm và tốn nhất) hoặc model mặc định của Claude Code (theo cài đặt Claude Code trên máy). Chọn xong bấm "Lưu và kiểm tra". Đổi nhanh ngay trong hội thoại: gõ `/model` vào ô chat rồi chọn trong danh sách; model mới áp dụng từ câu kế tiếp.

Ở màn hình Log Explorer, nút ngôi sao ☆ trên thanh trên cùng lưu phạm vi đang xem (các stream hoặc app, khoảng thời gian) cùng câu tìm vào Ưa thích; bấm lần nữa (★) để gỡ. Nút "Ưa thích (n)" bên cạnh mở danh sách đã lưu, bấm một mục là tìm lại ngay. Nút ✕ cạnh mỗi mục gỡ mục đó khỏi Ưa thích. Danh sách này cũng hiện ở cột phải của trang chọn phạm vi và không tự xoá sau 30 ngày.

Ở màn hình Log Explorer, khi đối tác đang xem đã có hội thoại AI, thanh trên cùng hiện nút "💬 Chat gần nhất" để mở lại hội thoại mới nhất.

Bấm "Phân tích với AI" hoặc nút "Phân tích" trên một trace rồi đặt câu hỏi. Khi trace là một đơn hàng hoặc giỏ hàng, câu trả lời mở đầu bằng mục "Đơn hàng": mua gì, số lượng, đơn giá, khuyến mãi, tổng tiền. Bản macOS hiện thông báo khi AI trả lời xong (cần cho phép thông báo của Graylog trong System Settings); bản chạy trong trình duyệt báo bằng thông báo của trình duyệt nếu được cho phép. Nội dung log được gửi lên nhà cung cấp AI đang chọn; số điện thoại, CCCD và các dữ liệu tương tự được che trước khi gửi.

Khi hỏi tiếp trong hội thoại, có thể đính kèm hình hoặc file: bấm 📎, dán hình (Cmd/Ctrl+V) hoặc kéo thả vào ô nhập. Tối đa 5 file mỗi câu, mỗi file 10 MB. File đính kèm được gửi nguyên vẹn lên AI, không che dữ liệu, và được lưu trong `~/.config/gl/ask/att/` cho tới khi hội thoại hết hạn 30 ngày.

## 5. Bảo mật

- Mật khẩu chỉ nằm trong Keychain / Credential Manager.
- Giao diện là một server chỉ nghe trên `127.0.0.1`, cổng ngẫu nhiên, đường dẫn có mã ngẫu nhiên đổi mỗi lần mở.
- Nếu Graylog chạy `http://`, tài khoản và mật khẩu đi trên mạng không mã hoá — nên dùng https hoặc VPN.
- `~/.config/gl/` chứa địa chỉ nội bộ, lịch sử tìm kiếm và hội thoại AI; không chia sẻ thư mục này.

## 6. Cập nhật

Lúc mở và mỗi 6 giờ, app hỏi GitHub (`api.github.com`) xem có bản phát hành nào số lớn hơn bản đang chạy không (số bản đang chạy nằm ở góc hộp cài đặt). Có thì góc dưới bên phải hiện thẻ "Có bản mới" và nút bánh răng có chấm đỏ; bấm "Cập nhật" để app tự tải đúng bản đó, cài và mở lại. Nếu đang có câu AI trả lời dở, app hỏi lại trước vì cập nhật sẽ dừng câu đó. Dữ liệu trong `~/.config/gl/` và mật khẩu đã lưu không bị đụng tới. Việc này cần lệnh [`uv`](https://docs.astral.sh/uv/); không có thì làm tay:

```
uv tool install --reinstall git+https://github.com/1551010058/graylog-app
graylog-app
```
