import AppKit

// Tuxie runs as a menu bar accessory: no Dock icon, no main window.
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
app.run()
