import AppKit
import QuartzCore

/// A horizontal line the cat can stand on, in Cocoa global coordinates (origin bottom-left).
struct Surface {
    /// Window number for window tops; negative for a screen's floor (top of the Dock or bottom of the screen).
    let id: Int
    let y: CGFloat
    let minX: CGFloat
    let maxX: CGFloat

    func contains(x: CGFloat) -> Bool { minX <= x && x <= maxX }
}

/// Finds the places the cat can walk: the floor of each screen (on top of the Dock when it is
/// at the bottom) and the visible part of each window's top edge (its title bar or tab bar).
///
/// Uses `CGWindowListCopyWindowInfo`, which gives window positions without any permission.
/// It is only called a few times a second at most, and rarely while the cat rests.
final class SurfaceTracker {
    private(set) var surfaces: [Surface] = []
    /// Height of the cat in points, so it is never placed where it would hit the menu bar.
    var catHeight: CGFloat = 96

    private var lastRefresh = -Double.infinity
    private var lastChange = -Double.infinity
    private var signature: [Int: [CGFloat]] = [:]

    var lowestY: CGFloat { surfaces.map(\.y).min() ?? 0 }

    /// True for a short while after any window moved, so the cat can follow a dragged window closely.
    func recentlyChanged(now: Double) -> Bool { now - lastChange < 1.5 }

    func refreshIfNeeded(now: Double, interval: Double) {
        guard now - lastRefresh >= interval else { return }
        refresh(now: now)
    }

    func refresh(now: Double = CACurrentMediaTime()) {
        lastRefresh = now
        let screens = NSScreen.screens
        guard let primary = screens.first else { return }
        let primaryTop = primary.frame.maxY
        var result: [Surface] = []

        // Floors: visibleFrame.minY is the top of the Dock when the Dock is at the bottom.
        for (index, screen) in screens.enumerated() {
            result.append(Surface(id: -1 - index, y: screen.visibleFrame.minY,
                                  minX: screen.frame.minX, maxX: screen.frame.maxX))
        }

        // Window tops, front to back. Windows in front hide parts of the edges behind them.
        let options: CGWindowListOption = [.optionOnScreenOnly, .excludeDesktopElements]
        let info = (CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]]) ?? []
        let myPID = ProcessInfo.processInfo.processIdentifier
        var inFront: [CGRect] = []

        for window in info {
            guard (window[kCGWindowLayer as String] as? Int) == 0,
                  (window[kCGWindowOwnerPID as String] as? Int32) != myPID,
                  let number = window[kCGWindowNumber as String] as? Int,
                  let boundsDict = window[kCGWindowBounds as String] as? NSDictionary,
                  let cgBounds = CGRect(dictionaryRepresentation: boundsDict as CFDictionary)
            else { continue }
            if let alpha = window[kCGWindowAlpha as String] as? Double, alpha < 0.1 { continue }

            // Quartz window coordinates start at the top-left of the primary screen; flip to Cocoa.
            let rect = CGRect(x: cgBounds.minX, y: primaryTop - cgBounds.maxY,
                              width: cgBounds.width, height: cgBounds.height)
            defer { inFront.append(rect) }
            guard rect.width >= 160, rect.height >= 80 else { continue }

            let top = rect.maxY
            guard let screen = screens.first(where: {
                $0.frame.minX <= rect.midX && rect.midX <= $0.frame.maxX &&
                $0.frame.minY <= top && top <= $0.frame.maxY + 1
            }) else { continue }
            // No room above a window that reaches the menu bar.
            guard top + catHeight * 0.6 < screen.visibleFrame.maxY else { continue }

            var segments = [(max(rect.minX, screen.frame.minX) + 4, min(rect.maxX, screen.frame.maxX) - 4)]
            for other in inFront where other.minY < top + catHeight * 0.5 && other.maxY > top - 4 {
                segments = subtract(segments, other.minX, other.maxX)
            }
            for (a, b) in segments where b - a >= 40 {
                result.append(Surface(id: number, y: top, minX: a, maxX: b))
            }
        }

        var newSignature: [Int: [CGFloat]] = [:]
        for s in result where s.id >= 0 {
            newSignature[s.id, default: []] += [s.y, s.minX, s.maxX]
        }
        if newSignature != signature { lastChange = now }
        signature = newSignature
        surfaces = result
    }

    /// The segment of surface `id` under `x`, if the cat is still on it.
    func segment(id: Int?, x: CGFloat) -> Surface? {
        guard let id else { return nil }
        return surfaces.first { $0.id == id && $0.contains(x: x) }
    }

    /// Any surface right under the paws.
    func support(x: CGFloat, y: CGFloat) -> Surface? {
        surfaces.filter { $0.contains(x: x) && abs($0.y - y) <= 4 }.max { $0.y < $1.y }
    }

    /// The highest surface crossed while falling from `oldY` to `newY`.
    func landing(x: CGFloat, from oldY: CGFloat, to newY: CGFloat) -> Surface? {
        surfaces.filter { $0.contains(x: x) && $0.y <= oldY + 0.5 && $0.y >= newY }.max { $0.y < $1.y }
    }

    func hasSurfaceBelow(x: CGFloat, y: CGFloat) -> Bool {
        surfaces.contains { $0.contains(x: x) && $0.y < y - 12 }
    }

    func floor(near x: CGFloat) -> Surface? {
        surfaces.first { $0.id < 0 && $0.contains(x: x) } ?? surfaces.first { $0.id < 0 }
    }

    private func subtract(_ segments: [(CGFloat, CGFloat)], _ a: CGFloat, _ b: CGFloat) -> [(CGFloat, CGFloat)] {
        var out: [(CGFloat, CGFloat)] = []
        for (start, end) in segments {
            if b <= start || a >= end { out.append((start, end)); continue }
            if a > start { out.append((start, a)) }
            if b < end { out.append((b, end)) }
        }
        return out
    }
}
