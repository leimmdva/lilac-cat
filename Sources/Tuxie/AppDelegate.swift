import AppKit
import ServiceManagement

/// Menu bar icon and menu.
final class AppDelegate: NSObject, NSApplicationDelegate {
    private var statusItem: NSStatusItem?
    private var pet: PetController?

    func applicationDidFinishLaunching(_ notification: Notification) {
        do {
            let atlas = try SpriteAtlas()
            let controller = PetController(atlas: atlas)
            pet = controller
            controller.start()
        } catch {
            let alert = NSAlert()
            alert.messageText = "Tuxie could not load her sprites"
            alert.informativeText = "\(error)"
            alert.runModal()
            NSApp.terminate(nil)
            return
        }
        let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        item.button?.image = NSImage(systemSymbolName: "pawprint.fill", accessibilityDescription: "Tuxie")
        statusItem = item
        rebuildMenu()
    }

    private func rebuildMenu() {
        let menu = NSMenu()
        let hidden = pet?.isHidden ?? false
        menu.addItem(item(hidden ? "Show Tuxie" : "Hide Tuxie", #selector(toggleHidden)))
        menu.addItem(item("Take a Nap", #selector(nap)))
        menu.addItem(item("Come Here", #selector(comeHere)))
        menu.addItem(.separator())

        let sizeMenu = NSMenu()
        for size in 1...4 {
            let sizeItem = item("\(size)×", #selector(setSize(_:)))
            sizeItem.tag = size
            sizeItem.state = Settings.scale == size ? .on : .off
            sizeMenu.addItem(sizeItem)
        }
        let sizeParent = NSMenuItem(title: "Size", action: nil, keyEquivalent: "")
        sizeParent.submenu = sizeMenu
        menu.addItem(sizeParent)

        let login = item("Open at Login", #selector(toggleLogin))
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
        menu.addItem(login)
        menu.addItem(.separator())
        menu.addItem(item("Quit Tuxie", #selector(quit), key: "q"))
        statusItem?.menu = menu
    }

    private func item(_ title: String, _ action: Selector, key: String = "") -> NSMenuItem {
        let menuItem = NSMenuItem(title: title, action: action, keyEquivalent: key)
        menuItem.target = self
        return menuItem
    }

    @objc private func toggleHidden() {
        guard let pet else { return }
        pet.setHidden(!pet.isHidden)
        rebuildMenu()
    }

    @objc private func nap() { pet?.napNow() }

    @objc private func comeHere() {
        if pet?.isHidden == true { pet?.setHidden(false) }
        pet?.dropFromTop()
        rebuildMenu()
    }

    @objc private func setSize(_ sender: NSMenuItem) {
        pet?.setScale(sender.tag)
        rebuildMenu()
    }

    @objc private func toggleLogin() {
        do {
            if SMAppService.mainApp.status == .enabled {
                try SMAppService.mainApp.unregister()
            } else {
                try SMAppService.mainApp.register()
            }
        } catch {
            NSSound.beep()
        }
        rebuildMenu()
    }

    @objc private func quit() { NSApp.terminate(nil) }
}
