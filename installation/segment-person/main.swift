// segment-person: person mattes for a range of video frames, using Apple Vision (macOS 12+).
//
// usage: segment-person input output-dir source-start-seconds fps-numerator fps-denominator frame-count max-width
//
// Writes output-dir/mask-000000.png ... (8-bit grayscale, white = person, same size as the frame scaled
// to max-width) and output-dir/frame-times.json. output-dir must not exist yet, so old masks are never mixed in.
// Built on the user's Mac by installation/setup.sh:
//   swiftc -O -o installation/bin/segment-person installation/segment-person/main.swift

import AVFoundation
import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

func fail(_ msg: String, _ code: Int32 = 1) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(code)
}

let args = CommandLine.arguments
guard args.count == 8,
      let start = Double(args[3]), let fpsNum = Double(args[4]), let fpsDen = Double(args[5]),
      let count = Int(args[6]), let maxWidth = Int(args[7]), fpsNum > 0, fpsDen > 0, count > 0, maxWidth > 0
else {
    fail("usage: segment-person input output-dir source-start-seconds fps-numerator fps-denominator frame-count max-width", 2)
}
let input = URL(fileURLWithPath: args[1])
let outDir = URL(fileURLWithPath: args[2])
if FileManager.default.fileExists(atPath: outDir.path) { fail("Refusing existing output directory", 3) }
do { try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true) } catch { fail("cannot create \(outDir.path): \(error)") }

let asset = AVURLAsset(url: input)
let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero   // exact frames, so mask k matches video frame k
gen.requestedTimeToleranceAfter = .zero
gen.maximumSize = CGSize(width: maxWidth, height: maxWidth * 4)

let request = VNGeneratePersonSegmentationRequest()
request.qualityLevel = .accurate
request.outputPixelFormat = kCVPixelFormatType_OneComponent8

let ci = CIContext()
let gray = CGColorSpaceCreateDeviceGray()
var times: [[String: Any]] = []

for k in 0..<count {
    let want = start + Double(k) * fpsDen / fpsNum
    var actual = CMTime.zero
    let frame: CGImage
    do { frame = try gen.copyCGImage(at: CMTime(seconds: want, preferredTimescale: 600_000), actualTime: &actual) }
    catch { if k == 0 { fail("cannot read frame at \(want)s: \(error)") }; break }   // past the end: stop

    do { try VNImageRequestHandler(cgImage: frame, options: [:]).perform([request]) }
    catch { fail("Vision frame \(k): \(error)") }
    guard let buf = request.results?.first?.pixelBuffer else { fail("Vision frame \(k): no mask") }

    // Vision returns a smaller mask; scale it to the frame size.
    let mask = CIImage(cvPixelBuffer: buf)
    let sx = CGFloat(frame.width) / mask.extent.width, sy = CGFloat(frame.height) / mask.extent.height
    let scaled = mask.transformed(by: CGAffineTransform(scaleX: sx, y: sy))
    guard let img = ci.createCGImage(scaled, from: CGRect(x: 0, y: 0, width: frame.width, height: frame.height),
                                     format: .L8, colorSpace: gray) else { fail("Vision frame \(k): cannot draw mask") }

    let url = outDir.appendingPathComponent(String(format: "mask-%06d.png", k))
    guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil) else { fail("cannot write \(url.path)") }
    CGImageDestinationAddImage(dest, img, nil)
    if !CGImageDestinationFinalize(dest) { fail("cannot write \(url.path)") }
    times.append(["frame": k, "requestedSeconds": want, "actualSeconds": actual.seconds, "width": frame.width, "height": frame.height])
}

let json = try! JSONSerialization.data(withJSONObject: times, options: [.prettyPrinted, .sortedKeys])
try! json.write(to: outDir.appendingPathComponent("frame-times.json"))
print("Saved \(times.count) Vision masks")
