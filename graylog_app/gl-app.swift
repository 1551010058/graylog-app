// Graylog.app — cửa sổ native bọc trang quản lý của gl (gl-ui.py).
// Build: xem ~/.local/bin/gl-app-build
import Cocoa
import WebKit
import UserNotifications

final class Hand: NSButton {   // nút có con trỏ bàn tay khi rê chuột vào
    override func resetCursorRects() { addCursorRect(bounds, cursor: .pointingHand) }
}

// Một cửa sổ = một dải tab tự vẽ ở trên cùng + trang của tab đang chọn. Mỗi tab là một WKWebView riêng, tên tab = tên đối tác đang mở trong tab đó.
final class WorkTab: WKWebView {
    weak var sourceLog: WorkTab?
    var loadingLabel = "Đối tác"
    private var progressObservation: NSKeyValueObservation?

    func showPendingAnalysis() {
        let spinner = NSProgressIndicator()
        spinner.style = .spinning
        spinner.startAnimation(nil)
        let label = NSTextField(labelWithString: "Đang mở hội thoại AI… Bạn có thể chuyển sang tab log.")
        label.textColor = .secondaryLabelColor
        let status = NSStackView(views: [spinner, label])
        status.orientation = .vertical
        status.spacing = 12
        status.translatesAutoresizingMaskIntoConstraints = false
        addSubview(status)
        NSLayoutConstraint.activate([
            status.centerXAnchor.constraint(equalTo: centerXAnchor),
            status.centerYAnchor.constraint(equalTo: centerYAnchor)])
        progressObservation = observe(\.isLoading) { [weak status] web, _ in
            if !web.isLoading { status?.removeFromSuperview() }
        }
    }
}

final class Win: NSObject, NSWindowDelegate {
    let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1320, height: 850),
                     styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
    let bar = NSStackView(), holder = NSView(), strip = NSScrollView()
    var webs: [WorkTab] = [], obs: [NSKeyValueObservation] = [], sel = 0
    unowned let app: AppDelegate

    init(_ app: AppDelegate) {
        self.app = app
        super.init()
        w.title = "Graylog"; w.isReleasedWhenClosed = false; w.tabbingMode = .disallowed; w.delegate = self
        w.minSize = NSSize(width: 760, height: 610)
        w.setFrameAutosaveName("main")
        let root = NSView()
        bar.orientation = .horizontal; bar.spacing = 6; bar.edgeInsets = NSEdgeInsets(top: 0, left: 10, bottom: 0, right: 10)
        strip.drawsBackground = false
        strip.documentView = bar
        bar.translatesAutoresizingMaskIntoConstraints = false
        NSLayoutConstraint.activate([
            bar.leadingAnchor.constraint(equalTo: strip.contentView.leadingAnchor),
            bar.topAnchor.constraint(equalTo: strip.contentView.topAnchor),
            bar.heightAnchor.constraint(equalToConstant: 40)])
        for v in [strip, holder] as [NSView] { v.translatesAutoresizingMaskIntoConstraints = false; root.addSubview(v) }
        NSLayoutConstraint.activate([
            strip.topAnchor.constraint(equalTo: root.topAnchor), strip.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            strip.trailingAnchor.constraint(equalTo: root.trailingAnchor), strip.heightAnchor.constraint(equalToConstant: 40),
            holder.topAnchor.constraint(equalTo: strip.bottomAnchor), holder.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            holder.leadingAnchor.constraint(equalTo: root.leadingAnchor), holder.trailingAnchor.constraint(equalTo: root.trailingAnchor)])
        w.contentView = root
    }

    // Đóng cửa sổ: bỏ khỏi danh sách để các trang của nó được giải phóng (trước đây nằm lại tới lần mở cửa sổ kế tiếp).
    // Lùi một nhịp vì AppKit còn đang gọi vào chính đối tượng này.
    func windowWillClose(_ n: Notification) {
        DispatchQueue.main.async { self.app.windows.removeAll { $0 === self } }
    }

    func add(_ url: URL) {
        let config = WKWebViewConfiguration()
        config.userContentController.addScriptMessageHandler(app, contentWorld: .page, name: "focusLog")
        insert(config, at: webs.count).load(URLRequest(url: url))
    }

    func insert(_ config: WKWebViewConfiguration, at index: Int, source: WorkTab? = nil) -> WorkTab {
        let web = WorkTab(frame: .zero, configuration: config)
        web.uiDelegate = app
        web.sourceLog = source
        if source != nil { web.showPendingAnalysis() }
        web.loadingLabel = source == nil ? "Log · Đang mở…" : "AI · Đang mở…"
        webs.insert(web, at: index)
        obs.insert(web.observe(\.title) { [weak self] _, _ in self?.draw() }, at: index)
        select(index)
        return web
    }

    func select(_ i: Int) {
        sel = i
        holder.subviews.forEach { $0.removeFromSuperview() }
        webs[i].frame = holder.bounds; webs[i].autoresizingMask = [.width, .height]
        holder.addSubview(webs[i]); w.makeFirstResponder(webs[i])
        draw()
    }
    func close(_ i: Int) {
        if webs.count < 2 { w.performClose(nil); return }
        let source = i == sel ? webs[i].sourceLog : nil
        webs.remove(at: i).removeFromSuperview(); obs.remove(at: i)
        select(webs.firstIndex(where: { $0 === source }) ?? (i < sel ? sel - 1 : min(sel, webs.count - 1)))
    }
    @objc func pick(_ b: NSButton) { select(b.tag) }
    @objc func shut(_ b: NSButton) { close(b.tag) }
    @objc func plus(_ b: NSButton) { app.newTab(b) }

    func draw() {   // vẽ lại cả dải tab mỗi khi đổi tab / đổi tên trang; vài tab nên không cần tối ưu
        func name(_ v: WorkTab) -> String {
            guard let t = v.title, !t.isEmpty else { return v.loadingLabel }
            if t.hasPrefix("Graylog AI — ") { return "AI · " + t.dropFirst("Graylog AI — ".count) }
            if t.hasPrefix("Graylog — ") { return "Log · " + t.dropFirst("Graylog — ".count) }
            return t == "Graylog" ? "Đối tác" : t
        }
        func button(_ title: String, _ size: CGFloat, _ weight: NSFont.Weight, _ color: NSColor, _ action: Selector, _ tag: Int) -> NSButton {
            let b = Hand(title: "", target: self, action: action)
            b.isBordered = false; b.tag = tag; b.lineBreakMode = .byTruncatingTail
            b.attributedTitle = NSAttributedString(string: title, attributes: [.font: NSFont.systemFont(ofSize: size, weight: weight), .foregroundColor: color])
            return b
        }
        bar.views.forEach { bar.removeView($0) }
        let accent = NSColor(srgbRed: 0.04, green: 0.68, blue: 0.59, alpha: 1)
        var active: NSView?
        for (i, v) in webs.enumerated() {
            let on = i == sel
            let t = button(name(v), 13, on ? .semibold : .regular, on ? .labelColor : .secondaryLabelColor, #selector(pick(_:)), i)
            t.widthAnchor.constraint(lessThanOrEqualToConstant: 200).isActive = true
            t.widthAnchor.constraint(greaterThanOrEqualToConstant: 70).isActive = true
            let x = button("✕", 10, .regular, .secondaryLabelColor, #selector(shut(_:)), i); x.toolTip = "Đóng tab (⌘W)"
            let chip = NSStackView(views: [t, x])
            chip.spacing = 4; chip.edgeInsets = NSEdgeInsets(top: 0, left: 12, bottom: 0, right: 9)
            chip.wantsLayer = true; chip.layer?.cornerRadius = 8
            // Giữ độ tương phản của chữ hệ thống ở cả hai giao diện.
            chip.layer?.backgroundColor = (on ? accent.withAlphaComponent(0.19) : NSColor.gray.withAlphaComponent(0.14)).cgColor
            chip.layer?.borderWidth = on ? 1 : 0; chip.layer?.borderColor = accent.withAlphaComponent(0.78).cgColor
            chip.heightAnchor.constraint(equalToConstant: 28).isActive = true
            chip.setHuggingPriority(.required, for: .horizontal); t.setContentHuggingPriority(.required, for: .horizontal)   // tab rộng vừa tên, không giãn hết thanh
            t.toolTip = name(v)
            if on { active = chip }
            bar.addView(chip, in: .leading)
        }
        let p = button("＋ Mở thêm đối tác", 13, .regular, .secondaryLabelColor, #selector(plus(_:)), 0); p.toolTip = "Mở tab mới để xem đối tác khác song song (⌘T)"   // ghi chữ rõ: người mới không biết phím ⌘T
        p.setContentHuggingPriority(.required, for: .horizontal)
        bar.addView(p, in: .leading)
        bar.superview?.layoutSubtreeIfNeeded()
        if let active = active { bar.scrollToVisible(active.frame.insetBy(dx: -6, dy: 0)) }
        w.title = webs.isEmpty ? "Graylog" : name(webs[sel])
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKUIDelegate, WKScriptMessageHandlerWithReply, UNUserNotificationCenterDelegate {
    let bin = NSHomeDirectory() + "/.local/bin"
    var server: Process?
    var url: URL?
    var windows: [Win] = []

    // Server là tiến trình con: tắt app (đóng stdin của nó) là server tự thoát.
    func startServer() -> Bool {
        let p = Process(), out = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        p.arguments = [bin + "/gl-ui.py", bin + "/gl", "app"]
        p.standardInput = Pipe(); p.standardOutput = out; p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return false }
        server = p
        var line = Data()
        while let b = Optional(out.fileHandleForReading.readData(ofLength: 1)), !b.isEmpty, b[0] != 10 { line += b }
        url = URL(string: String(decoding: line, as: UTF8.self))
        return url != nil
    }

    @objc func newTab(_ sender: Any?) {
        if let k = keyWin, let url = url { k.add(url) } else { newWindow(sender) }
    }
    @objc func closeTab(_ sender: Any?) {   // ⌘W: đóng tab đang xem; tab cuối cùng thì đóng cửa sổ
        if let k = keyWin { k.close(k.sel) } else { NSApp.keyWindow?.performClose(sender) }
    }
    @objc func nextTab(_ sender: Any?) { if let k = keyWin { k.select((k.sel + 1) % k.webs.count) } }
    @objc func prevTab(_ sender: Any?) { if let k = keyWin { k.select((k.sel + k.webs.count - 1) % k.webs.count) } }
    var keyWin: Win? { windows.first { $0.w == NSApp.keyWindow } }

    @objc func newWindow(_ sender: Any?) {
        if server?.isRunning != true { _ = startServer() }
        guard let url = url else { return }
        let n = Win(self)
        if let last = windows.last(where: { $0.w.isVisible }) {   // cửa sổ mới lệch một chút so với cửa sổ trước
            n.w.setFrameTopLeftPoint(NSPoint(x: last.w.frame.minX + 28, y: last.w.frame.maxY - 28))
        } else if !n.w.setFrameUsingName("main") { n.w.center() }
        n.add(url)
        windows.append(n)   // không lọc theo isVisible: cửa sổ đang thu nhỏ xuống Dock cũng báo isVisible = false
        n.w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        let main = NSMenu()
        func menu(_ title: String, _ items: [(String, Selector, String)]) {
            let m = NSMenu(title: title)
            for (t, s, k) in items { m.addItem(withTitle: t, action: s, keyEquivalent: k) }
            let i = NSMenuItem(); i.submenu = m; main.addItem(i)
        }
        menu("Graylog", [("Settings…", #selector(openSettings(_:)), ","),
                         ("Hide Graylog", #selector(NSApplication.hide(_:)), "h"),
                         ("Quit Graylog", #selector(NSApplication.terminate(_:)), "q")])
        menu("File", [("New Tab", #selector(newTab(_:)), "t"), ("New Window", #selector(newWindow(_:)), "n"),
                      ("Close Tab", #selector(closeTab(_:)), "w")])
        menu("Edit", [("Undo", Selector(("undo:")), "z"), ("Cut", #selector(NSText.cut(_:)), "x"),
                      ("Copy", #selector(NSText.copy(_:)), "c"), ("Paste", #selector(NSText.paste(_:)), "v"),
                      ("Select All", #selector(NSText.selectAll(_:)), "a"), ("Find…", #selector(findInPage(_:)), "f")])
        menu("View", [("Reload", #selector(WKWebView.reload(_:)), "r"),
                      ("Back", #selector(WKWebView.goBack(_:)), "["), ("Forward", #selector(WKWebView.goForward(_:)), "]"),
                      ("Next Tab", #selector(nextTab(_:)), "}"), ("Previous Tab", #selector(prevTab(_:)), "{")])
        NSApp.mainMenu = main
        UNUserNotificationCenter.current().delegate = self
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in }
        Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in self.checkAnswers() }
        guard startServer() else {
            let a = NSAlert(); a.messageText = "Không khởi động được gl-ui.py"; a.runModal(); NSApp.terminate(nil); return
        }
        // Hai nút hông của chuột: lùi / tới trong tab đang xem, như trình duyệt (cùng việc với ⌘[ và ⌘]).
        NSEvent.addLocalMonitorForEvents(matching: [.otherMouseDown, .otherMouseUp]) { e in
            guard e.buttonNumber == 3 || e.buttonNumber == 4,
                  let win = self.windows.first(where: { $0.w === e.window }) else { return e }
            if e.type == .otherMouseDown {
                let web = win.webs[win.sel]
                _ = e.buttonNumber == 3 ? web.goBack() : web.goForward()
            }
            return nil
        }
        checkAnswers()   // áp giao diện Sáng/Tối đã lưu trước khi mở cửa sổ
        newWindow(nil)
    }

    @objc func findInPage(_ s: Any?) {   // ô tìm kiểu Postman do trang tự vẽ (gl-ui.py: FIND)
        if let k = keyWin { k.webs[k.sel].evaluateJavaScript("window.glFind&&glFind()") }
    }

    @objc func openSettings(_ sender: Any?) {   // mở hộp cài đặt của trang (nút bánh răng)
        if keyWin == nil { newWindow(nil) }
        if let k = keyWin { k.webs[k.sel].evaluateJavaScript("document.getElementById('cfg')?.click()") }
    }

    // Bấm icon trên Dock: quay lại cửa sổ đang có; chỉ tạo mới khi đã đóng hết.
    // Cửa sổ đang thu nhỏ không tính là "visible": trả true để AppKit tự bung nó lên, không mở thêm cửa sổ trống.
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if windows.isEmpty { newWindow(nil) }
        return true
    }
    func applicationDockMenu(_ s: NSApplication) -> NSMenu? {
        let m = NSMenu(); m.addItem(withTitle: "New Tab", action: #selector(newTab(_:)), keyEquivalent: ""); m.addItem(withTitle: "New Window", action: #selector(newWindow(_:)), keyEquivalent: ""); return m
    }
    func applicationWillTerminate(_ n: Notification) { server?.terminate() }

    // AI chạy ngầm ghi mỗi câu trả lời ra ~/.config/gl/ask/<stamp>.html. Có file mới: hiện thông báo mang tên và icon của app.
    // (Không để trang web tự báo: WKWebView hãm timer của cửa sổ bị che nên trang không biết AI đã xong.)
    // đang ở trong app cũng hiện thông báo (mặc định macOS giấu thông báo của app đang đứng trước)
    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification,
                                withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) { done([.banner, .sound]) }
    var seen: Set<String>?
    func checkAnswers() {
        let th = ((try? String(contentsOfFile: NSHomeDirectory() + "/.config/gl/theme", encoding: .utf8)) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let ap = th == "dark" ? NSAppearance(named: .darkAqua) : th == "light" ? NSAppearance(named: .aqua) : nil
        if NSApp.appearance?.name != ap?.name { NSApp.appearance = ap }
        let dir = NSHomeDirectory() + "/.config/gl/ask"
        let all = (try? FileManager.default.contentsOfDirectory(atPath: dir)) ?? []
        func note(_ id: String, _ title: String, _ body: String) {
            let n = UNMutableNotificationContent(); n.sound = .default; n.title = title; n.body = String(body.prefix(140))
            UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: id, content: n, trigger: nil))
        }
        for f in all where f.hasSuffix(".note") {   // kết quả "Lưu và kiểm tra" ở Cài đặt AI, do gl-ui.py ghi
            let t = (try? String(contentsOfFile: dir + "/" + f, encoding: .utf8)) ?? ""
            try? FileManager.default.removeItem(atPath: dir + "/" + f)
            note(f, "Kiểm tra AI xong", t)
        }
        let now = Set(all.filter { $0.hasSuffix(".html") })
        defer { seen = now }
        guard let old = seen else { return }
        for f in now.subtracting(old) {
            let raw = (try? String(contentsOfFile: dir + "/" + f, encoding: .utf8)) ?? ""
            var text = raw.replacingOccurrences(of: "<[^>]+>", with: " ", options: .regularExpression)
            for (k, v) in [("&lt;", "<"), ("&gt;", ">"), ("&quot;", "\""), ("&#x27;", "'"), ("&amp;", "&")] { text = text.replacingOccurrences(of: k, with: v) }
            text = text.replacingOccurrences(of: "\\s+", with: " ", options: .regularExpression).trimmingCharacters(in: .whitespaces)
            note(f, raw.contains("<!--fail-->") ? "AI không trả lời được" : "AI đã trả lời xong", text)
        }
    }

    // WebKit gửi nguyên form POST đến tab mới. Không tự load lại request ở đây.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard action.targetFrame == nil, action.sourceFrame.isMainFrame,
              let base = url, let target = action.request.url,
              target.scheme == base.scheme, target.host == base.host, target.port == base.port,
              target.path == base.path + "/ask" || target.path.hasPrefix(base.path + "/c/"),
              let win = windows.first(where: { $0.webs.contains(where: { $0 === webView }) }),
              let index = win.webs.firstIndex(where: { $0 === webView }) else { return nil }
        let fromChat = webView.url?.path.hasPrefix(base.path + "/c/") == true
        return win.insert(configuration, at: index + 1, source: fromChat ? nil : win.webs[index])
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.name == "focusLog", message.frameInfo.isMainFrame,
              let chat = message.webView as? WorkTab, let source = chat.sourceLog,
              let win = windows.first(where: { $0.webs.contains(chat) }),
              let index = win.webs.firstIndex(where: { $0 === source }) else {
            replyHandler(false, nil)
            return
        }
        if message.body as? String == "select" { win.select(index) }
        replyHandler(true, nil)
    }

    // confirm()/alert() của trang (vd: hỏi lại khi Xoá)
    func webView(_ v: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo,
                 completionHandler done: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = m; a.addButton(withTitle: "OK"); a.addButton(withTitle: "Huỷ")
        done(a.runModal() == .alertFirstButtonReturn)
    }
    func webView(_ v: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo,
                 completionHandler done: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = m; a.runModal(); done()
    }
    // <input type=file> (nút 📎 ở khung chat AI): WKWebView không tự mở hộp chọn file
    func webView(_ v: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo,
                 completionHandler done: @escaping ([URL]?) -> Void) {
        let o = NSOpenPanel(); o.allowsMultipleSelection = p.allowsMultipleSelection
        done(o.runModal() == .OK ? o.urls : nil)
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
