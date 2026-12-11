// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "Tuxie",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(
            name: "Tuxie",
            path: "Sources/Tuxie",
            resources: [.copy("Resources/sprites")]
        )
    ]
)
