from modules.report_export import report_csv_row, report_pdf


def test_report_exports_are_nonempty_and_pdf_header_is_valid():
    report = {
        "symbol": "TCS.NS", "analysis_date": "2025-01-02", "horizon": "Swing",
        "current_price": 100.0, "predicted_price": 102.0,
        "assessment": {"label": "Neutral setup", "confidence": "Medium", "explanation": "Mixed signals."},
        "plan": {"entry": 100, "stop_loss": 95, "target_1": 107, "target_2": 112},
    }
    assert report_csv_row(report).startswith(b"symbol,")
    assert report_pdf(report, "Educational disclaimer").startswith(b"%PDF-1.4")
