import Foundation
import Vision
import AppKit
// usage: ocr <png>...  -> prints "== file" then one line per recognized text line:
//   x0 y0 x1 y1 <tab> text      (the line's box as fractions of the page, y measured from the top)
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("== \(path) FAILED"); continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    print("== \(path)")
    for o in (req.results ?? []) {
        if let t = o.topCandidates(1).first {
            let b = o.boundingBox
            print(String(format: "%.4f %.4f %.4f %.4f\t", b.minX, 1 - b.maxY, b.maxX, 1 - b.minY) + t.string)
        }
    }
}
