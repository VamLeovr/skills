import AppKit
import CoreGraphics
import Foundation
import PDFKit
import Vision

struct OCRLine: Codable {
    let text: String
    let score: Double
    let x: Double
    let y: Double
    let bbox: [[Double]]
}

struct PageResult: Encodable {
    let page: Int
    let text: String
    let lines: [OCRLine]
    let error: String?

    enum CodingKeys: String, CodingKey {
        case page
        case text
        case lines
        case error
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(page, forKey: .page)
        try container.encode(text, forKey: .text)
        try container.encode(lines, forKey: .lines)
        try container.encode(error, forKey: .error)
    }
}

func emitResult(_ result: PageResult, encoder: JSONEncoder) {
    if let data = try? encoder.encode(result) {
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data([0x0A]))
    }
}

func parsePageSpec(_ spec: String, maxPage: Int) -> ([Int], String?) {
    var pages = Set<Int>()
    let parts = spec.split(separator: ",")
    for rawPart in parts {
        let part = rawPart.trimmingCharacters(in: .whitespacesAndNewlines)
        if part.isEmpty {
            continue
        }
        if part.contains("-") {
            let bounds = part.split(separator: "-", maxSplits: 1)
            guard bounds.count == 2,
                  let start = Int(bounds[0].trimmingCharacters(in: .whitespaces)),
                  let end = Int(bounds[1].trimmingCharacters(in: .whitespaces)),
                  start >= 1, end >= start else {
                return ([], "invalid_page_range:\(part)")
            }
            let clampedEnd = min(end, maxPage)
            if start <= clampedEnd {
                for p in start...clampedEnd {
                    pages.insert(p)
                }
            }
        } else {
            guard let p = Int(part), p >= 1 else {
                return ([], "invalid_page_number:\(part)")
            }
            if p <= maxPage {
                pages.insert(p)
            }
        }
    }
    return (pages.sorted(), nil)
}

func renderPDFPage(_ page: PDFPage) -> CGImage? {
    let mediaBox = page.bounds(for: .mediaBox)
    let rot = ((page.rotation % 360) + 360) % 360
    let pageWidth = Double((rot == 90 || rot == 270) ? mediaBox.height : mediaBox.width)
    let pageHeight = Double((rot == 90 || rot == 270) ? mediaBox.width : mediaBox.height)
    guard pageWidth > 0, pageHeight > 0 else {
        return nil
    }

    let targetScale = 200.0 / 72.0
    let maxDim = 4096.0
    let scale = min(targetScale, maxDim / max(pageWidth, pageHeight))
    let pixelW = max(1, Int((pageWidth * scale).rounded()))
    let pixelH = max(1, Int((pageHeight * scale).rounded()))

    let colorSpace = CGColorSpaceCreateDeviceRGB()
    let bitmapInfo = CGImageAlphaInfo.premultipliedLast.rawValue
    guard let ctx = CGContext(
        data: nil,
        width: pixelW,
        height: pixelH,
        bitsPerComponent: 8,
        bytesPerRow: 0,
        space: colorSpace,
        bitmapInfo: bitmapInfo
    ) else {
        return nil
    }

    ctx.setFillColor(CGColor(red: 1.0, green: 1.0, blue: 1.0, alpha: 1.0))
    ctx.fill(CGRect(x: 0, y: 0, width: pixelW, height: pixelH))
    ctx.scaleBy(x: CGFloat(pixelW) / CGFloat(pageWidth), y: CGFloat(pixelH) / CGFloat(pageHeight))
    let transform = page.transform(for: .mediaBox)
    ctx.concatenate(transform)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()
}

func loadImageCGImage(_ url: URL) -> CGImage? {
    guard let image = NSImage(contentsOf: url) else {
        return nil
    }
    var rect = NSRect(origin: .zero, size: image.size)
    return image.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

func recognizeLines(in cgImage: CGImage) -> ([OCRLine], String?) {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    request.recognitionLanguages = ["zh-Hans", "en-US"]

    let width = Double(cgImage.width)
    let height = Double(cgImage.height)
    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    var lines: [OCRLine] = []

    do {
        try handler.perform([request])
        for observation in request.results ?? [] {
            guard let candidate = observation.topCandidates(1).first else {
                continue
            }
            let box = observation.boundingBox
            let x0 = Double(box.minX) * width
            let x1 = Double(box.maxX) * width
            let y0 = Double(1.0 - box.maxY) * height
            let y1 = Double(1.0 - box.minY) * height
            let centerX = (x0 + x1) / 2.0
            let centerY = (y0 + y1) / 2.0
            lines.append(
                OCRLine(
                    text: candidate.string,
                    score: Double(candidate.confidence),
                    x: centerX,
                    y: centerY,
                    bbox: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
                )
            )
        }
    } catch {
        return ([], "vision_error:\(error.localizedDescription)")
    }

    lines.sort { lhs, rhs in
        if abs(lhs.y - rhs.y) > 12 {
            return lhs.y < rhs.y
        }
        return lhs.x < rhs.x
    }
    return (lines, nil)
}

func processPDF(_ url: URL, pageSpec: String?, encoder: JSONEncoder) {
    guard let document = PDFDocument(url: url) else {
        emitResult(PageResult(page: 1, text: "", lines: [], error: "failed_to_open_pdf"), encoder: encoder)
        return
    }
    let total = document.pageCount
    guard total > 0 else {
        emitResult(PageResult(page: 1, text: "", lines: [], error: "empty_pdf"), encoder: encoder)
        return
    }

    let pagesToRun: [Int]
    if let spec = pageSpec, !spec.isEmpty {
        let (parsed, specErr) = parsePageSpec(spec, maxPage: total)
        if let err = specErr {
            emitResult(PageResult(page: 1, text: "", lines: [], error: err), encoder: encoder)
            return
        }
        pagesToRun = parsed
    } else {
        pagesToRun = Array(1...total)
    }

    for pageNum in pagesToRun {
        autoreleasepool {
            guard let page = document.page(at: pageNum - 1), let cgImage = renderPDFPage(page) else {
                emitResult(PageResult(page: pageNum, text: "", lines: [], error: "render_failed"), encoder: encoder)
                return
            }
            let (lines, ocrErr) = recognizeLines(in: cgImage)
            let joined = lines.map { $0.text }.joined(separator: "\n")
            emitResult(PageResult(page: pageNum, text: joined, lines: lines, error: ocrErr), encoder: encoder)
        }
    }
}

func processImage(_ url: URL, encoder: JSONEncoder) {
    guard let cgImage = loadImageCGImage(url) else {
        emitResult(PageResult(page: 1, text: "", lines: [], error: "failed_to_load_image"), encoder: encoder)
        return
    }
    let (lines, ocrErr) = recognizeLines(in: cgImage)
    let joined = lines.map { $0.text }.joined(separator: "\n")
    emitResult(PageResult(page: 1, text: joined, lines: lines, error: ocrErr), encoder: encoder)
}

var pageSpec: String? = nil
var paths: [String] = []
let args = Array(CommandLine.arguments.dropFirst())
var idx = 0
while idx < args.count {
    let arg = args[idx]
    if arg == "--pages", idx + 1 < args.count {
        pageSpec = args[idx + 1]
        idx += 2
    } else if arg.hasPrefix("--pages=") {
        pageSpec = String(arg.dropFirst("--pages=".count))
        idx += 1
    } else {
        paths.append(arg)
        idx += 1
    }
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]

for path in paths {
    let url = URL(fileURLWithPath: path)
    if url.pathExtension.lowercased() == "pdf" {
        processPDF(url, pageSpec: pageSpec, encoder: encoder)
    } else {
        processImage(url, encoder: encoder)
    }
}
