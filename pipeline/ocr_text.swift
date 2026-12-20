// Legible-text detector for generated assets (macOS Vision, on-device, no network).
// Prints one JSON object: {"lines":[{"text":..,"conf":..}], "legible": <bool>}
// legible = any recognized line with confidence >= 0.5 and >= 3 letters/digits.
// Build: swiftc -O pipeline/ocr_text.swift -o "$VE_WORK/bin/ocr_text"
import Foundation
import Vision
import AppKit

guard CommandLine.arguments.count > 1,
      let img = NSImage(contentsOfFile: CommandLine.arguments[1]),
      let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    print("{\"error\":\"cannot read image\"}"); exit(2)
}
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
var lines: [[String: Any]] = []
var legible = false
for obs in req.results ?? [] {
    guard let top = obs.topCandidates(1).first else { continue }
    let alnum = top.string.unicodeScalars.filter { CharacterSet.alphanumerics.contains($0) }.count
    lines.append(["text": top.string, "conf": Double(top.confidence)])
    if top.confidence >= 0.5 && alnum >= 3 { legible = true }
}
let data = try! JSONSerialization.data(withJSONObject: ["lines": lines, "legible": legible])
print(String(data: data, encoding: .utf8)!)
