// Helper for src/11_capture_figures.mjs (macOS only; built by `make figures`).
//
// Chrome stalls when it has to send back one very large screenshot, so the capture script takes a figure as a
// grid of smaller pieces. This program joins the pieces into one PNG, pixel for pixel, and then checks that every
// row of every piece came through unchanged. It exits with an error if any row differs.
//
// usage: stitch_png out.png COLS piece1.png piece2.png ...   (pieces in reading order: left to right, top to bottom)
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

func load(_ path: String) -> CGImage {
  guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
        let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { fatalError("cannot read \(path)") }
  return img
}
let a = CommandLine.arguments
guard a.count >= 4, let cols = Int(a[2]), cols > 0, (a.count - 3) % cols == 0 else {
  fatalError("usage: stitch_png out.png COLS piece1.png piece2.png ...")
}
let pieces = a[3...].map(load)
let rows = pieces.count / cols
// every piece in a column has that column's width, every piece in a row has that row's height
let colW = (0..<cols).map { pieces[$0].width }, rowH = (0..<rows).map { pieces[$0 * cols].height }
for (i, p) in pieces.enumerated() where p.width != colW[i % cols] || p.height != rowH[i / cols] {
  fatalError("piece \(i + 1) is \(p.width)x\(p.height), expected \(colW[i % cols])x\(rowH[i / cols])")
}
let W = colW.reduce(0, +), H = rowH.reduce(0, +)
let cs = CGColorSpace(name: CGColorSpace.sRGB)!
let info = CGImageAlphaInfo.premultipliedLast.rawValue
func context(_ w: Int, _ h: Int) -> CGContext {
  let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4, space: cs, bitmapInfo: info)!
  c.interpolationQuality = .none
  return c
}
let out = context(W, H)
func origin(_ i: Int) -> (Int, Int) {   // top-left corner of piece i, counted from the top of the image
  (colW[0..<(i % cols)].reduce(0, +), rowH[0..<(i / cols)].reduce(0, +))
}
// CoreGraphics puts the origin at the bottom left
for (i, p) in pieces.enumerated() {
  let (x, y) = origin(i)
  out.draw(p, in: CGRect(x: x, y: H - y - p.height, width: p.width, height: p.height))
}
let img = out.makeImage()!

// check: each piece drawn alone into the same pixel format must match its region of the joined image byte for byte
let all = out.data!.assumingMemoryBound(to: UInt8.self)
var bad = 0
for (i, p) in pieces.enumerated() {
  let w = p.width, h = p.height, (ox, oy) = origin(i)
  let c = context(w, h); c.draw(p, in: CGRect(x: 0, y: 0, width: w, height: h))
  let one = c.data!.assumingMemoryBound(to: UInt8.self)
  for y in 0..<h { if memcmp(one + y * w * 4, all + ((oy + y) * W + ox) * 4, w * 4) != 0 { bad += 1 } }   // in memory, row 0 is the top row
}
let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: a[1]) as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest, img, nil)
guard CGImageDestinationFinalize(dest) else { fatalError("cannot write \(a[1])") }
print("stitched \(pieces.count) pieces -> \(W)x\(H) \(a[1]); rows differing from pieces: \(bad)")
exit(bad == 0 ? 0 : 3)
