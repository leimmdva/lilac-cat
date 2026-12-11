import AppKit
import QuartzCore

/// The cat's brain: where it is, what it is doing, and which frame is on screen.
///
/// Keeping it light on the machine:
/// - one non-repeating timer, rescheduled after each tick at the rate the current activity needs
///   (24 Hz while moving, the animation's own 2–6 fps while resting, 2 Hz while asleep);
/// - drawing is a single CALayer whose contents change only when the frame changes;
/// - window positions are read at most ~12 times a second right after a window moved,
///   every 0.3 s while standing on a window, every 1 s otherwise and every 3 s while asleep;
/// - everything stops while the Mac or its screens sleep, or while the cat is hidden.
final class PetController: NSObject {
    // MARK: Parts
    private let atlas: SpriteAtlas
    private let panel: PetPanel
    private let view: PetView
    private let surfaces = SurfaceTracker()

    private var scale: CGFloat
    private var frameW: CGFloat { atlas.frameSize.width * scale }
    private var frameH: CGFloat { atlas.frameSize.height * scale }
    /// Transparent sprite rows under the paws.
    private let feetOffset: CGFloat = 2

    // MARK: Physics (Cocoa global coordinates; `pos` is the point between the paws)
    private var pos = CGPoint.zero
    private var vy: CGFloat = 0
    private var dir: CGFloat = 1
    private var surfaceID: Int?
    private var edgeChoice: Bool?

    // MARK: Behaviour
    private enum Mode { case still, walking(CGFloat), falling, held, sleeping(untilUserReturns: Bool) }
    private enum Pose { case standing, sitting, sittingFront, lying }
    private var mode: Mode = .falling
    private var pose: Pose = .standing
    private var modeEnds = Double.infinity
    private var restLoop = "idle"
    private var flavors: [String] = []
    private var nextFlavor = Double.infinity

    // MARK: Animation
    private var anim: Animation
    private var frameIndex = 0
    private var frameTime = 0.0
    private var looping = true
    private var onFinish: (() -> Void)?
    private var shownImage: CGImage?
    private var shownDir: CGFloat = 0

    // MARK: Run state
    private var timer: Timer?
    private var lastTick = CACurrentMediaTime()
    private var suspended = false
    private(set) var isHidden = false

    // MARK: Mouse
    private var dragging = false
    private var mouseDownAt: CGPoint?
    private var hoverStart: Double?
    private var petting = false

    init(atlas: SpriteAtlas) {
        self.atlas = atlas
        let s = CGFloat(Settings.scale)
        scale = s
        let size = CGSize(width: atlas.frameSize.width * s, height: atlas.frameSize.height * s)
        panel = PetPanel(size: size)
        view = PetView(frame: NSRect(origin: .zero, size: size))
        panel.contentView = view
        anim = atlas.animations["idle"] ?? atlas.animations.values.first!
        super.init()
        view.onMouseDown = { [weak self] in self?.mouseDown() }
        view.onMouseDragged = { [weak self] in self?.mouseDragged() }
        view.onMouseUp = { [weak self] in self?.mouseUp() }
    }

    // MARK: - Lifecycle

    func start() {
        surfaces.catHeight = frameH
        surfaces.refresh()
        dropFromTop()
        panel.orderFrontRegardless()
        observeSystem()
        lastTick = CACurrentMediaTime()
        schedule(after: 0.05)
    }

    func setHidden(_ hidden: Bool) {
        isHidden = hidden
        if hidden {
            timer?.invalidate()
            panel.orderOut(nil)
        } else {
            panel.orderFrontRegardless()
            lastTick = CACurrentMediaTime()
            schedule(after: 0.05)
        }
    }

    func setScale(_ newScale: Int) {
        Settings.scale = newScale
        scale = CGFloat(newScale)
        panel.setContentSize(CGSize(width: frameW, height: frameH))
        view.frame = NSRect(x: 0, y: 0, width: frameW, height: frameH)
        surfaces.catHeight = frameH
        shownImage = nil
        render()
    }

    func napNow() {
        guard !isHidden else { return }
        fallAsleep(untilUserReturns: false)
    }

    /// Drops the cat from the top of the screen under the mouse.
    func dropFromTop() {
        let mouse = NSEvent.mouseLocation
        let screen = NSScreen.screens.first { $0.frame.contains(mouse) } ?? NSScreen.main ?? NSScreen.screens[0]
        let x = min(max(mouse.x, screen.frame.minX + frameW), screen.frame.maxX - frameW)
        pos = CGPoint(x: x, y: screen.visibleFrame.maxY - frameH)
        startFalling()
        render()
    }

    private func observeSystem() {
        let ws = NSWorkspace.shared.notificationCenter
        for name in [NSWorkspace.willSleepNotification, NSWorkspace.screensDidSleepNotification,
                     NSWorkspace.sessionDidResignActiveNotification] {
            ws.addObserver(self, selector: #selector(suspend), name: name, object: nil)
        }
        for name in [NSWorkspace.didWakeNotification, NSWorkspace.screensDidWakeNotification,
                     NSWorkspace.sessionDidBecomeActiveNotification] {
            ws.addObserver(self, selector: #selector(resume), name: name, object: nil)
        }
        NotificationCenter.default.addObserver(self, selector: #selector(screensChanged),
                                               name: NSApplication.didChangeScreenParametersNotification, object: nil)
    }

    @objc private func suspend() {
        suspended = true
        timer?.invalidate()
    }

    @objc private func resume() {
        guard suspended else { return }
        suspended = false
        guard !isHidden else { return }
        lastTick = CACurrentMediaTime()
        surfaces.refresh()
        schedule(after: 0.1)
    }

    @objc private func screensChanged() {
        surfaces.refresh()
        if !NSScreen.screens.contains(where: { $0.frame.insetBy(dx: -10, dy: -10).contains(pos) }) {
            dropFromTop()
        }
    }

    // MARK: - Tick

    private func schedule(after interval: Double) {
        timer?.invalidate()
        guard !suspended, !isHidden else { return }
        let t = Timer(timeInterval: interval, target: self, selector: #selector(tick), userInfo: nil, repeats: false)
        t.tolerance = interval * 0.1
        RunLoop.main.add(t, forMode: .common)
        timer = t
    }

    @objc private func tick() {
        let now = CACurrentMediaTime()
        let dt = min(now - lastTick, 0.25)
        lastTick = now

        surfaces.refreshIfNeeded(now: now, interval: refreshInterval(now))
        updateMouse(now)
        updatePhysics(dt)
        advanceAnimation(dt)
        if now >= modeEnds {
            decideNext()
        } else if now >= nextFlavor {
            playFlavor()
        }
        render()
        schedule(after: tickInterval(now))
    }

    private func refreshInterval(_ now: Double) -> Double {
        switch mode {
        case .sleeping: return 3
        case .held: return 0.5
        default:
            if let id = surfaceID, id >= 0 {
                return surfaces.recentlyChanged(now: now) ? 0.08 : 0.3
            }
            return 1
        }
    }

    private func tickInterval(_ now: Double) -> Double {
        var interval = 1 / anim.fps
        switch mode {
        case .walking, .falling, .held: interval = 1.0 / 24
        default: break
        }
        if let id = surfaceID, id >= 0, surfaces.recentlyChanged(now: now) {
            interval = min(interval, 0.08)   // follow a window that is being dragged
        }
        return interval
    }

    // MARK: - Physics

    private func updatePhysics(_ dt: Double) {
        switch mode {
        case .held:
            return
        case .falling:
            vy = max(vy - 2400 * CGFloat(dt), -1800)
            let newY = pos.y + vy * CGFloat(dt)
            if let s = surfaces.landing(x: pos.x, from: pos.y, to: newY) {
                pos.y = s.y
                surfaceID = s.id
                vy = 0
                land()
            } else {
                pos.y = newY
                if pos.y < surfaces.lowestY - frameH * 2 { dropFromTop() }
            }
            return
        case .walking(let speed):
            pos.x += dir * speed * CGFloat(dt)
            handleEdges()
        case .still, .sleeping:
            break
        }
        stayOnSurface()
    }

    /// Near the end of a ledge the cat either turns around or, if there is somewhere lower to land, sometimes jumps down.
    private func handleEdges() {
        guard let s = surfaces.segment(id: surfaceID, x: pos.x) else { return }
        let margin = frameW * 0.22
        let nearEdge = (dir > 0 && pos.x > s.maxX - margin) || (dir < 0 && pos.x < s.minX + margin)
        guard nearEdge else { edgeChoice = nil; return }
        if edgeChoice == nil {
            let below = surfaces.hasSurfaceBelow(x: pos.x + dir * margin * 2, y: s.y)
            edgeChoice = below && Double.random(in: 0..<1) < 0.35
        }
        if edgeChoice == false {
            dir = -dir
            edgeChoice = nil
        }
    }

    /// Keeps the paws on the surface (and moves with a window that is being dragged); falls when it is gone.
    private func stayOnSurface() {
        if let s = surfaces.segment(id: surfaceID, x: pos.x) {
            pos.y = s.y
        } else if let s = surfaces.support(x: pos.x, y: pos.y) {
            surfaceID = s.id
            pos.y = s.y
        } else {
            startFalling()
        }
    }

    private func startFalling() {
        mode = .falling
        surfaceID = nil
        vy = 0
        petting = false
        modeEnds = .infinity
        nextFlavor = .infinity
        play("held")
    }

    private func land() {
        pose = .standing
        mode = .still
        play("blink", loop: false) { [weak self] in self?.play("idle") }
        modeEnds = CACurrentMediaTime() + 0.6
    }

    // MARK: - Animation

    private func play(_ name: String, loop: Bool = true, then: (() -> Void)? = nil) {
        guard let next = atlas.animations[name] else { then?(); return }
        if loop, looping, next.name == anim.name, onFinish == nil { return }
        anim = next
        frameIndex = 0
        frameTime = 0
        looping = loop
        onFinish = then
    }

    private func advanceAnimation(_ dt: Double) {
        frameTime += dt
        let secondsPerFrame = 1 / anim.fps
        while frameTime >= secondsPerFrame * 0.98 {
            frameTime -= secondsPerFrame
            if frameIndex + 1 < anim.frames.count {
                frameIndex += 1
            } else if looping {
                frameIndex = 0
            } else {
                frameTime = 0
                let finished = onFinish
                onFinish = nil
                finished?()
                return
            }
        }
    }

    private func render() {
        let origin = CGPoint(x: (pos.x - frameW / 2).rounded(), y: (pos.y - feetOffset * scale).rounded())
        if panel.frame.origin != origin { panel.setFrameOrigin(origin) }
        let image = anim.frames[min(frameIndex, anim.frames.count - 1)]
        if image !== shownImage || dir != shownDir {
            view.sprite.contents = image
            view.sprite.setAffineTransform(dir < 0 ? CGAffineTransform(scaleX: -1, y: 1) : .identity)
            shownImage = image
            shownDir = dir
        }
    }

    // MARK: - Decisions

    private func decideNext() {
        let now = CACurrentMediaTime()
        nextFlavor = .infinity
        let idle = UserActivity.idleSeconds()

        if case .sleeping(let untilUserReturns) = mode {
            if untilUserReturns && idle > 2 {
                modeEnds = now + 2      // keep sleeping, check again soon
            } else {
                wakeUp()
            }
            return
        }
        if idle > Settings.sleepAfterIdle {
            fallAsleep(untilUserReturns: true)
            return
        }

        let choices: [(Double, () -> Void)] = [
            (30, { self.walk() }),
            (4, { self.walk(run: true) }),
            (8, { self.rest("idle", pose: .standing, for: 3...6, flavors: ["blink"]) }),
            (14, { self.sit() }),
            (14, { self.sitFront() }),
            (7, { self.rest("loaf", pose: .lying, for: 10...25, flavors: []) }),
            (6, { self.oneShot(["groom_paw", "groom_paw"], pose: .sitting, then: "sit") }),
            (5, { self.rest("groom_body", pose: .sitting, for: 3...6, flavors: []) }),
            (4, { self.oneShot(["front_groom", "front_groom"], pose: .sittingFront, then: "front_sit") }),
            (3, { self.oneShot(["stretch"], pose: .standing, then: "idle") }),
            (3, { self.yawn() }),
            (2, { self.fallAsleep(untilUserReturns: false) }),
        ]
        var r = Double.random(in: 0..<choices.reduce(0) { $0 + $1.0 })
        for (weight, action) in choices {
            if r < weight { action(); return }
            r -= weight
        }
        walk()
    }

    private func walk(run: Bool = false, keepDirection: Bool = false) {
        if !keepDirection, Bool.random() { dir = -dir }
        pose = .standing
        edgeChoice = nil
        // Ground speed matches the stride drawn in the sprites (sprite pixels per second).
        mode = .walking((run ? 32 : 12) * scale)
        play(run ? "run" : "walk")
        modeEnds = CACurrentMediaTime() + (run ? Double.random(in: 1.5...3) : Double.random(in: 4...10))
    }

    private func rest(_ loop: String, pose newPose: Pose, for seconds: ClosedRange<Double>, flavors: [String], intro: String? = nil) {
        mode = .still
        pose = newPose
        restLoop = loop
        self.flavors = flavors
        if let intro {
            play(intro, loop: false) { [weak self] in self?.play(loop) }
        } else {
            play(loop)
        }
        let now = CACurrentMediaTime()
        modeEnds = now + Double.random(in: seconds)
        nextFlavor = flavors.isEmpty ? .infinity : now + Double.random(in: 3...7)
    }

    private func sit() {
        rest("sit", pose: .sitting, for: 8...18, flavors: ["yawn", "groom_paw"],
             intro: pose == .standing ? "sit_down" : nil)
    }

    private func sitFront() {
        rest("front_sit", pose: .sittingFront, for: 8...18,
             flavors: ["front_blink", "front_look", "front_blink", "front_yawn", "front_groom"])
    }

    private func yawn() {
        if pose == .sittingFront {
            oneShot(["front_yawn"], pose: .sittingFront, then: "front_sit")
        } else {
            oneShot(["yawn"], pose: .sitting, then: "sit")
        }
    }

    /// Plays some animations once, then rests in `loop` for a few seconds.
    private func oneShot(_ names: [String], pose newPose: Pose, then loop: String) {
        mode = .still
        pose = newPose
        restLoop = loop
        flavors = []
        modeEnds = .infinity
        nextFlavor = .infinity
        playChain(names) { [weak self] in
            guard let self else { return }
            self.play(loop)
            self.modeEnds = CACurrentMediaTime() + Double.random(in: 2...5)
        }
    }

    private func playChain(_ names: [String], then done: @escaping () -> Void) {
        guard let first = names.first else { done(); return }
        play(first, loop: false) { [weak self] in self?.playChain(Array(names.dropFirst()), then: done) }
    }

    private func playFlavor() {
        guard case .still = mode, let name = flavors.randomElement() else { return }
        nextFlavor = .infinity
        play(name, loop: false) { [weak self] in
            guard let self else { return }
            self.play(self.restLoop)
            self.nextFlavor = CACurrentMediaTime() + Double.random(in: 4...9)
        }
    }

    private func fallAsleep(untilUserReturns: Bool) {
        let front = Bool.random()
        mode = .sleeping(untilUserReturns: untilUserReturns)
        pose = .lying
        nextFlavor = .infinity
        playChain([front ? "front_yawn" : "yawn"]) { [weak self] in self?.play(front ? "front_sleep" : "sleep") }
        modeEnds = CACurrentMediaTime() + (untilUserReturns ? 5 : Double.random(in: 40...120))
    }

    private func wakeUp() {
        oneShot(["stretch"], pose: .standing, then: "idle")
    }

    // MARK: - Mouse

    /// The panel only takes clicks on the cat's visible pixels; everywhere else they go to the windows behind.
    private func updateMouse(_ now: Double) {
        let mouse = NSEvent.mouseLocation
        let over = isOpaque(at: mouse)
        if !dragging { panel.ignoresMouseEvents = !over }

        var pettable = false
        if case .still = mode { pettable = true }
        if case .walking = mode { pettable = true }

        if over && !dragging && (pettable || petting) {
            if hoverStart == nil { hoverStart = now }
            if !petting, let start = hoverStart, now - start > 0.7 { startPetting() }
        } else {
            hoverStart = nil
            if petting { stopPetting() }
        }
    }

    private func isOpaque(at point: CGPoint) -> Bool {
        let f = panel.frame
        guard f.contains(point) else { return false }
        let w = Int(atlas.frameSize.width), h = Int(atlas.frameSize.height)
        var px = Int((point.x - f.minX) / scale)
        let py = Int((f.maxY - point.y) / scale)
        if dir < 0 { px = w - 1 - px }
        guard px >= 0, px < w, py >= 0, py < h else { return false }
        let mask = anim.masks[min(frameIndex, anim.masks.count - 1)]
        return mask[py * w + px]
    }

    private func startPetting() {
        petting = true
        mode = .still
        nextFlavor = .infinity
        modeEnds = .infinity
        if pose == .sitting {
            play("happy")
        } else {
            pose = .sittingFront
            restLoop = "front_sit"
            play("front_happy")
        }
    }

    private func stopPetting() {
        petting = false
        play(restLoop)
        modeEnds = CACurrentMediaTime() + 1.5
    }

    private func mouseDown() {
        mouseDownAt = NSEvent.mouseLocation
        dragging = false
    }

    private func mouseDragged() {
        let mouse = NSEvent.mouseLocation
        if !dragging, let start = mouseDownAt, hypot(mouse.x - start.x, mouse.y - start.y) > 4 {
            dragging = true
            petting = false
            mode = .held
            surfaceID = nil
            modeEnds = .infinity
            nextFlavor = .infinity
            play("held")
            schedule(after: 1.0 / 24)
        }
        guard dragging else { return }
        // Hold the cat by the scruff: the cursor sits just below the top of the sprite.
        pos = CGPoint(x: mouse.x, y: mouse.y - frameH + 7 * scale + feetOffset * scale)
        render()
    }

    private func mouseUp() {
        defer { mouseDownAt = nil }
        if dragging {
            dragging = false
            startFalling()
            schedule(after: 1.0 / 24)
            return
        }
        // A click startles the cat; it then runs away from the cursor.
        let mouse = NSEvent.mouseLocation
        petting = false
        mode = .still
        pose = .standing
        modeEnds = .infinity
        nextFlavor = .infinity
        play("surprised", loop: false) { [weak self] in
            guard let self else { return }
            self.dir = mouse.x < self.pos.x ? 1 : -1
            self.walk(run: true, keepDirection: true)
        }
        schedule(after: 1.0 / 24)
    }
}
