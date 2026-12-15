from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import Settings
from app.services.storage_service import resolve_storage_path


def _safe_text(value: Any) -> str:
    if value is None:
        return "N/A"
    return str(value)


def _fmt_pct(value: Any) -> str:
    try:
        return f"{float(value) * 100:.2f}%"
    except Exception:
        return "N/A"


def _fmt_ms(value: Any) -> str:
    try:
        return f"{float(value):.2f} ms"
    except Exception:
        return "N/A"


def _load_metrics_rows(settings: Settings) -> list[dict[str, str]]:
    path = Path(settings.metrics_csv_path)
    if not path.exists():
        return []
    import csv

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out: list[dict[str, str]] = []
    for row in rows:
        model = (row.get("Model") or row.get("model") or "").strip()
        if not model:
            continue
        out.append(
            {
                "Model": model,
                "Accuracy": row.get("Accuracy", ""),
                "Precision": row.get("Precision", ""),
                "Recall": row.get("Recall", ""),
                "F1-score": row.get("F1-score", row.get("F1_score", "")),
                "ROC-AUC": row.get("ROC-AUC", row.get("ROC_AUC", "")),
            }
        )
    return out


def _image_flowable(path: Path, max_width: float, max_height: float) -> Image | None:
    if not path.exists() or not path.is_file():
        return None
    try:
        reader = ImageReader(str(path))
        iw, ih = reader.getSize()
        if iw <= 0 or ih <= 0:
            return None
        scale = min(max_width / iw, max_height / ih)
        return Image(str(path), width=iw * scale, height=ih * scale)
    except Exception:
        return None


def build_analysis_report_pdf(*, settings: Settings, record: dict[str, Any]) -> bytes:
    """Build a professional PDF report for a stored analysis record."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="ConcreteAI Analysis Report",
        author="ConcreteAI",
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CA_Title", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#0f172a"), spaceAfter=2))
    styles.add(ParagraphStyle(name="CA_Sub", parent=styles["Normal"], fontSize=9, leading=12, textColor=colors.HexColor("#475569"), spaceAfter=10))
    styles.add(ParagraphStyle(name="CA_Section", parent=styles["Heading2"], fontSize=11, leading=14, textColor=colors.HexColor("#0f172a"), spaceBefore=6, spaceAfter=6))
    styles.add(ParagraphStyle(name="CA_Body", parent=styles["Normal"], fontSize=9, leading=12, textColor=colors.HexColor("#1e293b"), spaceAfter=4))
    styles.add(ParagraphStyle(name="CA_Small", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#475569"), spaceAfter=3))

    story: list[Any] = []

    # Header / branding
    story.append(Paragraph("ConcreteAI", styles["CA_Title"]))
    story.append(Paragraph("Concrete Crack Analysis Report — AI-assisted visual inspection support", styles["CA_Sub"]))

    # Report metadata
    meta = [
        ["Report ID", _safe_text(record.get("id"))],
        ["Analysis date (UTC)", _safe_text(record.get("created_at"))],
        ["Original filename", _safe_text(record.get("filename"))],
        ["Selected model", _safe_text(record.get("selected_model"))],
        ["Report generated (UTC)", datetime.now(timezone.utc).replace(microsecond=0).isoformat()],
    ]
    meta_table = Table(meta, colWidths=[45 * mm, 120 * mm])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#fbfdff")]),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 4 * mm))

    # Original image
    story.append(Paragraph("Original Uploaded Image", styles["CA_Section"]))
    img_path = None
    try:
        img_path = resolve_storage_path(record.get("stored_image_path", ""), settings)
    except Exception:
        img_path = None
    img_flow = _image_flowable(img_path, max_width=80 * mm, max_height=80 * mm) if img_path else None
    if img_flow is not None:
        dims = f"{record.get('image_width', '?')} x {record.get('image_height', '?')} px"
        story.append(img_flow)
        story.append(Paragraph(f"Stored original image ({dims}).", styles["CA_Small"]))
    else:
        story.append(Paragraph("Original image is unavailable (missing or invalid stored file).", styles["CA_Small"]))

    # Prediction summary
    story.append(Paragraph("Prediction Summary", styles["CA_Section"]))
    results = record.get("results") or []
    if len(results) == 1:
        r = results[0]
        summary_rows = [
            ["Selected model", f"{r.get('model_name')} ({r.get('model_id')})"],
            ["Predicted classification", _safe_text(r.get("predicted_class"))],
            ["P(Crack)", _fmt_pct(r.get("p_crack"))],
            ["P(No Crack)", _fmt_pct(r.get("p_no_crack"))],
            ["Confidence", _fmt_pct(r.get("confidence"))],
            ["Inference time", _fmt_ms(r.get("inference_time_ms"))],
        ]
    else:
        summary_rows = [
            ["Selected model", _safe_text(record.get("selected_model"))],
            ["Predicted classification", _safe_text(record.get("summary_predicted_class"))],
            ["P(Crack)", _fmt_pct(record.get("summary_p_crack")) if record.get("summary_p_crack") is not None else "N/A (see per-model results)"],
            ["P(No Crack)", _fmt_pct(record.get("summary_p_no_crack")) if record.get("summary_p_no_crack") is not None else "N/A (see per-model results)"],
            ["Confidence", _fmt_pct(record.get("summary_confidence")) if record.get("summary_confidence") is not None else "N/A (see per-model results)"],
            ["Inference time (total)", _fmt_ms(record.get("summary_inference_time_ms")) if record.get("summary_inference_time_ms") is not None else "N/A"],
        ]
    summary_table = Table(summary_rows, colWidths=[55 * mm, 110 * mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(summary_table)

    # Per-model comparison
    if results:
        story.append(Paragraph("Model Results", styles["CA_Section"]))
        if len(results) > 1:
            story.append(Paragraph("Both selected models were run independently on the same uploaded image. Results are reported separately (no ensemble/averaging).", styles["CA_Small"]))
        table_data = [["Model", "Prediction", "P(Crack)", "P(No Crack)", "Confidence", "Inference time"]]
        for r in results:
            table_data.append([
                _safe_text(r.get("model_name")),
                _safe_text(r.get("predicted_class")),
                _fmt_pct(r.get("p_crack")),
                _fmt_pct(r.get("p_no_crack")),
                _fmt_pct(r.get("confidence")),
                _fmt_ms(r.get("inference_time_ms")),
            ])
        t = Table(table_data, colWidths=[28 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 27 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
            ("PADDING", (0, 0), (-1, -1), 3),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(t)

    # Grad-CAM section
    story.append(Paragraph("Grad-CAM Explainability", styles["CA_Section"]))
    gradcams = record.get("gradcam") or []
    if not gradcams:
        story.append(Paragraph("No Grad-CAM explanation is stored for this analysis. Grad-CAM is generated on demand and is only attached when explicitly requested.", styles["CA_Small"]))
    else:
        for g in gradcams:
            story.append(Paragraph(
                f"{_safe_text(g.get('model_name'))} ({_safe_text(g.get('model_id'))}) — target layer: {_safe_text(g.get('target_layer'))}",
                styles["CA_Body"],
            ))
            story.append(Paragraph(
                f"Grad-CAM prediction context: {_safe_text(g.get('predicted_class'))} | P(Crack)={_fmt_pct(g.get('p_crack'))} | P(No Crack)={_fmt_pct(g.get('p_no_crack'))} | Processing time={_fmt_ms(g.get('processing_time_ms'))}",
                styles["CA_Small"],
            ))
            heat_path = overlay_path = None
            try:
                heat_path = resolve_storage_path(g.get("heatmap_path", ""), settings)
            except Exception:
                heat_path = None
            try:
                overlay_path = resolve_storage_path(g.get("overlay_path", ""), settings)
            except Exception:
                overlay_path = None
            heat_img = _image_flowable(heat_path, max_width=75 * mm, max_height=75 * mm) if heat_path else None
            overlay_img = _image_flowable(overlay_path, max_width=75 * mm, max_height=75 * mm) if overlay_path else None
            if heat_img or overlay_img:
                cells = []
                labels = []
                if heat_img:
                    cells.append(heat_img)
                    labels.append("Heatmap")
                if overlay_img:
                    cells.append(overlay_img)
                    labels.append("Overlay")
                while len(cells) < 2:
                    cells.append(Paragraph("Image unavailable.", styles["CA_Small"]))
                    labels.append("")
                timgs = Table([cells, [Paragraph(labels[0], styles["CA_Small"]), Paragraph(labels[1], styles["CA_Small"])]], colWidths=[82 * mm, 82 * mm])
                timgs.setStyle(TableStyle([
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BOX", (0, 0), (-1, 0), 0.25, colors.HexColor("#e2e8f0")),
                    ("PADDING", (0, 0), (-1, -1), 3),
                ]))
                story.append(timgs)
            else:
                story.append(Paragraph("Stored Grad-CAM images are unavailable (missing or invalid files).", styles["CA_Small"]))
            story.append(Spacer(1, 2 * mm))

    # Technical explanation
    story.append(Paragraph("Technical Explanation (Grad-CAM)", styles["CA_Section"]))
    story.append(Paragraph(
        "Grad-CAM (Gradient-weighted Class Activation Mapping) computes gradients of the selected output (P(Crack) sigmoid output) with respect to feature maps of a target convolutional layer. "
        "The gradients are globally averaged to obtain channel importance weights, which are used to form a weighted activation map. "
        "The resulting map is ReLU-rectified, normalized for visualization, resized to the original image dimensions, and overlaid as a heatmap. "
        "This provides a coarse localization cue about regions that influenced the model's prediction.",
        styles["CA_Body"],
    ))
    story.append(Paragraph(
        "Important: Grad-CAM is a visual explanation aid, not pixel-perfect crack segmentation and not a measurement of crack width, length, or severity.",
        styles["CA_Small"],
    ))

    # Evaluation metrics
    story.append(Paragraph("Model Evaluation Metrics (Project Reference)", styles["CA_Section"]))
    metrics_rows = _load_metrics_rows(settings)
    if metrics_rows:
        data = [["Model", "Accuracy", "Precision", "Recall", "F1-score", "ROC-AUC"]]
        for row in metrics_rows:
            data.append([
                row.get("Model", "N/A"),
                row.get("Accuracy", "N/A"),
                row.get("Precision", "N/A"),
                row.get("Recall", "N/A"),
                row.get("F1-score", "N/A"),
                row.get("ROC-AUC", "N/A"),
            ])
        mt = Table(data, colWidths=[35 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm, 20 * mm])
        mt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
            ("PADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(mt)
        story.append(Paragraph(f"Source: {settings.metrics_csv_path.name} (project evaluation artifact).", styles["CA_Small"]))
    else:
        story.append(Paragraph("Evaluation metrics are unavailable (model_comparison.csv not found).", styles["CA_Small"]))

    # Limitations / disclaimer
    story.append(Paragraph("Limitations and Disclaimer", styles["CA_Section"]))
    disclaimer_items = [
        "This report is an AI-assisted decision-support output and does not replace professional structural inspection, engineering judgment, or safety assessment.",
        "Grad-CAM highlights influential regions for the model prediction; it is not pixel-perfect crack segmentation and should not be used as a crack boundary or measurement.",
        "Model performance metrics shown are from the project's stored evaluation artifacts and may not generalize to all field conditions, camera setups, materials, or lighting.",
        "The evaluation split was image-level stratified (70/15/15); source-image grouping was not verified. Potential near-duplicate/source leakage may affect reported evaluation performance.",
        "Predictions should be interpreted alongside original images and domain expertise. False positives and false negatives are possible.",
    ]
    story.append(ListFlowable([ListItem(Paragraph(t, styles["CA_Small"]), leftIndent=8) for t in disclaimer_items], bulletType="bullet", leftIndent=10))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("ConcreteAI — local analysis record. No cloud upload or authentication is used in this phase.", styles["CA_Small"]))

    doc.build(story)
    return buf.getvalue()
