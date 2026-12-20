// ocr IMAGE: print the text macOS's Vision framework recognises in IMAGE, one line each.
// Used by regress.py to check what an emulated screen shows. Build: swiftc -O ocr.swift -o ocr
import Foundation
import Vision

guard CommandLine.arguments.count == 2,
      let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
    FileHandle.standardError.write("usage: ocr IMAGE\n".data(using: .utf8)!)
    exit(2)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
do {
    try VNImageRequestHandler(cgImage: image).perform([request])
} catch {
    // e.g. when the Mac is busy; report it, don't crash (regress.py retries)
    FileHandle.standardError.write("ocr: \(error.localizedDescription)\n".data(using: .utf8)!)
    exit(1)
}
for o in request.results ?? [] {
    if let t = o.topCandidates(1).first { print(t.string) }
}
