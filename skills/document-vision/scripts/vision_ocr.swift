import AppKit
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

struct OCRPage: Codable {
    let pageIndex: Int
    let width: Double
    let height: Double
    let lines: [OCRLine]

    enum CodingKeys: String, CodingKey {
        case pageIndex = "page_index"
        case width
        case height
        case lines
    }
}

struct OCRDocument: Codable {
    let path: String
    let pages: [OCRPage]
}

struct Payload: Codable {
    let documents: [OCRDocument]
}

func makeCGImage(from image: NSImage) -> CGImage? {
    var rect = NSRect(origin: .zero, size: image.size)
    return image.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

func renderPDFPage(_ page: PDFPage) -> CGImage? {
    let size = NSSize(width: 1800, height: 2400)
    let image = page.thumbnail(of: size, for: .mediaBox)
    return makeCGImage(from: image)
}

func loadImageCGImage(_ url: URL) -> CGImage? {
    guard let image = NSImage(contentsOf: url) else {
        return nil
    }
    return makeCGImage(from: image)
}

func recognizeLines(in cgImage: CGImage) -> OCRPage {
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
        lines = []
    }

    lines.sort { lhs, rhs in
        if abs(lhs.y - rhs.y) > 12 {
            return lhs.y < rhs.y
        }
        return lhs.x < rhs.x
    }

    return OCRPage(pageIndex: 0, width: width, height: height, lines: lines)
}

func ocrPDF(_ url: URL) -> OCRDocument {
    guard let document = PDFDocument(url: url) else {
        return OCRDocument(path: url.path, pages: [])
    }

    var pages: [OCRPage] = []
    for index in 0..<document.pageCount {
        guard let page = document.page(at: index), let cgImage = renderPDFPage(page) else {
            continue
        }
        let recognized = recognizeLines(in: cgImage)
        pages.append(
            OCRPage(
                pageIndex: index,
                width: recognized.width,
                height: recognized.height,
                lines: recognized.lines
            )
        )
    }
    return OCRDocument(path: url.path, pages: pages)
}

func ocrImage(_ url: URL) -> OCRDocument {
    guard let cgImage = loadImageCGImage(url) else {
        return OCRDocument(path: url.path, pages: [])
    }
    let page = recognizeLines(in: cgImage)
    return OCRDocument(
        path: url.path,
        pages: [
            OCRPage(
                pageIndex: 0,
                width: page.width,
                height: page.height,
                lines: page.lines
            )
        ]
    )
}

func processPath(_ path: String) -> OCRDocument {
    let url = URL(fileURLWithPath: path)
    if url.pathExtension.lowercased() == "pdf" {
        return ocrPDF(url)
    }
    return ocrImage(url)
}

let paths = Array(CommandLine.arguments.dropFirst())
let documents = paths.map(processPath)
let payload = Payload(documents: documents)
let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]

if let data = try? encoder.encode(payload) {
    FileHandle.standardOutput.write(data)
}
