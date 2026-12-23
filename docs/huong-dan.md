# Hướng dẫn sử dụng

## 1. Đối tác

![Đối tác](img/doi-tac.png)

- **Thêm đối tác**: nhập tên, địa chỉ Graylog (vd `http://10.0.0.1:9000`), tài khoản và mật khẩu. Có nút thử kết nối trước khi lưu.
- Bấm tên một đối tác: sang màn hình Tra log của đối tác đó. Đổi đối tác bằng tên ở thanh trên cùng, cạnh chữ Graylog.
- Nút mũi tên: mở Graylog của đối tác trong Chrome. Trên macOS tool tự điền đăng nhập; trên Windows mật khẩu được copy vào clipboard và tự xoá sau 45 giây.
- Nút `…`: sửa hoặc xoá đối tác. Trong form sửa, biểu tượng con mắt hiện mật khẩu đã lưu.

Bản macOS mở được nhiều đối tác cùng lúc bằng tab: dải tab nằm trên cùng cửa sổ, tên tab ghi "Log" hoặc "AI" kèm tên đối tác đang mở trong tab đó, tab đang xem được tô màu. Nút "＋ Mở thêm đối tác" ở cuối dải tab (hoặc Cmd+T) mở tab mới; Cmd+Shift+] và Cmd+Shift+[ chuyển tab; Cmd+W hoặc nút ✕ đóng tab. Cmd+N mở cửa sổ riêng.

Thanh trên cùng có bốn mục, dùng chung cho đối tác đang chọn: **Tra log**, **Dashboard**, **Đã lưu**, **Hội thoại AI**.

## 2. Tra log

![Tra log](img/tim-log.png)

1. **Nội dung**: trace ID, từ khoá, link Graylog hoặc cú pháp Graylog (`field:giá_trị`, `AND` / `OR` viết hoa, cụm từ chính xác đặt trong ngoặc kép; bấm "Cú pháp" để xem ví dụ). Để trống là xem mọi log.
2. **Dịch vụ**: mặc định là mọi dịch vụ. Bấm "Mọi dịch vụ" hoặc "Bộ lọc nâng cao" để chọn một hay nhiều stream, hoặc lọc theo application.
3. **Thời gian**: 15 phút đến 7 ngày, hoặc tuỳ chỉnh từ – đến.

Dán một ID đầy đủ thì có thêm nút "Tìm trên mọi dịch vụ": bỏ qua phạm vi đang chọn và gom cả luồng của ID đó.

Dán thẳng link một log của Graylog (`http://10.0.0.1:9000/messages/<index>/<id>`) vào ô nội dung, hoặc vào ô "Tìm đối tác…" ở màn hình Đối tác rồi Enter, cũng được: tool mở toàn bộ trace của log đó trong khoảng 30 phút trước và sau, bỏ qua phạm vi và thời gian đang chọn. Link của đối tác khác cũng được: tool tự chuyển sang đối tác có cùng địa chỉ Graylog.

Bên dưới là các lần tìm và hội thoại AI gần đây (giữ 30 ngày) cùng các bộ lọc đã lưu.

### Dán trace ID hoặc cả đoạn có ID

Dán trace ID, lệnh cURL, tin nhắn hay JSON vào ô tìm: app nhận ra ID bên trong và hiện một khung ngay dưới ô. Enter mở thẳng Cây API của request đó, tìm trên mọi dịch vụ; khoảng "1 giờ qua"… không có thì tự tìm rộng tới 30 ngày (khoảng từ – đến do bạn chọn thì giữ nguyên). Đoạn dán có mã chứng từ thì khung có thêm dòng mở Hành trình của mã đó.

Muốn tìm đúng chữ vừa dán thì bấm "Tìm nguyên văn", hoặc Esc rồi Enter. Câu viết theo cú pháp Graylog (`field:giá_trị`, AND / OR) thì tìm như bình thường.

## 3. Kết quả

![Kết quả tìm kiếm](img/ket-qua.png)

Mỗi dòng ở tab "Theo request" là một request (một trace ID): API, trạng thái, thời lượng, số dịch vụ đi qua và số log lỗi. Lọc được theo trạng thái và thời lượng. Tab "Tất cả log" liệt kê mọi log theo thời gian, kể cả log không thuộc trace nào.

- Bấm **tên API** để mở chi tiết request. Tool tự lấy đủ log của request đó trong đúng các dịch vụ đang chọn.
- Bấm **Xem luồng** để tìm đúng ID đó trên mọi dịch vụ của đối tác trong khoảng thời gian đã chọn. Dùng khi đang giới hạn theo một dịch vụ, hoặc khi dòng ghi "Chưa đủ log" / "Thiếu log đầu vào".
- Nút `•••` ở thanh trên cùng có thêm: lọc theo dịch vụ, số log đã tải, chu kỳ tự làm mới.

### Hành trình của một mã chứng từ

Gõ đúng một mã (ví dụ `QT-DEMO-2612-00005`) thì kết quả có thêm tab **Hành trình** và mở sẵn tab này: mọi request có nhắc tới mã, trên mọi dịch vụ, theo thứ tự thời gian. Thời gian tương đối ("1 giờ qua"…) thì tab này luôn tìm 30 ngày để có đủ từ lúc tạo; tự chọn khoảng từ – đến thì tìm đúng khoảng đó.

- Mặc định chỉ hiện các thao tác (tạo, thêm, gửi, in…) và mọi bước lỗi; các lượt chỉ xem được ẩn, bấm "hiện" hoặc "Tất cả" để xem. Tên thao tác suy từ đường dẫn API, từ lạ thì hiện nguyên đường dẫn.
- Bấm một bước để xem lý do, người làm, cửa hàng; "Mở request này" vào Cây API, lùi lại thì về đúng bước đang xem.
- Lọc theo người, theo lỗi, theo bước chậm; "Copy" lấy danh sách đang hiện để dán vào ticket.

### Chi tiết request

![Chi tiết request](img/trace.png)

- **Cây API**: API nào gọi API nào, kèm thanh thời gian và thời lượng. Quan hệ cha – con lấy từ parent span trong log. Log không có span thì tool suy ra từ chiều của request (đi vào service hay gọi ra ngoài), đường dẫn đích và khoảng thời gian, và đánh dấu `≈`; không đủ căn cứ thì ghi "Chưa rõ cha" chứ không đoán.
- **Chậm ở đâu**: dưới thời lượng của mỗi API là "Duration", phần thời gian riêng của nó, đã trừ các API con (thời lượng cha đã gồm con nên không cộng lại). Rê chuột vào dòng để xem đó là phần service tự xử lý (gồm cả DB và lời gọi không có log), phần đường truyền giữa bên gọi và bên nhận, hay phần chờ một service không có log trong phạm vi đang xem. Chỗ lâu nhất được tô vàng và ghi ở dòng trên cây.
- **Tìm chỗ chậm** (có trên dòng của từng API vượt ngưỡng chậm, bấm được nhiều API cùng lúc): lần theo riêng API đó trên mọi dịch vụ, từ log cùng Trace ID, sang log cùng mã chứng từ trong đường dẫn hoặc request body (ví dụ `QT-…`), rồi sang log cùng guid / requestId mà các log đó nhắc tới. Tool gom mọi thời lượng ghi trong log (API, gateway, dạng `render=5150ms`), xếp từ lớn tới nhỏ và chỉ ra chỗ sâu nhất còn chiếm từ nửa thời gian trở lên, kèm các log lỗi liên quan. Kết quả xổ ngay dưới dòng API đó, bấm dòng đầu khung để thu gọn hoặc mở lại mà không phải tìm lại; bấm một dòng để mở log đó trong khung Chi tiết bước (Request, Response, Headers, Raw, Tổng quan), nút ‹ › đi qua từng mốc. Log chỉ có một dòng thì khung này gom thêm từ các log cùng guid: tab Thông số tách từng giá trị cho dễ đọc, Request / Response lấy từ log của bên gọi sang, và lỗi liên quan hiện ở ô đỏ. Log gateway không có body nên Request và Response để trống. Log cùng mã nhưng mang Trace ID khác được bỏ qua. Service không ghi thời lượng vào log thì tool không biết được bên trong nó chậm ở đâu. Các API chạy song song cùng lúc có thể lẫn mốc của nhau.
- **Timeline** xếp theo lúc bắt đầu, **Danh sách** xếp theo lúc ghi log. Service ghi log khi API chạy xong, nên trong Danh sách API chính nằm cuối; Step (#) cũng là thứ tự xong, không phải thứ tự gọi. Log không phải API nằm ở "Xem thêm … log khác".
- **Chi tiết bước** (bên phải): bấm một bước để xem Request, Response, Headers, Raw và Tổng quan.
- **Log gốc**: mọi field của bản ghi đó từ Graylog.
- **Log lân cận**: các log trước và sau bản ghi đang chọn (±5 giây, ±30 giây hoặc ±1 phút), cùng service, cùng thread hoặc mọi service. Danh sách này có thể gồm log của request khác.
- **Bấm một giá trị trong JSON** (chuỗi hoặc số): chọn "Tìm theo giá trị này", "Thêm vào bộ lọc" (từ khoá đang tìm AND giá trị) hoặc "Loại trừ" (AND NOT giá trị). Tool tìm lại trên Graylog trong cùng phạm vi và thời gian.
- **Sao chép báo cáo**: copy bản tóm tắt trace (môi trường, thời gian, trace ID, các bước, kết quả thực tế, link log Graylog) để dán vào ticket.
- **Copy cURL**: copy request thành lệnh `curl`, dán vào Postman bằng Import. Header trong log được ghi nguyên, kể cả `authorization`; chỉ bỏ các header do proxy sinh ra (`content-length`, `host`, `accept-encoding`, `forwarded`, `x-forwarded-*`, `x-real-ip`).
- **Phân tích trace** và **Phân tích bước**: mở Hội thoại AI với câu hỏi soạn sẵn. Trace lỗi thì AI trả lời theo 4 phần: điều đã quan sát được, nguyên nhân nghi ngờ, log làm bằng chứng, bước kiểm tra tiếp theo.

Status `BUSINESS_ERROR` nghĩa là hệ thống chạy đúng luồng và từ chối yêu cầu; `ERROR` là lỗi kỹ thuật. Lỗi đầu tiên là log lỗi sớm nhất của trace: điểm bắt đầu điều tra, chưa chắc là nguyên nhân gốc.

Request và Response dạng JSON luôn được xuống dòng, thụt lề, kể cả khi log bị cắt giữa chừng nên không còn là JSON hợp lệ; bản gốc nằm ở tab Raw. JSON nằm trong chuỗi hoặc đứng sau một đoạn chữ (`(return) …ResponseEntity: [{…}]`, `HTTP 200 {…}`) cũng được bung ra. Chuỗi dài hơn 3.000 ký tự (HTML, base64) chỉ hiện đoạn đầu; nút Copy vẫn lấy đủ.

Mỗi lần tìm tải 500 bản ghi mới nhất, nên kết quả có thể chỉ là một phần; khi đó trang có ghi chú. "Xem luồng" đọc tối đa 8 trang, mỗi trang 500 bản ghi; chạm giới hạn thì tool báo để bạn thu hẹp thời gian.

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

### Dashboard

![Dashboard](img/dashboard.png)

Số liệu do Graylog đếm trên toàn bộ phạm vi đang chọn, không phải chỉ trên các log đã tải.

- **Câu kết luận**: số lượt gọi lỗi kỹ thuật và bị nghiệp vụ từ chối, lỗi gần nhất lúc nào, lỗi nhiều nhất (bấm để mở các log đó); không có lỗi thì ghi "Chưa ghi nhận lỗi trong log đã nhận". Kết luận chỉ dựa trên log: service ngừng gửi log thì không hiện ở đây.
- **Theo application**: hiện khi có từ hai application trở lên. Bấm một application để xem riêng biểu đồ và bảng API của nó.
- **Status**: bấm một status để chỉ xem các API có status đó.
- **Lỗi là gì**: biểu đồ tròn và danh sách 10 loại lỗi nhiều nhất, mỗi loại kèm application và API bị nhiều nhất (rê chuột vào dòng đó để xem 5 nơi bị nhiều nhất, kèm số lần và lần gần nhất). Lỗi được gộp theo câu báo lỗi trong response (`message`, `toastMessage` hoặc `errorReason`); lỗi không có response thì gộp theo tên exception. Bấm một dòng để mở các log đó. Phần này cần field `response_body` / `api_exception`, tức chỉ có với log theo khuôn `api_status`.
- **Theo API**: bấm "Chi tiết" để hiện thêm các cột lỗi nghiệp vụ, lỗi kỹ thuật, % lỗi và lần gần nhất; bấm tiêu đề cột để sắp xếp; bấm thêm cột khác để sắp xếp tiếp trên kết quả đang có (số nhỏ cạnh mũi tên là thứ tự bấm); "Bỏ sắp xếp" để về mặc định. Bấm tên API hoặc một con số để mở các log tương ứng, rồi "← Quay lại Dashboard" để về đúng trạng thái trước đó.
- **Ngưỡng chậm**: chọn sẵn từ 200 ms đến 10 giây, hoặc tự nhập số ms. Cột "Log chậm" đếm số log có `duration_ms` từ ngưỡng đó trở lên.

Dashboard đếm theo các field `api_status`, `url_path`, `application`, `duration_ms`. Nếu phạm vi đang xem không có log nào mang `api_status`, tool tự dò field khác đang có log để thay:

| Vai | Thứ tự dò |
|---|---|
| Status | `http_status`, `http_status_code`, `status_code`, `http_response_code`, `response_code`, `response_status`, `status`, `level` |
| API | `request_path`, `http_path`, `path`, `uri`, `request_uri`, `url`, `endpoint`, `logger_name`, `source` |
| Application | `app`, `service`, `service_name`, `app_name`, `container_name`, `facility`, `source` |
| Thời gian xử lý | `took_ms`, `elapsed_ms`, `response_time_ms`, `duration`, `response_time`, `request_time` |

Khi đó status được gộp về ba nhóm: mã HTTP 5xx (hoặc `level` 0–3) là Error, 4xx (hoặc `level` 4, tức cảnh báo) là Business error, còn lại là Success. Graylog chỉ có `level` và `source` thì Dashboard thành bảng đếm log theo mức độ và theo máy gửi log.

"Làm mới" tải lại số liệu; "Tự động" làm mới theo chu kỳ. Để app treo quá 30 phút thì tự lấy dữ liệu mới (tab đang ẩn thì lấy ngay khi mở lại).

Trong app macOS, hai nút hông của chuột (hoặc Cmd+[ và Cmd+]) để lùi / tới giữa các màn hình như trình duyệt.

Trong app macOS, bấm Cmd+F để tìm chữ: đang mở "Chi tiết bước" thì tìm trong đó, không thì tìm cả trang. Enter / Shift+Enter nhảy tới kết quả sau / trước, Esc để đóng. Ba nút trong ô tìm: `Aa` phân biệt hoa thường, `ab` khớp nguyên từ, `.*` tìm bằng regex. Khối JSON đang thu gọn thì không tìm tới, mở ra rồi Enter lại. (Bản chạy trong trình duyệt dùng Ctrl+F sẵn có.)

## 4. Phân tích với AI

Mặc định dùng Claude: cần cài [`claude`](https://claude.com/claude-code) và [`uv`](https://docs.astral.sh/uv/). Đổi nhà cung cấp trong hộp cài đặt: app macOS mở bằng menu Graylog > Settings… (Cmd+,), bản chạy trong trình duyệt bấm nút bánh răng góc trên bên phải:

| Lựa chọn | Cần có trên máy |
|---|---|
| Claude | lệnh `claude` (Claude Code) đã đăng nhập |
| OpenAI | lệnh `codex` (Codex CLI) đã đăng nhập |
| Gemini | lệnh `gemini` (Gemini CLI) đã đăng nhập |
| Tuỳ chỉnh | một lệnh bất kỳ nhận câu hỏi ở stdin và in câu trả lời ra stdout, vd `ollama run llama3` |

Hộp cài đặt (trên macOS mở được bằng menu Graylog → Settings…, ⌘,) còn có lựa chọn giao diện Sáng / Tối / Theo hệ thống. Hộp cài đặt cho biết lệnh của từng nhà đã cài chưa và hiện sẵn lệnh cài, lệnh đăng nhập. "Lưu và kiểm tra" lưu lựa chọn rồi hỏi thử một câu thật. App không giữ API key nào. Chỉ Claude nối được phiên cũ khi hỏi tiếp; các lựa chọn khác nhận lại phần cuối hội thoại trong mỗi câu hỏi. Lệnh tuỳ chỉnh không tự truy vấn Graylog, chỉ đọc log app gửi kèm. OpenAI và Gemini chưa được thử trên máy thật.

Với Claude, hộp cài đặt có ô chọn "Model": Sonnet (mặc định, nhanh và tốn ít token), Haiku (tốn ít token nhất, phân tích nông hơn), Opus (kỹ hơn, chậm và tốn hơn Sonnet), Fable (mạnh nhất, chậm và tốn nhất) hoặc model mặc định của Claude Code (theo cài đặt Claude Code trên máy). Chọn xong bấm "Lưu và kiểm tra". Các tên này là bản mới nhất mà Claude Code trên máy biết (cập nhật bằng `claude update`); nếu `~/.claude/settings.json` ghim bản khác qua `ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`… thì app dùng bản đã ghim. Đổi nhanh ngay trong hội thoại: gõ `/model` vào ô chat rồi chọn trong danh sách; model mới áp dụng từ câu kế tiếp.

Mục "Hội thoại AI" ở thanh trên cùng mở khung hội thoại ngay trong app; chuyển qua lại giữa khung này và kết quả tra log không mất dữ liệu đang xem.

Bấm "Phân tích với AI", hoặc "Phân tích trace" / "Phân tích bước" trong chi tiết request, rồi đặt câu hỏi. Khi trace là một đơn hàng hoặc giỏ hàng, câu trả lời mở đầu bằng mục "Đơn hàng": mua gì, số lượng, đơn giá, khuyến mãi, tổng tiền. Bản macOS hiện thông báo khi AI trả lời xong (cần cho phép thông báo của Graylog trong System Settings); bản chạy trong trình duyệt báo bằng thông báo của trình duyệt nếu được cho phép. Nội dung log được gửi lên nhà cung cấp AI đang chọn; số điện thoại, CCCD và các dữ liệu tương tự được che trước khi gửi.

Với Claude, dưới mỗi câu trả lời có dòng ghi model, thời gian, số token và chi phí ước tính theo giá API niêm yết; từ câu thứ hai có thêm tổng của cả hội thoại. Rê chuột vào để xem token vào, ra và cache. Đăng nhập Claude Code bằng gói thuê bao thì câu hỏi tính vào hạn mức của gói, con số này chỉ để so sánh. Các nhà cung cấp khác và các câu hỏi từ trước bản này không có dòng này.

Khi hỏi tiếp trong hội thoại, có thể đính kèm hình hoặc file: bấm 📎, dán hình (Cmd/Ctrl+V) hoặc kéo thả vào ô nhập. Tối đa 5 file mỗi câu, mỗi file 10 MB. File đính kèm được gửi nguyên vẹn lên AI, không che dữ liệu, và được lưu trong `~/.config/gl/ask/att/` cho tới khi hội thoại hết hạn 30 ngày.

## 5. Đã lưu

![Đã lưu](img/da-luu.png)

Ở trang kết quả, bấm "♡ Lưu bộ lọc" để lưu phạm vi đang xem (các stream hoặc app, khoảng thời gian) cùng câu tìm; bấm lần nữa để gỡ. Mục "Đã lưu" liệt kê các bộ lọc này, bấm "Chạy lại" là tìm ngay. Bộ lọc đã lưu không tự xoá. Phần "Lịch sử" bên dưới giữ các lần tìm và hội thoại AI trong 30 ngày.

## 6. Bảo mật

- Mật khẩu chỉ nằm trong Keychain / Credential Manager.
- Giao diện là một server chỉ nghe trên `127.0.0.1`, cổng ngẫu nhiên, đường dẫn có mã ngẫu nhiên đổi mỗi lần mở.
- Nếu Graylog chạy `http://`, tài khoản và mật khẩu đi trên mạng không mã hoá — nên dùng https hoặc VPN.
- Hỏi AI thì nội dung log được gửi lên nhà cung cấp AI bạn chọn. Số điện thoại, CCCD, email, token và mật khẩu trong log được che trước khi gửi; tên, địa chỉ, mã đơn thì không. Câu bạn tự gõ và file đính kèm được gửi nguyên.
- `~/.config/gl/` chứa địa chỉ nội bộ, lịch sử tìm kiếm và hội thoại AI; không chia sẻ thư mục này.

## 7. Cập nhật

Lúc mở và mỗi 6 giờ, app hỏi GitHub (`api.github.com`) xem có bản phát hành nào số lớn hơn bản đang chạy không (số bản đang chạy nằm ở góc hộp cài đặt). Có thì góc dưới bên phải hiện thẻ "Có bản mới" và nút bánh răng có chấm đỏ; bấm "Cập nhật" để app tự tải đúng bản đó, cài và mở lại. Nếu đang có câu AI trả lời dở, app hỏi lại trước vì cập nhật sẽ dừng câu đó. Dữ liệu trong `~/.config/gl/` và mật khẩu đã lưu không bị đụng tới. Việc này cần lệnh [`uv`](https://docs.astral.sh/uv/); không có thì làm tay:

```
uv tool install --reinstall git+https://github.com/1551010058/graylog-app
graylog-app
```
