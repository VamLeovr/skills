#!/usr/bin/env python3
"""
横纵分析法报告 Markdown → PDF 转换脚本 (WeasyPrint版)
用法: python md_to_pdf.py input.md output.pdf [--title "报告标题"] [--author "作者"]

依赖: pip install weasyprint markdown --break-system-packages
"""

import sys
import os
import re
import argparse
import shutil
import subprocess
from pathlib import Path
try:
    import markdown
except ModuleNotFoundError:  # pragma: no cover - exercised in unit tests
    markdown = None

# ── CSS 样式 ──
CSS_TEMPLATE = """
@page {
    size: A4;
    margin: 25mm 20mm 20mm 20mm;

    @top-center {
        content: "HEADER_TEXT";
        font-family: "Hiragino Sans GB", "PingFang SC", "Heiti SC", "STHeiti", "Songti SC", "Arial Unicode MS", sans-serif;
        font-size: 8pt;
        color: #95a5a6;
        border-bottom: 0.5pt solid #ecf0f1;
        padding-bottom: 3mm;
    }

    @bottom-center {
        content: "第 " counter(page) " 页";
        font-family: "Hiragino Sans GB", "PingFang SC", "Heiti SC", "STHeiti", "Songti SC", "Arial Unicode MS", sans-serif;
        font-size: 8pt;
        color: #95a5a6;
        border-top: 0.8pt solid #1a5276;
        padding-top: 2mm;
    }
}

@page :first {
    @top-center { content: none; }
    @bottom-center { content: none; }
}

html {
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
}

body {
    font-family: "Hiragino Sans GB", "PingFang SC", "Heiti SC", "STHeiti", "Songti SC", "Arial Unicode MS", sans-serif;
    font-size: 10.5pt;
    line-height: 1.75;
    color: #2c3e50;
    text-align: left;
}

/* 封面 */
.cover {
    page-break-after: always;
    text-align: center;
    padding-top: 45%;
}
.cover h1 {
    font-size: 28pt;
    color: #1a5276;
    margin-bottom: 8mm;
    font-weight: bold;
    letter-spacing: 2pt;
}
.cover .subtitle {
    font-size: 14pt;
    color: #95a5a6;
    margin-bottom: 6mm;
}
.cover .meta {
    font-size: 11pt;
    color: #95a5a6;
    margin-bottom: 4mm;
}
.cover .divider {
    width: 60%;
    margin: 8mm auto;
    border: none;
    border-top: 1.5pt solid #1a5276;
}

/* 一级标题 */
h1 {
    font-size: 20pt;
    color: #1a5276;
    margin-top: 16mm;
    margin-bottom: 6mm;
    padding-bottom: 3mm;
    border-bottom: 2pt solid #1a5276;
    page-break-before: always;
    font-weight: bold;
}

/* 二级标题 */
h2 {
    font-size: 14pt;
    color: #1e8449;
    margin-top: 10mm;
    margin-bottom: 5mm;
    font-weight: bold;
}

/* 三级标题 */
h3 {
    font-size: 12pt;
    color: #2e86c1;
    margin-top: 6mm;
    margin-bottom: 3mm;
    font-weight: bold;
}

h4 {
    font-size: 11pt;
    color: #5b2c6f;
    margin-top: 5mm;
    margin-bottom: 2mm;
    font-weight: bold;
}

/* 段落 */
p {
    margin-top: 1.5mm;
    margin-bottom: 1.5mm;
    orphans: 3;
    widows: 3;
}

/* 引用块 */
blockquote {
    margin: 4mm 0;
    padding: 4mm 4mm 4mm 10mm;
    background: #f8f9fa;
    border-left: 3pt solid #1a5276;
    color: #5d6d7e;
    font-size: 10pt;
}
blockquote p {
    margin: 1mm 0;
}

/* 粗体 */
strong, b {
    font-weight: bold;
    color: #1a252f;
}

/* 行内代码 */
code {
    font-family: "SFMono-Regular", "SF Mono", Menlo, Monaco, "Cascadia Mono",
                 "Segoe UI Mono", "Roboto Mono", "Hiragino Sans GB",
                 "PingFang SC", "Heiti SC", "STHeiti", "Songti SC",
                 "Arial Unicode MS", monospace;
    background: #fdf2e9;
    color: #c0392b;
    padding: 0.5mm 1.5mm;
    border-radius: 2pt;
    font-size: 9.5pt;
}

/* 表格 */
table {
    width: 100%;
    border-collapse: collapse;
    margin: 4mm 0;
    font-size: 9.5pt;
}
thead th {
    background: #1a5276;
    color: white;
    padding: 3mm;
    text-align: left;
    font-weight: bold;
}
tbody td {
    padding: 2.5mm 3mm;
    border-bottom: 0.5pt solid #bdc3c7;
    text-align: left;
    vertical-align: top;
    word-break: break-word;
}
tbody tr:nth-child(even) {
    background: #f8f9fa;
}

/* 分隔线 */
hr {
    border: none;
    border-top: 0.5pt solid #bdc3c7;
    margin: 4mm 0;
}

/* 列表 */
ul, ol {
    margin: 2mm 0;
    padding-left: 8mm;
}
li {
    margin-bottom: 1mm;
}

/* 链接 */
a {
    color: #2e86c1;
    text-decoration: none;
}

.doc-ref a {
    display: inline-block;
    padding: 0.4mm 1.8mm 0.6mm 1.8mm;
    border-radius: 2pt;
    background: #fdf2e9;
    color: #c0392b;
    font-size: 9.6pt;
    line-height: 1.3;
    text-decoration: none;
    vertical-align: baseline;
}

/* 启发式提问卡片 */
.heuristic-card {
    margin: 4mm 0;
    padding: 3mm 4mm;
    border: 0.7pt solid #d6e4f0;
    border-left: 3pt solid #2e86c1;
    border-radius: 3pt;
    background: #f7fbff;
    page-break-inside: avoid;
}

.heuristic-card + .heuristic-card {
    margin-top: 2mm;
}

.heuristic-label {
    display: inline-block;
    margin-bottom: 1.8mm;
    padding: 0.5mm 1.8mm;
    border-radius: 2pt;
    background: #eaf3fb;
    color: #1a5276;
    font-size: 8.8pt;
    font-weight: bold;
    line-height: 1.25;
}

.heuristic-body {
    color: #1f2d3a;
    font-size: 10.2pt;
    line-height: 1.65;
}

.heuristic-judgment {
    border-left-color: #1a5276;
}

.heuristic-market {
    border-left-color: #b9770e;
    background: #fffaf2;
}

.heuristic-market .heuristic-label {
    background: #fef0d8;
    color: #8a5a07;
}

.heuristic-counter {
    border-left-color: #7d3c98;
    background: #fbf7ff;
}

.heuristic-counter .heuristic-label {
    background: #f1e7f8;
    color: #5b2c6f;
}

.heuristic-practical {
    border-left-color: #1e8449;
    background: #f5fbf7;
}

.heuristic-practical .heuristic-label {
    background: #e4f4ea;
    color: #145a32;
}

/* 术语交叉引用 */
.term-xref {
    color: #1a5276;
    text-decoration: none;
    font-weight: 600;
}

.term-xref sup {
    margin-left: 0.4mm;
    color: #7d3c98;
    font-size: 6.8pt;
    font-weight: bold;
    line-height: 0;
    vertical-align: super;
}

mark {
    background: #fff2b3;
    color: inherit;
    padding: 0 1.2mm;
    border-radius: 2pt;
}
"""


def md_to_html(md_text, title="横纵分析报告", subtitle="横纵分析法深度研究报告",
               meta_line="", author="鸡毛大人"):
    """将 Markdown 转为带封面的 HTML"""
    if markdown is None:
        result = subprocess.run(
            ["pandoc", "-f", "gfm", "-t", "html5"],
            input=md_text,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError("markdown package is required to render HTML and pandoc fallback failed")
        html_body = result.stdout
    else:
        # 用 markdown 库转换正文
        html_body = markdown.markdown(
            md_text,
            extensions=['tables', 'fenced_code', 'nl2br'],
            output_format='html5'
        )

    # 移除正文中的第一个 h1（会用在封面上）
    first_h1_match = re.search(r'<h1>(.*?)</h1>', html_body)
    if first_h1_match:
        extracted_title = first_h1_match.group(1)
        if not title or title == "横纵分析报告":
            title = extracted_title
        html_body = html_body.replace(first_h1_match.group(0), '', 1)

    # 替换 CSS 中的页眉占位符
    css = CSS_TEMPLATE.replace("HEADER_TEXT", f"{title}  |  横纵分析法深度研究报告")

    # 构建封面
    cover_html = f"""
    <div class="cover">
        <h1 style="page-break-before: avoid; border: none;">{title}</h1>
        <div class="subtitle">{subtitle}</div>
        {"<div class='meta'>" + meta_line + "</div>" if meta_line else ""}
        <hr class="divider">
        <div class="meta">作者: {author}</div>
    </div>
    """

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <style>{css}</style>
</head>
<body>
{cover_html}
{html_body}
</body>
</html>"""

    return full_html


def strip_yaml_frontmatter(md_text):
    """Remove leading YAML frontmatter block from markdown before rendering."""
    if not md_text.startswith("---\n"):
        return md_text

    parts = md_text.split("\n---\n", 1)
    if len(parts) != 2:
        return md_text

    _, body = parts
    return body.lstrip("\n")


def browser_export_pdf(html_path, output_path):
    """Fallback: use a local Chromium-based browser to print HTML to PDF."""

    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        shutil.which("google-chrome"),
        shutil.which("microsoft-edge"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]

    html_uri = Path(html_path).resolve().as_uri()

    for candidate in candidates:
        if not candidate:
            continue
        if not os.path.exists(candidate):
            continue

        cmd = [
            candidate,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--virtual-time-budget=3000",
            "--run-all-compositor-stages-before-draw",
            f"--print-to-pdf={output_path}",
            html_uri,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0 and os.path.exists(output_path):
            size_kb = os.path.getsize(output_path) / 1024
            print(f"[OK] PDF 已通过浏览器回退链生成: {output_path} ({size_kb:.1f} KB)")
            print(f"[INFO] 浏览器导出器: {candidate}")
            return True

        print(f"[WARN] 浏览器导出失败: {candidate}")
        if result.stderr.strip():
            print(result.stderr.strip())
        if result.stdout.strip():
            print(result.stdout.strip())

    return False


def main():
    parser = argparse.ArgumentParser(description="横纵分析法报告 Markdown → PDF")
    parser.add_argument("input", help="输入的 Markdown 文件路径")
    parser.add_argument("output", help="输出的 PDF 文件路径")
    parser.add_argument("--title", default=None, help="报告标题")
    parser.add_argument("--author", default="鸡毛大人", help="作者名")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        md_text = f.read()

    md_text = strip_yaml_frontmatter(md_text)

    # 提取元信息
    meta_line = ""
    for line in md_text.split("\n"):
        stripped = line.strip().lstrip(">").strip()
        if "研究时间" in stripped or "所属领域" in stripped or "研究对象类型" in stripped:
            meta_line = stripped
            break

    html = md_to_html(md_text, title=args.title or "横纵分析报告", meta_line=meta_line, author=args.author)

    # 保存中间 HTML（便于调试）
    html_path = args.output.replace('.pdf', '.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"[OK] HTML 已生成: {html_path}")

    # 转 PDF
    try:
        from weasyprint import HTML

        HTML(string=html, base_url=str(Path(html_path).parent)).write_pdf(args.output)
        size_kb = os.path.getsize(args.output) / 1024
        print(f"[OK] PDF 已通过 WeasyPrint 生成: {args.output} ({size_kb:.1f} KB)")
        return
    except Exception as exc:
        print("[WARN] WeasyPrint 导出失败，准备尝试浏览器回退链。")
        print(f"[WARN] 原始错误: {exc}")

    if browser_export_pdf(html_path, args.output):
        return

    print("[ERROR] PDF 导出失败。HTML 已保留，可手动导出。")
    print("[ERROR] 建议检查 WeasyPrint 系统依赖，或安装 Chrome / Edge 以使用浏览器回退链。")
    sys.exit(1)


if __name__ == "__main__":
    main()
