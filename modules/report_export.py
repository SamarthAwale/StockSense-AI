"""Dependency-free exports for reproducible report summaries."""

from __future__ import annotations

import json


def report_csv_row(report: dict) -> bytes:
    import pandas as pd
    flattened = {}
    for key, value in report.items():
        if key in {"history", "feature_row", "model"}:
            continue
        flattened[key] = json.dumps(value, default=str) if isinstance(value, (dict, list)) else value
    return pd.DataFrame([flattened]).to_csv(index=False).encode("utf-8")


def report_pdf(report: dict, disclaimer: str) -> bytes:
    """Create a small valid PDF text report without a paid or heavyweight dependency."""
    assessment = report.get("assessment", {})
    plan = report.get("plan") or {}
    lines = [
        "StockSense AI - Historical Analysis Report",
        f"Symbol: {report.get('symbol', 'Unknown')}   Date: {report.get('analysis_date', 'Unknown')}",
        f"Horizon: {report.get('horizon', 'Unknown')}",
        f"Assessment: {assessment.get('label', 'Unavailable')}",
        f"Confidence: {assessment.get('confidence', 'Low')}",
        assessment.get("explanation", "Insufficient data for an explanation."),
        f"Closing price: {report.get('current_price', 'Not available')}",
        f"Model estimate: {report.get('predicted_price', 'Not available')}",
        f"Expected movement: {report.get('expected_change_pct', 'Not available')}",
        f"Entry: {plan.get('entry', 'Not available')}  Stop: {plan.get('stop_loss', 'Not available')}",
        f"Target 1: {plan.get('target_1', 'Not available')}  Target 2: {plan.get('target_2', 'Not available')}",
        disclaimer,
    ]
    safe_lines = [line.encode("ascii", "replace").decode("ascii")[:150] for line in lines]
    commands = ["BT", "/F1 10 Tf", "50 760 Td"]
    for index, line in enumerate(safe_lines):
        if index:
            commands.append("0 -42 Td")
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"({escaped}) Tj")
    commands.append("ET")
    content = "\n".join(commands).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode())
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)
