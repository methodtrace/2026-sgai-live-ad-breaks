// Plays one stream of server.py in AVPlayer and writes the frames and events as page.html and run.js do.
// usage: avbreak <job json: {id, player, proto, spec, secs}> <port> <outdir> [pause=<s into the run>,...]
//
// F: [t ms, element, visible, program, frame].  Element 0 is the primary player's item, 1, 2, ... the interstitial player's items.
// A frame is taken from an AVPlayerItemVideoOutput at the item time that AVFoundation maps to the present host time: it is the
// frame due now, decoded and handed over, not a reading of the display.  "visible" is 1 if the frame belongs to the player that
// AVFoundation says is presenting: the interstitial player while the monitor has a current event, else the primary player.
// pause=...: pauses at these times and reads the picture that AVPlayerLayer itself reports as displayed (only possible while
// paused), to test that rule.  It changes the playback, so such a run is a check of the instrument and not a measurement.
// Only the passive AVPlayerInterstitialEventMonitor is used: a controller could replace the schedule that comes from the playlist.
import AVFoundation
import AppKit

let arg = CommandLine.arguments
let job = try! JSONSerialization.jsonObject(with: Data(arg[1].utf8)) as! [String: Any]
let port = arg[2], out = arg[3], id = job["id"] as! String, secs = (job["secs"] as! NSNumber).doubleValue
let pauses = arg.count > 4 ? arg[4].replacingOccurrences(of: "pause=", with: "").split(separator: ",").compactMap { Double($0) } : []
func clean(_ s: String, _ dot: Bool) -> String { String(s.map { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "_" || $0 == "-" || (dot && $0 == ".")) ? $0 : "_" }) }
let sid = clean(id, false) + "-" + String(Int(Date().timeIntervalSince1970 * 1000))
let url = URL(string: "http://localhost:\(port)/s/\(sid)/\(job["spec"] as! String)/master.m3u8")!

let T = CACurrentMediaTime()
func now() -> Int { Int(((CACurrentMediaTime() - T) * 1000).rounded()) }
var F: [[Int]] = [], E: [[Any]] = []
func sec(_ t: CMTime) -> Any { t.isNumeric ? (t.seconds * 1000).rounded() / 1000 : NSNull() }
func ev(_ n: String, _ d: [String: Any] = [:]) { let t = now(); if Thread.isMainThread { E.append([t, n, d]) } else { DispatchQueue.main.async { E.append([t, n, d]) } } }
func err(_ e: Error?) -> [String: Any] {
    guard let e = e as NSError? else { return [:] }
    var d: [String: Any] = ["code": e.code, "domain": e.domain, "text": e.localizedDescription]
    if let u = e.userInfo[NSUnderlyingErrorKey] as? NSError { d["under"] = "\(u.domain) \(u.code)" }
    return d
}

/// The coded top row, as in page.html: 20 blocks, white, black, 3 bits of program, 14 of frame number, parity.
func decode(_ pb: CVPixelBuffer) -> (Int, Int) {
    CVPixelBufferLockBaseAddress(pb, .readOnly); defer { CVPixelBufferUnlockBaseAddress(pb, .readOnly) }
    let w = CVPixelBufferGetWidthOfPlane(pb, 0), h = CVPixelBufferGetHeightOfPlane(pb, 0)
    guard CVPixelBufferGetPixelFormatType(pb) == kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, let base = CVPixelBufferGetBaseAddressOfPlane(pb, 0) else { return (-3, 0) }
    let row = base.advanced(by: (20 * h / 360) * CVPixelBufferGetBytesPerRowOfPlane(pb, 0)).assumingMemoryBound(to: UInt8.self)
    let b = (0..<20).map { row[($0 * 32 + 16) * w / 640] > 126 ? 1 : 0 }          // luma, video range: black 16, white 235
    if b[0] != 1 || b[1] != 0 { return (-1, 0) }
    let x = b[2..<19]; if x.reduce(0, +) % 2 != b[19] { return (-2, 0) }
    let n = { (a: ArraySlice<Int>) in a.reduce(0) { $0 * 2 + $1 } }
    return (n(b[2..<5]), n(b[5..<19]))
}

let app = NSApplication.shared; app.setActivationPolicy(.accessory)          // no Dock icon, never takes the focus
let item = AVPlayerItem(url: url), player = AVPlayer(playerItem: item)
player.isMuted = true
let mon = AVPlayerInterstitialEventMonitor(primaryPlayer: player), inter = mon.interstitialPlayer
inter.isMuted = true
let layer = AVPlayerLayer(player: player)
// A small floating window that never takes the focus; AV_SLOT places runs side by side so that none covers another.
let slot = Double(ProcessInfo.processInfo.environment["AV_SLOT"] ?? "0") ?? 0
let win = NSWindow(contentRect: NSRect(x: 20 + slot * 340, y: 90, width: 320, height: 180), styleMask: [.titled], backing: .buffered, defer: false)
win.title = id; win.contentView!.wantsLayer = true; layer.frame = win.contentView!.bounds; win.contentView!.layer!.addSublayer(layer)
win.level = .floating; win.ignoresMouseEvents = true; win.orderFrontRegardless()
func locked() -> Bool { ((CGSessionCopyCurrentDictionary() as? [String: Any])?["CGSSessionScreenIsLocked"] as? Bool) ?? false }
var lastScreen = ""
func screen() { let v = win.occlusionState.contains(.visible), l = locked(), s = "\(v)\(l)"; if s != lastScreen { lastScreen = s; ev("screen", ["windowVisible": v, "locked": l]) } }
let screenTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { _ in screen() }; screen()

struct Watched { let item: AVPlayerItem, output: AVPlayerItemVideoOutput, primary: Bool }
var watched: [Watched] = [], obs: [NSKeyValueObservation] = [], lastShown = (-9, 0)
func watch(_ it: AVPlayerItem, primary: Bool) {
    let o = AVPlayerItemVideoOutput(pixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange])
    o.suppressesPlayerRendering = false; it.add(o)
    let k = watched.count; watched.append(Watched(item: it, output: o, primary: primary))
    ev("item", ["element": k, "url": (it.asset as? AVURLAsset)?.url.path ?? ""])
    obs.append(it.observe(\.status, options: [.initial, .new]) { i, _ in ev(i.status == .failed ? "error" : "itemStatus", ["element": k, "status": i.status.rawValue].merging(err(i.error)) { a, _ in a }) })
}
watch(item, primary: true)

let nc = NotificationCenter.default
func on(_ n: Notification.Name, _ f: @escaping (Notification) -> Void) { nc.addObserver(forName: n, object: nil, queue: .main, using: f) }
func element(_ o: Any?) -> Int { watched.firstIndex { $0.item === o as? AVPlayerItem } ?? -1 }
func describe(_ e: AVPlayerInterstitialEvent) -> [String: Any] {
    ["id": e.identifier, "date": e.date.map { ($0.timeIntervalSince1970 - 1767225600) } ?? NSNull(), "time": sec(e.time), "limit": sec(e.playoutLimit), "resume": sec(e.resumptionOffset),
     "alignOut": e.alignsStartWithPrimarySegmentBoundary, "alignIn": e.alignsResumptionWithPrimarySegmentBoundary, "items": e.templateItems.map { ($0.asset as? AVURLAsset)?.url.path ?? "" }]
}
for (n, p) in [("primary", player), ("interstitial", inter as AVPlayer)] {
    obs.append(p.observe(\.timeControlStatus, options: [.initial, .new]) { p, _ in ev("timeControlStatus", ["player": n, "status": ["paused", "waiting", "playing"][p.timeControlStatus.rawValue], "reason": p.reasonForWaitingToPlay?.rawValue ?? "", "at": sec(p.currentTime())]) })
    obs.append(p.observe(\.rate, options: [.initial, .new]) { p, _ in ev("rate", ["player": n, "rate": p.rate, "at": sec(p.currentTime())]) })
    obs.append(p.observe(\.currentItem, options: [.initial, .new]) { p, _ in ev("currentItem", ["player": n, "url": (p.currentItem?.asset as? AVURLAsset)?.url.path ?? ""]) })
    obs.append(p.observe(\.status, options: [.new]) { p, _ in if p.status == .failed { ev("error", ["player": n].merging(err(p.error)) { a, _ in a }) } })
}
on(AVPlayerInterstitialEventMonitor.eventsDidChangeNotification) { _ in ev("interstitialEvents", ["events": mon.events.map(describe)]) }
on(AVPlayerInterstitialEventMonitor.currentEventDidChangeNotification) { _ in ev("interstitialCurrent", ["event": mon.currentEvent.map(describe) ?? NSNull(), "primaryAt": sec(player.currentTime())]) }
for (s, n) in [("AssetListResponseStatusDidChange", AVPlayerInterstitialEventMonitor.assetListResponseStatusDidChangeNotification),
               ("WasUnscheduled", AVPlayerInterstitialEventMonitor.interstitialEventWasUnscheduledNotification),
               ("DidFinish", AVPlayerInterstitialEventMonitor.interstitialEventDidFinishNotification)] {
    on(n) { x in
        var d: [String: Any] = [:]
        for (k, v) in x.userInfo ?? [:] { d["\(k)"] = (v as? AVPlayerInterstitialEvent)?.identifier ?? ((v as? NSError).map { err($0) } ?? ((v as? NSNumber) ?? ((v as? NSValue).map { sec($0.timeValue) } ?? "\(v)"))) }
        ev("interstitial" + s, d)
    }
}
on(AVPlayerItem.didPlayToEndTimeNotification) { x in ev("didPlayToEnd", ["element": element(x.object)]) }
on(AVPlayerItem.failedToPlayToEndTimeNotification) { x in ev("error", ["element": element(x.object), "what": "failedToPlayToEnd"].merging(err(x.userInfo?[AVPlayerItemFailedToPlayToEndTimeErrorKey] as? Error)) { a, _ in a }) }
on(AVPlayerItem.playbackStalledNotification) { x in ev("stalled", ["element": element(x.object)]) }
on(AVPlayerItem.timeJumpedNotification) { x in ev("timeJumped", ["element": element(x.object), "at": (x.object as? AVPlayerItem).map { sec($0.currentTime()) } ?? NSNull()]) }
on(AVPlayerItem.newErrorLogEntryNotification) { x in if let e = (x.object as? AVPlayerItem)?.errorLog()?.events.last { ev("errorLog", ["element": element(x.object), "status": e.errorStatusCode, "domain": e.errorDomain, "text": e.errorComment ?? "", "uri": e.uri ?? ""]) } }

func tick() {
    for it in inter.items() where !watched.contains(where: { $0.item === it }) { watch(it, primary: false) }
    let h = CACurrentMediaTime(), inBreak = mon.currentEvent != nil
    for (k, w) in watched.enumerated() {
        let t = w.output.itemTime(forHostTime: h)
        guard t.isNumeric, w.output.hasNewPixelBuffer(forItemTime: t), let pb = w.output.copyPixelBuffer(forItemTime: t, itemTimeForDisplay: nil) else { continue }
        let (p, n) = decode(pb), vis = w.primary ? !inBreak : inBreak && inter.currentItem === w.item
        F.append([now(), k, vis ? 1 : 0, p, n]); if vis { lastShown = (p, n) }
    }
}
let timer = DispatchSource.makeTimerSource(flags: .strict, queue: .main)
timer.schedule(deadline: .now(), repeating: .milliseconds(12), leeway: .milliseconds(1)); timer.setEventHandler(handler: tick); timer.resume()

for s in pauses {
    DispatchQueue.main.asyncAfter(deadline: .now() + s) {
        ev("pauseCheck", ["inBreak": mon.currentEvent != nil]); player.pause()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
            var d: [String: Any] = ["ready": layer.isReadyForDisplay, "rule": [lastShown.0, lastShown.1], "interRate": inter.rate, "windowVisible": win.occlusionState.contains(.visible), "at": sec((mon.currentEvent != nil ? inter : player).currentTime()), "inBreak": mon.currentEvent != nil]
            if let pb = layer.displayedPixelBuffer() { let (p, n) = decode(pb); d["layer"] = [p, n]; d["format"] = Int(CVPixelBufferGetPixelFormatType(pb)) } else { d["layer"] = NSNull() }
            ev("pauseRead", d); player.play()
        }
    }
}
DispatchQueue.main.asyncAfter(deadline: .now() + secs) {
    timer.cancel()
    for (k, w) in watched.enumerated() { if let a = w.item.accessLog()?.events.last { ev("accessLog", ["element": k, "stalls": a.numberOfStalls, "dropped": a.numberOfDroppedVideoFrames, "watched": a.durationWatched]) } }
    let srv = (try? Data(contentsOf: URL(string: "http://localhost:\(port)/log/\(sid)")!)).flatMap { try? JSONSerialization.jsonObject(with: $0) } ?? NSNull()
    let v = ProcessInfo.processInfo.operatingSystemVersion, avf = Bundle(for: AVPlayer.self).infoDictionary?["CFBundleVersion"] as? String ?? "?"
    let r: [String: Any] = ["job": job, "F": F, "E": E, "V": "AVFoundation \(avf), macOS \(v.majorVersion).\(v.minorVersion).\(v.patchVersion)", "server": srv]
    try! FileManager.default.createDirectory(atPath: out, withIntermediateDirectories: true)
    try! JSONSerialization.data(withJSONObject: r).write(to: URL(fileURLWithPath: "\(out)/\(clean(id, true)).json"))
    print("ok", id, "frames", F.count); exit(0)
}
player.play()
app.run()
