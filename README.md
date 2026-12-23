# Graylog app

Ứng dụng máy tính (macOS, Windows) để làm việc với Graylog của nhiều đối tác: lưu đăng nhập, tìm log theo trace, xem Dashboard theo API, và hỏi AI về sự cố.

Trang giới thiệu: https://linhmai.online/graylog

![Cây API của một request](docs/img/trace.png)

## Tính năng

- **Nhiều đối tác**: mỗi đối tác một địa chỉ Graylog và tài khoản riêng; mật khẩu nằm trong Keychain (macOS) hoặc Credential Manager (Windows), không nằm trong file nào.
- **Tìm log theo request**: gom các log cùng trace id thành một request; bảng kết quả cho thấy API, trạng thái, thời lượng, số dịch vụ và số log lỗi.
- **Cây API**: mở một request để xem API nào gọi API nào, mất bao lâu, bước nào lỗi; đổi được sang Timeline hoặc Danh sách.
- **Dán là ra**: dán trace ID, lệnh cURL hay tin nhắn có ID, Enter là vào thẳng Cây API, không cần chọn đúng dịch vụ hay thời gian.
- **Hành trình**: gõ một mã chứng từ để xem mọi thao tác trên mã đó theo thời gian: tạo, thêm, gửi, in, bước nào lỗi và vì sao.
- **Tìm chỗ chậm**: API vượt ngưỡng chậm có nút lần theo các log liên quan và chỉ ra đoạn tốn thời gian nhất.
- **Xem luồng**: tìm đúng ID đó trên mọi dịch vụ của đối tác, không giới hạn trong stream đang chọn.
- **Log gốc, Log lân cận**: xem đủ field của một bản ghi, hoặc các log ngay trước và sau nó.
- **Dán link log**: dán link một log của Graylog (`…/messages/<index>/<id>`) là mở toàn bộ trace của log đó, tự chọn đúng đối tác theo địa chỉ trong link.
- **Đã lưu**: lưu bộ lọc hay dùng, xem lại lịch sử tìm kiếm và hội thoại AI.
- **Dashboard**: số log API, lỗi nghiệp vụ, lỗi kỹ thuật, % lỗi, lần gọi gần nhất và số log chậm theo từng API; biểu đồ theo thời gian và theo application; mục "Lỗi là gì" gộp lỗi theo câu báo lỗi, cho biết application và API nào bị; sắp xếp nhiều cột; bấm một con số để mở đúng các log đó.
- **Phân tích với AI** (tuỳ chọn): đặt câu hỏi bằng tiếng Việt về một trace hoặc một sự cố. Số điện thoại, CCCD, email, token trong log được che trước khi gửi; với Claude có ghi số token và chi phí ước tính của từng câu.
- **Mở Graylog**: mở trang Graylog của đối tác và tự đăng nhập (macOS).

Hướng dẫn dùng từng màn hình: [docs/huong-dan.md](docs/huong-dan.md).

| Đối tác | Tìm log |
|---|---|
| ![Đối tác](docs/img/doi-tac.png) | ![Tìm log](docs/img/tim-log.png) |

![Hành trình của một mã chứng từ](docs/img/hanh-trinh.png)

![Dán lệnh cURL, app nhận ra trace ID](docs/img/dan-id.png)

![Kết quả tìm kiếm](docs/img/ket-qua.png)

![Dashboard](docs/img/dashboard.png)

Ảnh chụp dùng dữ liệu giả (`docs/demo/gl.py`).

Danh sách đối tác nằm ở `~/.config/gl/` trên từng máy và không thuộc repo này — máy mới phải tự thêm đối tác và nhập mật khẩu.

## Cài (macOS và Windows)

Cần [uv](https://docs.astral.sh/uv/). Một lệnh:

```sh
uv tool install git+https://github.com/1551010058/graylog-app
```

Sau đó:

| | |
|---|---|
| `graylog-app` | mở app |
| `gl` | dòng lệnh |
| `uv tool install --reinstall git+https://github.com/1551010058/graylog-app` | cập nhật tay (rồi chạy lại `graylog-app`); bình thường chỉ cần bấm "Cập nhật" trên thẻ "Có bản mới" trong app |
| `uv tool uninstall graylog-app` | gỡ |

- **macOS**: lần đầu `graylog-app` tự build `~/Applications/Graylog.app` (cần Xcode Command Line Tools: `xcode-select --install`), các lần sau mở app từ Dock như bình thường. Chưa có Command Line Tools thì tool mở bằng cửa sổ Chrome dạng app. App chạy code chép ở `~/.local/bin`.
- **Windows**: `graylog-app` mở một cửa sổ Edge/Chrome dạng app; đóng cửa sổ là tắt. Bản Windows chưa được chạy thử trên máy thật.

Không dùng uv: clone repo; macOS chép các file trong `graylog_app/` vào `~/.local/bin` rồi chạy `gl-app-build`, Windows bấm đúp `graylog_app\Graylog.cmd` (cần Python 3.9+).

## Khác nhau giữa hai hệ điều hành

- Tự điền đăng nhập vào Chrome chỉ có trên macOS. Trên Windows mật khẩu được copy vào clipboard và tự xoá sau 45 giây.
- macOS có menu và mở được nhiều cửa sổ.

## Phân tích với AI (tuỳ chọn)

Mặc định dùng Claude: cần cài thêm [`claude`](https://claude.com/claude-code) và [`uv`](https://docs.astral.sh/uv/). Nút bánh răng góc trên bên phải đổi được sang OpenAI (lệnh `codex`), Gemini (lệnh `gemini`) hoặc một lệnh riêng; app dùng công cụ dòng lệnh đã đăng nhập trên máy, không giữ API key. Tính năng này gửi nội dung log lên nhà cung cấp đang chọn. OpenAI và Gemini chưa được thử trên máy thật.

## Lưu ý bảo mật

- Nếu Graylog chạy `http://`, user và mật khẩu đi trên mạng không mã hoá. Nên dùng https hoặc VPN.
- Không commit `~/.config/gl/` (địa chỉ nội bộ, username, log).

## Giấy phép

[MIT](LICENSE)
