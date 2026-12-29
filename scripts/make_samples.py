"""Create the fictional sample PDFs. Requires: pip install reportlab"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).resolve().parent.parent / "samples"
S = getSampleStyleSheet()
NOTE = "Fictional sample document. All names and figures are invented."


def build(name, story):
    def footer(canvas, doc):
        canvas.setFont("Helvetica-Oblique", 8)
        canvas.drawString(72, 36, NOTE)

    SimpleDocTemplate(str(OUT / name), pagesize=A4, title=name, invariant=1).build(
        story, onFirstPage=footer, onLaterPages=footer
    )


def quotation(name, supplier, number, date, valid, price, delivery, subtotal, tax, total, terms):
    items = [
        ["Item", "Qty", "Unit price", "Amount"],
        ["Adjustable workbench", "40", f"GBP {price:,.2f}", f"GBP {40 * price:,.2f}"],
        ["Delivery", "1", f"GBP {delivery:,.2f}", f"GBP {delivery:,.2f}"],
    ]
    table = Table(items, colWidths=[190, 50, 100, 110], hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
    ]))
    story = [
        Paragraph(supplier, S["Title"]),
        Paragraph(f"Quotation number: {number}", S["Normal"]),
        Paragraph(f"Date: {date}", S["Normal"]),
        Paragraph(f"Valid until: {valid}", S["Normal"]),
        Spacer(1, 16), table, Spacer(1, 12),
        Paragraph(f"Subtotal: {subtotal}", S["Normal"]),
        Paragraph(f"VAT at 20%: {tax}", S["Normal"]),
        Paragraph(f"<b>Total payable: {total}</b>", S["Normal"]),
        Spacer(1, 16), Paragraph("Terms", S["Heading2"]),
    ]
    build(name, story + [Paragraph(t, S["Normal"]) for t in terms])


def main():
    OUT.mkdir(exist_ok=True)
    quotation("quote_alder.pdf", "Alder Example Fittings Ltd", "AEF-1042", "4 January 2027",
              "3 February 2027", 285, 480, "GBP 11,880.00", "GBP 2,376.00", "GBP 14,256.00", [
                  "Delivery within 15 working days of order.",
                  "Payment due 30 days from invoice date.",
                  "All workbenches carry a 5-year warranty.",
              ])
    quotation("quote_birch.pdf", "Birch Sample Supplies Ltd", "Q-77810", "6 January 2027",
              "20 January 2027", 262, 650, "GBP 11,130.00", "GBP 2,226.00", "GBP 13,356.00", [
                  "Estimated delivery: 6 weeks.",
                  "50% deposit with order, balance before dispatch.",
              ])
    # The stated total is wrong on purpose. The correct figure is GBP 14,304.00.
    quotation("quote_cedar.pdf", "Cedar Demo Interiors Ltd", "CDI/2027/018", "5 January 2027",
              "5 March 2027", 298, 0, "GBP 11,920.00", "GBP 2,384.00", "GBP 14,340.00", [
                  "Delivery within 10 working days of order.",
                  "Payment due 14 days from invoice date.",
                  "Goods are covered by a 2-year warranty.",
              ])

    clauses = [
        ("1. Parties", 'This agreement is between Northfield Example Retail Ltd (the "Client") and '
                       'Larkspur Sample Analytics Ltd (the "Provider").'),
        ("2. Term", "The agreement starts on 1 February 2027 and continues for an initial term of 12 months. "
                    "It then renews automatically for further periods of 12 months unless either party gives notice."),
        ("3. Fees", "The Client will pay each undisputed invoice within 30 days of receipt."),
        None,
        ("4. Termination", "Either party may end this agreement by giving at least 60 days' written notice."),
        ("5. Liability", "Each party's total liability in any contract year is limited to GBP 50,000. This limit "
                         "does not apply to liability that cannot be limited by law."),
        ("6. Governing law", "This agreement is governed by the laws of England and Wales."),
    ]
    story = [Paragraph("Services Agreement", S["Title"])]
    for clause in clauses:
        if clause is None:
            story.append(PageBreak())
        else:
            story += [Paragraph(clause[0], S["Heading2"]), Paragraph(clause[1], S["Normal"]), Spacer(1, 8)]
    build("services_agreement.pdf", story)

    # 47/50 = 94.0% sensitivity and 912/950 = 96.0% specificity.
    build("screening_study.pdf", [
        Paragraph("Accuracy of an Invented Screening Test: A Fictional Study", S["Title"]),
        Paragraph("Methods", S["Heading2"]),
        Paragraph("We carried out a prospective cohort study at three invented clinics. Adults aged 40 to 65 with "
                  "no previous diagnosis were invited. Of 1,040 adults enrolled, 1,000 completed the study and "
                  "were included in the analysis; 40 (3.8%) were lost to follow-up.", S["Normal"]),
        Paragraph("Results", S["Heading2"]),
        Paragraph("The condition was confirmed in 50 participants. The test identified 47 of them, giving a "
                  "sensitivity of 94.0%. It was negative in 912 of 950 participants without the condition, "
                  "giving a specificity of 96.0%. Predictive values are not presented here.", S["Normal"]),
        Paragraph("Limitations", S["Heading2"]),
        Paragraph("Only 50 participants had the condition, so the sensitivity estimate is imprecise. All clinics "
                  "were in one region.", S["Normal"]),
    ])


if __name__ == "__main__":
    main()
