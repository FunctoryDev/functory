// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "FunctorySdk",
    platforms: [.macOS(.v12), .iOS(.v15)],
    products: [
        .library(name: "FunctorySdk", targets: ["FunctorySdk"]),
    ],
    targets: [
        .target(name: "FunctorySdk"),
    ]
)
