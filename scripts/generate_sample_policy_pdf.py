"""Generate the searchable policy PDF used by real browser tests."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf" / "AskMyPolicy-Sample-Employee-Policy.pdf"

NAVY = colors.HexColor("#0F172A")
INDIGO = colors.HexColor("#4F46E5")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#EEF2FF")
BORDER = colors.HexColor("#CBD5E1")


def _header_footer(canvas, document) -> None:
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, height - 17 * mm, width, 17 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(18 * mm, height - 10.5 * mm, "ASKMYPOLICY - SAMPLE EMPLOYEE POLICY")
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(18 * mm, 11 * mm, "Fictional QA fixture - not an actual company policy")
    canvas.drawRightString(width - 18 * mm, 11 * mm, f"Page {document.page}")
    canvas.restoreState()


def _policy_block(styles, heading: str, body: str) -> Table:
    content = Paragraph(f"<b>{heading}:</b> {body}", styles["PolicyBody"])
    block = Table([[content]], colWidths=[168 * mm])
    block.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 13),
                ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                ("TOPPADDING", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
            ]
        )
    )
    return block


def build_pdf(output: Path = OUTPUT) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="DocumentTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=27,
            leading=32,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Subtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=SLATE,
            alignment=TA_CENTER,
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=25,
            textColor=NAVY,
            spaceAfter=9,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Intro",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=16,
            textColor=SLATE,
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            name="PolicyBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=16,
            textColor=NAVY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Callout",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=15,
            textColor=INDIGO,
            alignment=TA_CENTER,
        )
    )

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        rightMargin=21 * mm,
        leftMargin=21 * mm,
        topMargin=27 * mm,
        bottomMargin=20 * mm,
        title="AskMyPolicy Sample Employee Policy",
        author="AskMyPolicy QA",
        subject="Searchable policy fixture for grounded citation testing",
    )

    notice = Table(
        [[Paragraph("FICTIONAL SEARCHABLE POLICY FOR AUTOMATED QA", styles["Callout"])]],
        colWidths=[168 * mm],
    )
    notice.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#A5B4FC")),
                ("TOPPADDING", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
            ]
        )
    )

    story = [
        Spacer(1, 12 * mm),
        Paragraph("Employee Policy Handbook", styles["DocumentTitle"]),
        Paragraph("Effective 01 July 2026 - Version 1.0", styles["Subtitle"]),
        notice,
        Spacer(1, 12 * mm),
        Paragraph("1. Leave and remote work", styles["SectionTitle"]),
        Paragraph(
            "These rules define standard time-away and flexible-work benefits for eligible full-time employees.",
            styles["Intro"],
        ),
        _policy_block(
            styles,
            "Annual leave entitlement",
            "Employees receive 18 working days of paid annual leave in each calendar year. Requests require manager approval and should be submitted before the planned absence.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Sick leave entitlement",
            "Employees receive 10 working days of paid sick leave in each calendar year. HR may request medical documentation after three consecutive working days.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Remote work allowance",
            "Eligible employees may work remotely for up to two days per week with manager approval. Business-critical on-site requirements take priority.",
        ),
        PageBreak(),
        Paragraph("2. Travel and expense reimbursement", styles["SectionTitle"]),
        Paragraph(
            "Employees must use reasonable, business-related costs and follow the approval and evidence rules below.",
            styles["Intro"],
        ),
        _policy_block(
            styles,
            "Travel reimbursement limit",
            "The maximum reimbursable amount for local travel is INR 2,500 per approved trip. Costs above this limit require written HR approval before travel.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Expense submission deadline",
            "Expense claims must be submitted within 10 calendar days after the expense date. Late claims may be rejected unless HR approves an exception.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Receipt requirement",
            "An itemized receipt is required for every claim above INR 500. The receipt must show the vendor, transaction date, and paid amount.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Meal reimbursement limit",
            "Approved business meals are reimbursable up to INR 1,200 per employee per day, excluding alcohol and personal purchases.",
        ),
        PageBreak(),
        Paragraph("3. Employment and information security", styles["SectionTitle"]),
        Paragraph(
            "These conditions protect both employees and company information during and after employment.",
            styles["Intro"],
        ),
        _policy_block(
            styles,
            "Notice period",
            "An employee who resigns must serve 45 working days of notice unless HR confirms a different written arrangement.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Confidential information",
            "Employees must protect customer data, credentials, source code, pricing, and internal documents. Confidential information must not be copied to personal accounts.",
        ),
        Spacer(1, 7),
        _policy_block(
            styles,
            "Security incident reporting",
            "Suspected data loss, phishing, or unauthorized access must be reported to the security team within one hour of discovery.",
        ),
        Spacer(1, 14 * mm),
        Paragraph(
            "End of fictional sample policy. Company-specific rules always take priority over this QA fixture.",
            styles["Subtitle"],
        ),
    ]

    document.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return output


if __name__ == "__main__":
    print(build_pdf())
