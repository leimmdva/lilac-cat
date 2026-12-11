import Foundation
import CoreGraphics

/// User preferences, stored in UserDefaults.
enum Settings {
    /// How many screen points one sprite pixel takes (1–4). Default 2.
    static var scale: Int {
        get {
            let value = UserDefaults.standard.integer(forKey: "scale")
            return (1...4).contains(value) ? value : 2
        }
        set { UserDefaults.standard.set(newValue, forKey: "scale") }
    }

    /// Seconds without keyboard/mouse input before the cat goes to sleep.
    static var sleepAfterIdle: Double {
        let value = UserDefaults.standard.double(forKey: "sleepAfterIdle")
        return value > 0 ? value : 180
    }
}

/// How long the user has been away from the keyboard and mouse.
/// Needs no special permission.
enum UserActivity {
    static func idleSeconds() -> Double {
        let types: [CGEventType] = [.mouseMoved, .keyDown, .leftMouseDown, .rightMouseDown, .scrollWheel]
        return types
            .map { CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: $0) }
            .min() ?? 0
    }
}
