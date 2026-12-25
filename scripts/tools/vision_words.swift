import Foundation
import Vision
import AppKit
// usage: vision_words <png>...  -> "== file width height", then per word: line# x0 y0 x1 y1 (pixels, top-left origin) TAB word
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("== \(path) FAILED"); continue }
    let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    let W = Double(cg.width), H = Double(cg.height)
    print("== \(path) \(cg.width) \(cg.height)")
    for (li, o) in (req.results ?? []).enumerated() {
        guard let c = o.topCandidates(1).first else { continue }
        let s = c.string
        var idx = s.startIndex
        while idx < s.endIndex {
            while idx < s.endIndex && s[idx] == " " { idx = s.index(after: idx) }
            var end = idx
            while end < s.endIndex && s[end] != " " { end = s.index(after: end) }
            if idx < end, let b = try? c.boundingBox(for: idx..<end) {
                let r = b.boundingBox
                print(String(format: "%d\t%.0f\t%.0f\t%.0f\t%.0f\t", li, r.minX*W, (1-r.maxY)*H, r.maxX*W, (1-r.minY)*H) + String(s[idx..<end]))
            }
            idx = end
        }
    }
}
