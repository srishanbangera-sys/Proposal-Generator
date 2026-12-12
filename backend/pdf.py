"""Auraa-branded A4 PDF generator built on ReportLab and licensed Noto Unicode fonts."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .quotes import ProposalQuote, format_paise_inr

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

_INK = colors.HexColor("#1d2433")
_MUTED = colors.HexColor("#556074")
_LINE = colors.HexColor("#d5dae4")
_SUBTLE = colors.HexColor("#f7f9fc")
_ACCENT = colors.HexColor("#2d488f")
_SAMPLE_BG = colors.HexColor("#fdf0e1")
_SAMPLE_BORDER = colors.HexColor("#c76a00")
_SAMPLE_INK = colors.HexColor("#6b3800")

_FONTS_REGISTERED = False


def _ensure_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return

    font_files = {
        "NotoSans": FONTS_DIR / "NotoSans-Regular.ttf",
        "NotoSans-Bold": FONTS_DIR / "NotoSans-Bold.ttf",
        "NotoSerif": FONTS_DIR / "NotoSerif-Regular.ttf",
        "NotoSerif-Bold": FONTS_DIR / "NotoSerif-Bold.ttf",
    }
    for name, path in font_files.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing required Unicode font file: {path}")
        pdfmetrics.registerFont(TTFont(name, str(path)))

    pdfmetrics.registerFontFamily(
        "NotoSans",
        normal="NotoSans",
        bold="NotoSans-Bold",
        italic="NotoSans",
        boldItalic="NotoSans-Bold",
    )
    pdfmetrics.registerFontFamily(
        "NotoSerif",
        normal="NotoSerif",
        bold="NotoSerif-Bold",
        italic="NotoSerif",
        boldItalic="NotoSerif-Bold",
    )
    _FONTS_REGISTERED = True


def _build_styles() -> dict[str, ParagraphStyle]:
    return {
        "wordmark": ParagraphStyle(
            "AuraaWordmark",
            fontName="NotoSerif-Bold",
            fontSize=19,
            leading=22,
            textColor=_INK,
        ),
        "wordmark_sub": ParagraphStyle(
            "AuraaWordmarkSub",
            fontName="NotoSans",
            fontSize=8.5,
            leading=11,
            textColor=_MUTED,
        ),
        "sample_badge": ParagraphStyle(
            "AuraaSampleBadge",
            fontName="NotoSans-Bold",
            fontSize=8.5,
            leading=11,
            textColor=_SAMPLE_INK,
            alignment=TA_CENTER,
        ),
        "doc_title": ParagraphStyle(
            "AuraaDocTitle",
            fontName="NotoSerif-Bold",
            fontSize=17,
            leading=22,
            textColor=_INK,
            spaceBefore=2,
            spaceAfter=2,
        ),
        "doc_subtitle": ParagraphStyle(
            "AuraaDocSubtitle",
            fontName="NotoSans",
            fontSize=10.5,
            leading=15,
            textColor=_MUTED,
            wordWrap="CJK",
        ),
        "meta_label": ParagraphStyle(
            "AuraaMetaLabel",
            fontName="NotoSans-Bold",
            fontSize=7.5,
            leading=10,
            textColor=_MUTED,
        ),
        "meta_value": ParagraphStyle(
            "AuraaMetaValue",
            fontName="NotoSans-Bold",
            fontSize=9.8,
            leading=13.5,
            textColor=_INK,
            wordWrap="CJK",
        ),
        "section": ParagraphStyle(
            "AuraaSection",
            fontName="NotoSerif-Bold",
            fontSize=11.5,
            leading=16,
            textColor=_ACCENT,
            spaceBefore=12,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "AuraaBody",
            fontName="NotoSans",
            fontSize=9.5,
            leading=14.2,
            textColor=_INK,
            wordWrap="CJK",
        ),
        "bullet": ParagraphStyle(
            "AuraaBullet",
            fontName="NotoSans",
            fontSize=9.5,
            leading=14,
            textColor=_INK,
            leftIndent=14,
            firstLineIndent=-10,
            spaceAfter=3.5,
            wordWrap="CJK",
        ),
        "timeline_when": ParagraphStyle(
            "AuraaTimelineWhen",
            fontName="NotoSans-Bold",
            fontSize=9.3,
            leading=13.5,
            textColor=_INK,
            wordWrap="CJK",
        ),
        "table_header": ParagraphStyle(
            "AuraaTableHeader",
            fontName="NotoSans-Bold",
            fontSize=8.3,
            leading=11,
            textColor=_MUTED,
            alignment=TA_LEFT,
        ),
        "table_header_num": ParagraphStyle(
            "AuraaTableHeaderNum",
            fontName="NotoSans-Bold",
            fontSize=8.3,
            leading=11,
            textColor=_MUTED,
            alignment=TA_RIGHT,
        ),
        "table_cell": ParagraphStyle(
            "AuraaTableCell",
            fontName="NotoSans",
            fontSize=9.5,
            leading=13.5,
            textColor=_INK,
            wordWrap="CJK",
        ),
        "table_num": ParagraphStyle(
            "AuraaTableNum",
            fontName="NotoSans",
            fontSize=9.5,
            leading=13.5,
            textColor=_INK,
            alignment=TA_RIGHT,
        ),
        "table_total_label": ParagraphStyle(
            "AuraaTableTotalLabel",
            fontName="NotoSans-Bold",
            fontSize=10.2,
            leading=14,
            textColor=_INK,
        ),
        "table_total_val": ParagraphStyle(
            "AuraaTableTotalVal",
            fontName="NotoSans-Bold",
            fontSize=10.2,
            leading=14,
            textColor=_INK,
            alignment=TA_RIGHT,
        ),
        "note": ParagraphStyle(
            "AuraaNote",
            fontName="NotoSans",
            fontSize=8.4,
            leading=12,
            textColor=_MUTED,
        ),
    }


def _draw_page_chrome(canvas, doc) -> None:
    canvas.saveState()
    page_width, _ = A4
    margin = 18 * mm
    y = 14 * mm

    canvas.setStrokeColor(_LINE)
    canvas.setLineWidth(0.75)
    canvas.line(margin, y + 10, page_width - margin, y + 10)

    canvas.setFont("NotoSans", 8)
    canvas.setFillColor(_MUTED)
    canvas.drawString(margin, y, "AURAA  •  Client Proposal")
    canvas.drawRightString(page_width - margin, y, f"Page {doc.page}")
    canvas.restoreState()


def render_proposal_pdf_from_snapshot(snapshot: dict[str, Any]) -> bytes:
    """Render a client-facing Auraa A4 PDF strictly from an immutable snapshot dict.

    Client budget, remaining/over-budget comparisons, and internal admin notes
    are never present in or rendered by this function.
    """
    _ensure_fonts()
    styles = _build_styles()

    client_name = str(snapshot["clientName"])
    service_name = str(snapshot["serviceName"])
    duration_label = str(snapshot["durationLabel"])
    tier_name = str(snapshot["selectedTierName"])
    is_customized = bool(snapshot.get("isCustomized", False))
    is_sample = bool(snapshot.get("isSample", False))
    valid_until_formatted = str(snapshot["validUntilFormatted"])
    objective = str(snapshot["objective"])
    deliverables = [str(item) for item in snapshot.get("deliverables", [])]
    timeline = list(snapshot.get("timeline", []))
    line_items = list(snapshot.get("lineItems", []))
    total_paise = int(snapshot["totalPaise"])
    rates_note = str(snapshot.get("ratesNote") or "").strip()
    next_steps = [str(step) for step in snapshot.get("nextSteps", [])]
    approved_by_name = str(snapshot.get("approvedByName") or "").strip()

    buffer = BytesIO()
    margin = 18 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=17 * mm,
        bottomMargin=21 * mm,
        title=f"Auraa Proposal - {client_name}",
        author="Auraa",
    )

    content_width = A4[0] - (2 * margin)
    story = []

    brand_cell = [
        Paragraph("AURAA", styles["wordmark"]),
        Paragraph("AGENCY PROPOSAL", styles["wordmark_sub"]),
    ]

    if is_sample:
        badge_table = Table(
            [[Paragraph("SAMPLE PROPOSAL", styles["sample_badge"])]],
            colWidths=[38 * mm],
        )
        badge_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _SAMPLE_BG),
                    ("BOX", (0, 0), (-1, -1), 0.75, _SAMPLE_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        header_table = Table(
            [[brand_cell, badge_table]],
            colWidths=[content_width - 42 * mm, 42 * mm],
        )
        header_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(header_table)
    else:
        header_table = Table([[brand_cell]], colWidths=[content_width])
        header_table.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(header_table)

    story.append(Spacer(1, 7))
    story.append(HRFlowable(width="100%", thickness=1.8, color=_INK, spaceAfter=10))

    story.append(Paragraph("Service Proposal", styles["doc_title"]))
    story.append(Paragraph(f"Prepared for {escape(client_name)}", styles["doc_subtitle"]))
    story.append(Spacer(1, 9))

    package_label = f"{tier_name} (Custom scope)" if is_customized else tier_name

    meta_top = Table(
        [
            [
                [
                    Paragraph("CLIENT", styles["meta_label"]),
                    Spacer(1, 2),
                    Paragraph(escape(client_name), styles["meta_value"]),
                ],
                [
                    Paragraph("SERVICE", styles["meta_label"]),
                    Spacer(1, 2),
                    Paragraph(escape(service_name), styles["meta_value"]),
                ],
            ]
        ],
        colWidths=[content_width * 0.52, content_width * 0.48],
    )
    meta_top.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _SUBTLE),
                ("BOX", (0, 0), (-1, -1), 0.75, _LINE),
                ("LINEBEFORE", (1, 0), (1, 0), 0.5, _LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )

    meta_bottom = Table(
        [
            [
                [
                    Paragraph("PACKAGE", styles["meta_label"]),
                    Spacer(1, 2),
                    Paragraph(escape(package_label), styles["meta_value"]),
                ],
                [
                    Paragraph("TIMELINE", styles["meta_label"]),
                    Spacer(1, 2),
                    Paragraph(escape(duration_label.capitalize()), styles["meta_value"]),
                ],
                [
                    Paragraph("QUOTE VALID UNTIL", styles["meta_label"]),
                    Spacer(1, 2),
                    Paragraph(escape(valid_until_formatted), styles["meta_value"]),
                ],
            ]
        ],
        colWidths=[content_width * 0.36, content_width * 0.30, content_width * 0.34],
    )
    meta_bottom.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _SUBTLE),
                ("LINEBELOW", (0, 0), (-1, -1), 0.75, _LINE),
                ("LINEBEFORE", (0, 0), (0, 0), 0.75, _LINE),
                ("LINEAFTER", (-1, 0), (-1, 0), 0.75, _LINE),
                ("LINEBEFORE", (1, 0), (2, 0), 0.5, _LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(meta_top)
    story.append(meta_bottom)

    story.append(Paragraph("Objective", styles["section"]))
    story.append(Paragraph(escape(objective), styles["body"]))

    story.append(Paragraph("Scope & Deliverables", styles["section"]))
    for deliverable in deliverables:
        story.append(Paragraph(f"•&nbsp;&nbsp;{escape(deliverable)}", styles["bullet"]))

    story.append(Paragraph("Delivery Timeline", styles["section"]))
    timeline_rows = [
        [
            Paragraph(escape(str(step["when"])), styles["timeline_when"]),
            Paragraph(escape(str(step["what"])), styles["body"]),
        ]
        for step in timeline
    ]
    timeline_table = Table(
        timeline_rows,
        colWidths=[28 * mm, content_width - 28 * mm],
    )
    timeline_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEABOVE", (0, 0), (-1, -1), 0.5, _LINE),
                ("LINEBELOW", (0, -1), (-1, -1), 0.5, _LINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(timeline_table)

    story.append(Paragraph("Pricing", styles["section"]))
    pricing_rows = [
        [
            Paragraph("ITEM", styles["table_header"]),
            Paragraph("QTY", styles["table_header_num"]),
            Paragraph("RATE", styles["table_header_num"]),
            Paragraph("AMOUNT", styles["table_header_num"]),
        ]
    ]
    for item in line_items:
        unit_paise = int(item["unitPricePaise"])
        amount_paise = int(item["amountPaise"])
        pricing_rows.append(
            [
                Paragraph(escape(str(item["label"])), styles["table_cell"]),
                Paragraph(str(item["quantity"]), styles["table_num"]),
                Paragraph(escape(format_paise_inr(unit_paise)), styles["table_num"]),
                Paragraph(escape(format_paise_inr(amount_paise)), styles["table_num"]),
            ]
        )
    pricing_rows.append(
        [
            Paragraph("Total quote", styles["table_total_label"]),
            "",
            "",
            Paragraph(escape(format_paise_inr(total_paise)), styles["table_total_val"]),
        ]
    )

    total_row_idx = len(pricing_rows) - 1
    pricing_table = Table(
        pricing_rows,
        colWidths=[
            content_width - 78 * mm,
            18 * mm,
            28 * mm,
            32 * mm,
        ],
    )
    pricing_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.75, _LINE),
                ("BACKGROUND", (0, 0), (-1, 0), _SUBTLE),
                ("LINEBELOW", (0, 0), (-1, total_row_idx - 1), 0.5, _LINE),
                ("SPAN", (0, total_row_idx), (2, total_row_idx)),
                ("BACKGROUND", (0, total_row_idx), (-1, total_row_idx), _SUBTLE),
                ("LINEABOVE", (0, total_row_idx), (-1, total_row_idx), 1.4, _INK),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(pricing_table)
    story.append(Spacer(1, 6))

    note_prefix = f"{rates_note} " if rates_note else ""
    approval_suffix = (
        f" Approved by {approved_by_name}." if approved_by_name else ""
    )
    story.append(
        Paragraph(
            escape(
                f"{note_prefix}Pricing reflects the selected deliverables listed above.{approval_suffix}"
            ),
            styles["note"],
        )
    )

    if next_steps:
        story.append(Paragraph("Next Steps", styles["section"]))
        for idx, step_text in enumerate(next_steps, start=1):
            story.append(Paragraph(f"{idx}.&nbsp;&nbsp;{escape(step_text)}", styles["bullet"]))

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return buffer.getvalue()


def render_proposal_pdf(quote: ProposalQuote) -> bytes:
    """Convenience helper to render PDF from an in-memory ProposalQuote."""
    snapshot = quote.to_approved_snapshot(
        approved_by_name="Auraa",
        approved_at=datetime.now(timezone.utc),
    )
    return render_proposal_pdf_from_snapshot(snapshot)
