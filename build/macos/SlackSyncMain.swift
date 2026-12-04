import Cocoa
import WebKit

class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    var serverProcess: Process?
    var port: Int = 8765

    func applicationDidFinishLaunching(_ notification: Notification) {
        port = findAvailablePort(preferred: 8765)
        startBackend(port: port)

        let screenRect = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1280, height: 820)
        let winWidth = min(1340.0, screenRect.width * 0.9)
        let winHeight = min(860.0, screenRect.height * 0.9)
        let frame = NSRect(
            x: screenRect.midX - winWidth / 2.0,
            y: screenRect.midY - winHeight / 2.0,
            width: winWidth,
            height: winHeight
        )

        window = NSWindow(
            contentRect: frame,
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "SlackSync — Personal AI Productivity Workspace"
        window.minSize = NSSize(width: 900, height: 600)

        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "developerExtrasEnabled")
        webView = WKWebView(frame: window.contentView!.bounds, configuration: config)
        webView.autoresizingMask = [.width, .height]
        webView.navigationDelegate = self
        webView.uiDelegate = self

        window.contentView?.addSubview(webView)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        setupMenuBar()
        waitForHealthAndLoad(attemptsRemaining: 40)
    }

    func applicationWillTerminate(_ notification: Notification) {
        if let proc = serverProcess, proc.isRunning {
            proc.terminate()
            proc.waitUntilExit()
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    private func findAvailablePort(preferred: Int) -> Int {
        for candidate in [preferred, 8766, 8767, 8768, 8769] {
            let sock = socket(AF_INET, SOCK_STREAM, 0)
            if sock < 0 { continue }
            var addr = sockaddr_in()
            addr.sin_family = sa_family_t(AF_INET)
            addr.sin_port = in_port_t(candidate).bigEndian
            addr.sin_addr.s_addr = inet_addr("127.0.0.1")
            let bindResult = withUnsafePointer(to: &addr) {
                $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                    Darwin.bind(sock, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
                }
            }
            close(sock)
            if bindResult == 0 {
                return candidate
            }
        }
        return preferred
    }

    private func resolvePythonExecutable() -> String {
        let candidates = [
            "/opt/homebrew/bin/python3",
            "/Library/Frameworks/Python.framework/Versions/3.14/bin/python3",
            "/usr/local/bin/python3",
            "/usr/bin/python3"
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            return path
        }
        return "/usr/bin/env"
    }

    private func startBackend(port: Int) {
        guard let resPath = Bundle.main.resourcePath else { return }
        let backendDir = (resPath as NSString).appendingPathComponent("backend")
        let desktopDir = (resPath as NSString).appendingPathComponent("desktop")
        let websiteDir = (resPath as NSString).appendingPathComponent("website")
        let serverScript = (backendDir as NSString).appendingPathComponent("server.py")

        let appSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        let dataDir = appSupport.appendingPathComponent("SlackSync").path
        try? FileManager.default.createDirectory(atPath: dataDir, withIntermediateDirectories: true)

        let pyExec = resolvePythonExecutable()
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: pyExec)
        proc.arguments = pyExec == "/usr/bin/env" ? ["python3", serverScript] : [serverScript]
        proc.currentDirectoryURL = URL(fileURLWithPath: backendDir)

        var env = ProcessInfo.processInfo.environment
        env["PORT"] = String(port)
        env["SLACKSYNC_DATA_DIR"] = dataDir
        env["SLACKSYNC_DESKTOP_DIR"] = desktopDir
        env["SLACKSYNC_WEBSITE_DIR"] = websiteDir
        env["SLACKSYNC_RELEASES_FILE"] = (websiteDir as NSString).appendingPathComponent("downloads/releases.json")
        env["PYTHONUNBUFFERED"] = "1"
        proc.environment = env

        do {
            try proc.run()
            serverProcess = proc
        } catch {
            showStartupError("Failed to start SlackSync backend: \(error.localizedDescription)")
        }
    }

    private func waitForHealthAndLoad(attemptsRemaining: Int) {
        guard let url = URL(string: "http://127.0.0.1:\(port)/api/health") else { return }
        URLSession.shared.dataTask(with: url) { [weak self] data, response, _ in
            guard let self = self else { return }
            if let http = response as? HTTPURLResponse, http.statusCode == 200, data != nil {
                DispatchQueue.main.async {
                    if let appUrl = URL(string: "http://127.0.0.1:\(self.port)/app.html") {
                        self.webView.load(URLRequest(url: appUrl))
                    }
                }
            } else if attemptsRemaining > 0 {
                DispatchQueue.global().asyncAfter(deadline: .now() + 0.15) {
                    self.waitForHealthAndLoad(attemptsRemaining: attemptsRemaining - 1)
                }
            } else {
                DispatchQueue.main.async {
                    self.showStartupError("SlackSync backend did not respond on port \(self.port). Ensure Python 3 is available.")
                }
            }
        }.resume()
    }

    private func showStartupError(_ message: String) {
        let html = """
        <html><body style="font-family:-apple-system,sans-serif;background:#090b10;color:#f1f5f9;padding:40px;">
        <h2>SlackSync Startup Issue</h2><p>\(message)</p></body></html>
        """
        webView.loadHTMLString(html, baseURL: nil)
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = navigationAction.request.url else {
            decisionHandler(.allow)
            return
        }
        if let host = url.host, host == "127.0.0.1" || host == "localhost" {
            decisionHandler(.allow)
            return
        }
        // Open Slack OAuth, docs, and external URLs safely in default browser
        if url.scheme == "https" || url.scheme == "http" {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = navigationAction.request.url {
            if let host = url.host, host == "127.0.0.1" || host == "localhost" {
                webView.load(navigationAction.request)
            } else {
                NSWorkspace.shared.open(url)
            }
        }
        return nil
    }

    private func setupMenuBar() {
        let mainMenu = NSMenu()
        let appItem = NSMenuItem()
        mainMenu.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(NSMenuItem(title: "Reload Dashboard", action: #selector(reloadPage), keyEquivalent: "r"))
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(NSMenuItem(title: "Quit SlackSync", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"))
        appItem.submenu = appMenu
        NSApp.mainMenu = mainMenu
    }

    @objc private func reloadPage() {
        webView.reload()
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
