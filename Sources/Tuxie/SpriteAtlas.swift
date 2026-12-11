import AppKit
import ImageIO

/// One animation: its frames, an alpha mask per frame (for click-through), and its speed.
struct Animation {
    let name: String
    let frames: [CGImage]
    /// Row-major, top row first: `true` where the pixel is visible.
    let masks: [[Bool]]
    let fps: Double
}

enum SpriteError: Error, CustomStringConvertible {
    case missingFolder
    case badSheet(String)

    var description: String {
        switch self {
        case .missingFolder: return "The sprites folder was not found in the app bundle."
        case .badSheet(let name): return "Could not read the sprite sheet \(name)."
        }
    }
}

/// Loads the sprite sheets listed in `sprites/animations.json`.
/// Each sheet is one row of equally sized frames, left to right.
final class SpriteAtlas {
    private(set) var animations: [String: Animation] = [:]
    let frameSize: CGSize

    private struct Meta: Decodable {
        let frames: Int
        let fps: Double
        let frameSize: [Int]
        let sheet: String
    }

    init() throws {
        let folder = try SpriteAtlas.spritesFolder()
        let data = try Data(contentsOf: folder.appendingPathComponent("animations.json"))
        let meta = try JSONDecoder().decode([String: Meta].self, from: data)

        var size = CGSize(width: 64, height: 48)
        for (name, info) in meta {
            let w = info.frameSize[0], h = info.frameSize[1]
            size = CGSize(width: w, height: h)
            let url = folder.appendingPathComponent(info.sheet)
            guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
                  let sheet = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
                throw SpriteError.badSheet(info.sheet)
            }
            var frames: [CGImage] = []
            var masks: [[Bool]] = []
            for i in 0..<info.frames {
                guard let frame = sheet.cropping(to: CGRect(x: i * w, y: 0, width: w, height: h)) else { continue }
                frames.append(frame)
                masks.append(SpriteAtlas.alphaMask(of: frame))
            }
            if !frames.isEmpty {
                animations[name] = Animation(name: name, frames: frames, masks: masks, fps: max(info.fps, 1))
            }
        }
        frameSize = size
    }

    /// Inside the .app the sprites live in Contents/Resources; with `swift run` they are in the SwiftPM bundle.
    private static func spritesFolder() throws -> URL {
        if let url = Bundle.main.url(forResource: "sprites", withExtension: nil) {
            return url
        }
        if let url = Bundle.module.url(forResource: "sprites", withExtension: nil) {
            return url
        }
        throw SpriteError.missingFolder
    }

    private static func alphaMask(of image: CGImage) -> [Bool] {
        let w = image.width, h = image.height
        var pixels = [UInt8](repeating: 0, count: w * h * 4)
        pixels.withUnsafeMutableBytes { buffer in
            guard let ctx = CGContext(data: buffer.baseAddress, width: w, height: h,
                                      bitsPerComponent: 8, bytesPerRow: w * 4,
                                      space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return }
            ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        }
        // Bitmap memory starts with the top row of the image.
        return (0..<(w * h)).map { pixels[$0 * 4 + 3] > 0 }
    }
}
