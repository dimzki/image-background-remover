import os
import sys
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted, PageBreak, KeepTogether
from reportlab.lib.units import inch

# Resolve directory
DOCS_DIR = Path(__file__).resolve().parent
PDF_PATH = DOCS_DIR / "Backend_Integration_Guide.pdf"


def build_pdf():
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    # Custom styles
    primary_color = colors.HexColor("#4F46E5")
    dark_bg = colors.HexColor("#0F172A")
    light_bg = colors.HexColor("#F8FAFC")
    border_color = colors.HexColor("#E2E8F0")

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=primary_color,
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#475569"),
        spaceAfter=15
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=14,
        spaceAfter=8
    )

    h3_style = ParagraphStyle(
        'Heading3_Custom',
        parent=styles['Heading3'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=primary_color,
        spaceBefore=10,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#334155"),
        spaceAfter=6
    )

    code_style = ParagraphStyle(
        'CodeSnippet',
        parent=styles['Code'],
        fontName='Courier',
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#0F172A"),
        backColor=colors.HexColor("#F1F5F9"),
        borderColor=border_color,
        borderWidth=0.5,
        borderPadding=6,
        spaceAfter=8
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1E293B")
    )

    story = []

    # Title & Metadata
    story.append(Paragraph("AI Background Remover — Backend Integration Guide", title_style))
    story.append(Paragraph("<b>Version:</b> 2.0 | <b>Target Architecture:</b> NVIDIA RTX 5090 / 5070 GPU | <b>Models:</b> BRIA RMBG-2.0 & RMBG-1.4", subtitle_style))
    story.append(Spacer(1, 8))

    # 1. Overview
    story.append(Paragraph("1. System Overview & Dual-Flow Architecture", h2_style))
    overview_text = (
        "The AI Background Remover runs as a standalone server and desktop application designed for high-throughput, "
        "hardware-accelerated background matting. It supports two concurrent operational flows:<br/>"
        "<b>• Flow 1 (Manual Desktop Studio):</b> Direct GUI on the server PC with drag-and-drop, clipboard pasting (Ctrl+V), "
        "interactive split-slider comparison, and batch downloads.<br/>"
        "<b>• Flow 2 (Backend REST API):</b> Standard HTTP REST endpoints callable by your backend services, workers, and web apps "
        "delivering sub-100ms cutouts."
    )
    story.append(Paragraph(overview_text, body_style))

    # 2. Connection Details Table
    story.append(Paragraph("2. Server Connection Details", h2_style))
    conn_data = [
        [Paragraph("Property", table_header_style), Paragraph("Endpoint / Value", table_header_style), Paragraph("Description", table_header_style)],
        [Paragraph("Base URL (Local)", table_cell_style), Paragraph("<code>http://localhost:8000</code>", table_cell_style), Paragraph("Local access on server PC", table_cell_style)],
        [Paragraph("Base URL (Network)", table_cell_style), Paragraph("<code>http://&lt;server-pc-ip&gt;:8000</code>", table_cell_style), Paragraph("Remote BE calls across LAN / Cloud", table_cell_style)],
        [Paragraph("Swagger Docs", table_cell_style), Paragraph("<code>http://&lt;server-pc-ip&gt;:8000/docs</code>", table_cell_style), Paragraph("Interactive browser testing interface", table_cell_style)],
        [Paragraph("Health Check", table_cell_style), Paragraph("<code>GET /health</code>", table_cell_style), Paragraph("Liveness probe (returns 200 OK)", table_cell_style)],
        [Paragraph("System Status", table_cell_style), Paragraph("<code>GET /api/status</code>", table_cell_style), Paragraph("GPU telemetry, queue stats, active model", table_cell_style)],
        [Paragraph("Queue Inspection", table_cell_style), Paragraph("<code>GET /api/queue</code>", table_cell_style), Paragraph("List all active & queued tasks with timers", table_cell_style)],
        [Paragraph("Cancel Specific Job", table_cell_style), Paragraph("<code>DELETE /api/queue/{job_id}</code>", table_cell_style), Paragraph("Cancel/abort a specific task by ID", table_cell_style)],
        [Paragraph("Clear Entire Queue", table_cell_style), Paragraph("<code>POST /api/queue/clear</code>", table_cell_style), Paragraph("Flush and cancel all pending queued tasks", table_cell_style)],
    ]
    t_conn = Table(conn_data, colWidths=[1.5*inch, 2.7*inch, 2.8*inch])
    t_conn.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), primary_color),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, border_color),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, light_bg]),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_conn)
    story.append(Spacer(1, 10))

    # 3. REST API Endpoints
    story.append(Paragraph("3. API Endpoints Specification", h2_style))

    # Endpoint 1
    story.append(Paragraph("A. <code>POST /api/remove-bg</code> (Multipart File Upload — Recommended)", h3_style))
    story.append(Paragraph("Sends an image file via multipart form-data. Returns processed PNG binary stream by default.", body_style))

    models_data = [
        [Paragraph("Model Key", table_header_style), Paragraph("Speed (GPU)", table_header_style), Paragraph("Description", table_header_style)],
        [Paragraph("<code>birefnet-lite</code><br/><i>(Default)</i>", table_cell_style), Paragraph("<b>~100-150 ms</b>", table_cell_style), Paragraph("State-of-the-art BiRefNet architecture. High accuracy on complex silhouettes.", table_cell_style)],
        [Paragraph("<code>rmbg-1.4</code>", table_cell_style), Paragraph("<b>~45-60 ms</b>", table_cell_style), Paragraph("Ultra-fast production model (matches Kreeatif app). Ideal for bulk real-time processing.", table_cell_style)]
    ]
    param_data = [
        [Paragraph("Form Field", table_header_style), Paragraph("Type", table_header_style), Paragraph("Required", table_header_style), Paragraph("Default", table_header_style), Paragraph("Description", table_header_style)],
        [Paragraph("<code>file</code>", table_cell_style), Paragraph("Binary", table_cell_style), Paragraph("Yes", table_cell_style), Paragraph("—", table_cell_style), Paragraph("PNG, JPG, WebP, TIFF", table_cell_style)],
        [Paragraph("<code>model</code>", table_cell_style), Paragraph("string", table_cell_style), Paragraph("No", table_cell_style), Paragraph("rmbg-2.0", table_cell_style), Paragraph("'rmbg-2.0' (Ultra) or 'rmbg-1.4' (Fast)", table_cell_style)],
        [Paragraph("<code>refine_edges</code>", table_cell_style), Paragraph("bool", table_cell_style), Paragraph("No", table_cell_style), Paragraph("true", table_cell_style), Paragraph("Sub-pixel Hermite smoothing", table_cell_style)],
        [Paragraph("<code>defringe_low</code>", table_cell_style), Paragraph("int", table_cell_style), Paragraph("No", table_cell_style), Paragraph("12", table_cell_style), Paragraph("Noise suppression threshold (0-50)", table_cell_style)],
        [Paragraph("<code>bg_color</code>", table_cell_style), Paragraph("string", table_cell_style), Paragraph("No", table_cell_style), Paragraph("null", table_cell_style), Paragraph("Hex color (e.g. '#FFFFFF') for custom BG", table_cell_style)],
    ]
    t_param = Table(param_data, colWidths=[1.2*inch, 0.8*inch, 0.8*inch, 1.0*inch, 3.2*inch])
    t_param.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), dark_bg),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, border_color),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, light_bg]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(t_param)
    story.append(Spacer(1, 8))

    # Endpoint 2
    story.append(Paragraph("B. <code>POST /api/remove-bg-json</code> (Base64 / URL JSON Payload)", h3_style))
    story.append(Paragraph("Accepts JSON payloads with Base64 data strings or downloadable image URLs.", body_style))
    json_example = """{
  "image_base64": "data:image/jpeg;base64,...",
  "model": "rmbg-2.0",
  "refine_edges": true
}"""
    story.append(Preformatted(json_example, code_style))

    # Page Break for Code Examples
    story.append(PageBreak())

    # 4. Code Examples
    story.append(Paragraph("4. Backend Code Integration Examples", h2_style))

    # Node.js
    story.append(Paragraph("Node.js (Axios)", h3_style))
    node_code = """const fs = require('fs');
const axios = require('axios');
const FormData = require('form-data');

async function removeBackground() {
  const form = new FormData();
  form.append('file', fs.createReadStream('input.jpg'));
  form.append('model', 'rmbg-2.0');
  form.append('refine_edges', 'true');

  const response = await axios.post('http://<server-ip>:8000/api/remove-bg', form, {
    headers: form.getHeaders(),
    responseType: 'arraybuffer'
  });

  fs.writeFileSync('output_transparent.png', response.data);
  console.log('Success! Latency: ' + response.headers['x-process-time-ms'] + 'ms');
}
removeBackground();"""
    story.append(Preformatted(node_code, code_style))

    # Python
    story.append(Paragraph("Python (Requests)", h3_style))
    py_code = """import requests

def remove_bg(input_file: str, output_file: str = "output.png"):
    url = "http://<server-ip>:8000/api/remove-bg"
    with open(input_file, "rb") as f:
        response = requests.post(url, files={"file": f}, data={"model": "rmbg-2.0", "refine_edges": True})
        response.raise_for_status()

    with open(output_file, "wb") as out:
        out.write(response.content)
    print(f"Processed in {response.headers.get('X-Process-Time-Ms')} ms")

remove_bg("input.jpg")"""
    story.append(Preformatted(py_code, code_style))

    # cURL & C#
    story.append(Paragraph("cURL Command", h3_style))
    curl_code = """curl -X POST "http://<server-ip>:8000/api/remove-bg" \\
  -F "file=@input.jpg" -F "model=rmbg-2.0" -o "output.png" """
    story.append(Preformatted(curl_code, code_style))

    # 5. Performance & Tuning
    story.append(Paragraph("5. GPU Performance & Best Practices (RTX 5090 / 5070)", h2_style))
    perf_text = (
        "<b>• GPU Worker Concurrency:</b> Configured in <code>config.json</code> under <code>hardware.gpu_concurrency</code>. "
        "For an RTX 5090 (24GB+ VRAM), set to <b>6 to 8</b> parallel workers for high concurrency without latency degradation.<br/>"
        "<b>• Connection Pooling:</b> Use HTTP Keep-Alive connection pools to eliminate TCP/TLS handshake latency.<br/>"
        "<b>• Self-Contained Integrity:</b> All model files are stored in <code>&lt;app_root&gt;/models/</code> with zero external roaming cache."
    )
    story.append(Paragraph(perf_text, body_style))

    doc.build(story)
    print(f"[PDF] Successfully generated {PDF_PATH}")


if __name__ == "__main__":
    build_pdf()
