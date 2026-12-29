from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


FOREST = colors.HexColor("#163A2B")
SAGE = colors.HexColor("#4E6E58")
CREAM = colors.HexColor("#F7F4EC")
BORDER = colors.HexColor("#D8D1C2")
EARTH = colors.HexColor("#B86B35")


def build_farm_report_pdf(user, farms, crops, expenses, harvests, tasks) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title=f"KrishiMitra Farm Report — {user.full_name}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("KMTitle", parent=styles["Heading1"], textColor=FOREST, fontSize=20, spaceAfter=4)
    subtitle_style = ParagraphStyle("KMSub", parent=styles["Normal"], textColor=SAGE, fontSize=10, spaceAfter=14)
    h2_style = ParagraphStyle("KMH2", parent=styles["Heading2"], textColor=FOREST, fontSize=13, spaceBefore=14, spaceAfter=6)
    note_style = ParagraphStyle("KMNote", parent=styles["Normal"], textColor=colors.HexColor("#414A44"), fontSize=9)

    elements = [
        Paragraph("KrishiMitra — Comprehensive Farm Report", title_style),
        Paragraph(
            f"Farmer: <b>{user.full_name}</b> &nbsp;|&nbsp; Location: {user.location_label} &nbsp;|&nbsp; "
            f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}",
            subtitle_style,
        ),
    ]

    total_acres = sum(float(f.area_acres or 0) for f in farms)
    total_expense = sum(float(e.amount or 0) for e in expenses)
    total_revenue = sum(float(h.total_revenue or 0) for h in harvests)
    net_balance = total_revenue - total_expense

    summary_data = [
        ["Registered Farms", "Total Acreage", "Active Crops", "Total Expenses", "Harvest Revenue", "Net Balance"],
        [
            str(len(farms)),
            f"{total_acres:.2f} ac",
            str(len([c for c in crops if c.status == "growing"])),
            f"INR {total_expense:,.0f}",
            f"INR {total_revenue:,.0f}",
            f"INR {net_balance:,.0f}",
        ],
    ]
    t = Table(summary_data, colWidths=[2.7 * cm, 2.7 * cm, 2.5 * cm, 3.2 * cm, 3.3 * cm, 3.2 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("BACKGROUND", (0, 1), (-1, 1), CREAM),
                ("TEXTCOLOR", (0, 1), (-1, 1), FOREST),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(t)

    def _section_table(heading: str, headers: list[str], rows: list[list[str]], col_widths=None):
        elements.append(Paragraph(heading, h2_style))
        if not rows:
            elements.append(Paragraph("No records available for this section yet.", note_style))
            return
        data = [headers] + rows
        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SAGE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CREAM]),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.3, BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        elements.append(tbl)

    _section_table(
        "Farms & Plots",
        ["Name", "District / State", "Area (ac)", "Soil Type", "Irrigation", "pH"],
        [
            [
                f.name,
                ", ".join(p for p in (f.district, f.state) if p) or f.location or "-",
                f"{float(f.area_acres or 0):.2f}",
                f.soil_type or "-",
                f.irrigation_type or "-",
                f"{float(f.soil_ph):.1f}" if f.soil_ph is not None else "-",
            ]
            for f in farms
        ],
        [4.0 * cm, 4.0 * cm, 2.2 * cm, 2.8 * cm, 3.0 * cm, 1.6 * cm],
    )

    _section_table(
        "Active & Recorded Crops",
        ["Crop", "Variety", "Season", "Area (ac)", "Stage", "Status"],
        [
            [
                c.crop_name,
                c.variety or "-",
                c.season,
                f"{float(c.area_acres or 0):.2f}",
                c.growth_stage,
                c.status.title(),
            ]
            for c in crops[:30]
        ],
        [3.6 * cm, 3.0 * cm, 2.4 * cm, 2.2 * cm, 3.4 * cm, 3.0 * cm],
    )

    _section_table(
        "Recent Expenses (Latest 25)",
        ["Date", "Title", "Category", "Vendor", "Amount (INR)"],
        [
            [
                e.expense_date.isoformat() if e.expense_date else "-",
                e.title,
                e.category.title(),
                e.vendor or "-",
                f"{float(e.amount or 0):,.2f}",
            ]
            for e in expenses[:25]
        ],
        [2.6 * cm, 5.2 * cm, 3.0 * cm, 3.6 * cm, 3.2 * cm],
    )

    _section_table(
        "Harvest Records (Latest 25)",
        ["Date", "Crop", "Quantity (kg)", "Grade", "Rate/kg", "Revenue (INR)"],
        [
            [
                h.harvest_date.isoformat() if h.harvest_date else "-",
                h.crop_name,
                f"{float(h.quantity_kg or 0):,.1f}",
                h.quality_grade or "-",
                f"{float(h.market_price_per_kg or 0):,.2f}",
                f"{float(h.total_revenue or 0):,.2f}",
            ]
            for h in harvests[:25]
        ],
        [2.6 * cm, 3.4 * cm, 2.8 * cm, 2.5 * cm, 2.7 * cm, 3.6 * cm],
    )

    _section_table(
        "Pending & Recent Tasks",
        ["Due Date", "Task", "Category", "Priority", "Status"],
        [
            [
                tk.due_date.isoformat() if tk.due_date else "-",
                tk.title,
                tk.category.title(),
                tk.priority.title(),
                tk.status.replace("_", " ").title(),
            ]
            for tk in tasks[:20]
        ],
        [2.6 * cm, 6.4 * cm, 3.0 * cm, 2.6 * cm, 3.0 * cm],
    )

    elements.append(Spacer(1, 14))
    elements.append(
        Paragraph(
            "Report generated by KrishiMitra. All figures reflect records stored securely in your private farm workspace.",
            ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8, textColor=EARTH),
        )
    )

    doc.build(elements)
    buffer.seek(0)
    return buffer
