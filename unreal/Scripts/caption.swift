// Draws a caption for a film as a see-through picture:
//   caption.swift <out.png> <width> <height> <title> <line below> [<x> <y> <name> ...]
// The names are put at pixels counted from the top left, for places on a map.
import AppKit

let words = CommandLine.arguments
guard words.count >= 6, words.count % 3 == 0, let width = Int(words[2]), let height = Int(words[3]) else {
    FileHandle.standardError.write("Usage: caption.swift <out.png> <width> <height> <title> <line below> [<x> <y> <name> ...]\n".data(using: .utf8)!)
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

func draw(_ text: String, size: CGFloat, weight: String, x: CGFloat = 70, y: CGFloat) {
    let font = NSFont(name: weight, size: size * unit) ?? NSFont.boldSystemFont(ofSize: size * unit)
    let look: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.white, .shadow: shadow]
    NSAttributedString(string: text, attributes: look).draw(at: NSPoint(x: x * unit, y: y * unit))
}

draw(words[4], size: 68, weight: "AvenirNext-Bold", y: 104)
draw(words[5], size: 36, weight: "AvenirNext-DemiBold", y: 58)
for k in stride(from: 6, to: words.count, by: 3) {
    guard let x = Double(words[k]), let y = Double(words[k + 1]) else { continue }
    let spot = NSPoint(x: x, y: Double(height) - y)
    NSColor.white.setFill()
    NSBezierPath(ovalIn: NSRect(x: spot.x - 9 * unit, y: spot.y - 9 * unit, width: 18 * unit, height: 18 * unit)).fill()
    NSColor(red: 0.2, green: 0.14, blue: 0.12, alpha: 1).setFill()
    NSBezierPath(ovalIn: NSRect(x: spot.x - 6 * unit, y: spot.y - 6 * unit, width: 12 * unit, height: 12 * unit)).fill()
    draw(words[k + 2], size: 34, weight: "AvenirNext-Bold", x: spot.x / unit + 16, y: spot.y / unit - 22)
}
guard let png = picture.representation(using: .png, properties: [:]) else {
    FileHandle.standardError.write("Could not make the picture.\n".data(using: .utf8)!)
    exit(1)
}
try png.write(to: URL(fileURLWithPath: words[1]))
