// Draws a caption for a film as a see-through picture: caption.swift <out.png> <width> <height> <title> <line below>
import AppKit

let words = CommandLine.arguments
guard words.count == 6, let width = Int(words[2]), let height = Int(words[3]) else {
    FileHandle.standardError.write("Usage: caption.swift <out.png> <width> <height> <title> <line below>\n".data(using: .utf8)!)
    exit(1)
}
let picture = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height, bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: picture)
let unit = CGFloat(height) / 1080
let shadow = NSShadow()
shadow.shadowColor = NSColor.black.withAlphaComponent(0.75)
shadow.shadowBlurRadius = 10 * unit
shadow.shadowOffset = NSSize(width: 0, height: -2 * unit)

func draw(_ text: String, size: CGFloat, weight: String, y: CGFloat) {
    let font = NSFont(name: weight, size: size * unit) ?? NSFont.boldSystemFont(ofSize: size * unit)
    let look: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.white, .shadow: shadow]
    NSAttributedString(string: text, attributes: look).draw(at: NSPoint(x: 70 * unit, y: y * unit))
}

draw(words[4], size: 68, weight: "AvenirNext-Bold", y: 104)
draw(words[5], size: 36, weight: "AvenirNext-DemiBold", y: 58)
guard let png = picture.representation(using: .png, properties: [:]) else {
    FileHandle.standardError.write("Could not make the picture.\n".data(using: .utf8)!)
    exit(1)
}
try png.write(to: URL(fileURLWithPath: words[1]))
