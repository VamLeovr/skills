import AppKit
import Foundation
import PDFKit
import Vision

struct ExtractionResult: Codable {
    let path: String
    let text: String
    let mode: String
}

func normalized(_ text: String) -> String {
    text.replacingOccurrences(of: "\\s+", with: "", options: .regularExpression)
}

func ocrPage(_ page: PDFPage) -> String {
    let size = NSSize(width: 1800, height: 2400)
    let image = page.thumbnail(of: size, for: .mediaBox)

    guard let tiffData = image.tiffRepresentation,
          let bitmap = NSBitmapImageRep(data: tiffData),
          let cgImage = bitmap.cgImage
    else {
        return ""
    }

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    request.recognitionLanguages = ["zh-Hans", "en-US"]

    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    do {
        try handler.perform([request])
        let observations = request.results ?? []
        return observations
            .compactMap { $0.topCandidates(1).first?.string }
            .joined(separator: "\n")
    } catch {
        return ""
    }
}

func extractText(from path: String) -> ExtractionResult {
    let url = URL(fileURLWithPath: path)

    guard let document = PDFDocument(url: url) else {
        return ExtractionResult(path: path, text: "", mode: "unreadable")
    }

    var pageTexts: [String] = []
    var usedOCR = false

    for index in 0..<document.pageCount {
        guard let page = document.page(at: index) else {
            continue
        }

        let directText = page.string ?? ""
        let directCompact = normalized(directText)

        if directCompact.count >= 24 {
            pageTexts.append(directText)
            continue
        }

        let ocrText = ocrPage(page)
        let ocrCompact = normalized(ocrText)

        if ocrCompact.count > directCompact.count {
            usedOCR = true
            pageTexts.append(ocrText)
        } else {
            pageTexts.append(directText)
        }
    }

    let combined = pageTexts.joined(separator: "\n")
    return ExtractionResult(path: path, text: combined, mode: usedOCR ? "ocr" : "text")
}

let paths = Array(CommandLine.arguments.dropFirst())
let results = paths.map(extractText)

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]

if let data = try? encoder.encode(results) {
    FileHandle.standardOutput.write(data)
}
