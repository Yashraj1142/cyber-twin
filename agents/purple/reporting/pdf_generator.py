
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, KeepTogether
)


PURPLE = colors.HexColor("#512DA8")
LIGHT_PURPLE = colors.HexColor("#F4F0FA")
GREY = colors.HexColor("#666666")


def generate_purple_pdf(report, output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontSize=23,
        leading=28,
        textColor=PURPLE,
        alignment=TA_CENTER,
        spaceAfter=5
    ))

    styles.add(ParagraphStyle(
        name="Section",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=PURPLE,
        spaceBefore=11,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="TableCell",
        parent=styles["BodyText"],
        fontSize=7,
        leading=9,
        wordWrap="CJK"
    ))

    styles.add(ParagraphStyle(
        name="TableHeader",
        parent=styles["BodyText"],
        fontSize=7,
        leading=9,
        textColor=colors.white,
        wordWrap="CJK"
    ))

    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
        textColor=GREY
    ))

    story = []

    def para(value, style="BodyText"):
        return Paragraph(escape(str(value)), styles[style])

    def make_table(rows, widths, header=True):
        formatted = []

        for row_index, row in enumerate(rows):
            style = "TableHeader" if header and row_index == 0 else "TableCell"
            formatted.append([
                Paragraph(escape(str(value)), styles[style])
                for value in row
            ])

        table = Table(
            formatted,
            colWidths=widths,
            repeatRows=1 if header else 0,
            hAlign="LEFT"
        )

        commands = [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]

        if header:
            commands.extend([
                ("BACKGROUND", (0, 0), (-1, 0), PURPLE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, LIGHT_PURPLE])
            ])

        table.setStyle(TableStyle(commands))
        return table

    # Report heading
    story.append(para("CYBER-TWIN", "ReportTitle"))
    story.append(para("PURPLE TEAM SECURITY ASSESSMENT REPORT", "Heading2"))
    story.append(Spacer(1, 7))

    story.append(para(
        "Generated: " + str(
            report.get("generated_at", datetime.now().isoformat())
        ),
        "SmallText"
    ))
    story.append(para(
        "Simulation ID: " + str(report.get("simulation_id", "N/A")),
        "SmallText"
    ))

    summary = report.get("summary") or {}
    metrics = report.get("metrics") or {}
    risk = report.get("risk") or {}

    # 1. Executive summary
    story.append(para("1. Executive Summary", "Section"))

    summary_data = [
        ["Metric", "Result"],
        ["Overall Risk", summary.get("overall_risk", "N/A")],
        ["Detection Gap Findings", summary.get("total_findings", 0)],
        ["Security Score", str(summary.get("security_score", 0)) + "%"],
        ["Detection Coverage", str(metrics.get("detection_coverage", 0)) + "%"],
        ["Attack Events", metrics.get("total_attack_events", 0)],
        ["Detected", metrics.get("detected", 0)],
        ["Partially Detected", metrics.get("partial", 0)],
        ["Missed", metrics.get("missed", 0)]
    ]

    story.append(make_table(
        summary_data,
        [75 * mm, 85 * mm]
    ))

    story.append(para("2. Red–Blue Event Correlations", "Section"))

    correlations = report.get("correlations") or []

    if correlations:
        rows = [["Red Event", "Blue Alert", "Detection", "Match Method"]]

        for item in correlations:
            rows.append([
                item.get("red_event_id", "N/A"),
                item.get("blue_event_id", "N/A"),
                item.get("detection_status", "N/A"),
                item.get("match_method", "N/A")
            ])

        story.append(make_table(
            rows,
            [28 * mm, 48 * mm, 32 * mm, 56 * mm]
        ))
    else:
        story.append(para("No event correlations were recorded."))

    # 3. Detection gaps
    story.append(para("3. Detection Gap Findings", "Section"))

    findings = report.get("findings") or []

    if findings:
        for finding in findings:
            story.append(KeepTogether([
                para("Finding: " + str(finding.get("finding_id", "N/A")), "Heading3"),
                para("Severity: " + str(finding.get("severity", "N/A"))),
                para("Description: " + str(finding.get("description", "N/A"))),
                Spacer(1, 5)
            ]))
    else:
        story.append(para("No detection gaps were identified in this assessment."))

    story.append(para(
        "Note: No detection gaps does not mean that no security weaknesses "
        "exist. It means the analyzed attack activity was detected by the "
        "Blue Agent.",
        "SmallText"
    ))

    # 4. MITRE ATT&CK
    story.append(para("4. MITRE ATT&CK Coverage", "Section"))

    coverage = report.get("mitre_coverage") or []

    if coverage:
        rows = [["Technique ID", "Technique", "Tactic"]]

        for item in coverage:
            rows.append([
                item.get("technique_id", "N/A"),
                item.get("name", "N/A"),
                item.get("tactic", "N/A")
            ])

        story.append(make_table(
            rows,
            [35 * mm, 65 * mm, 64 * mm]
        ))
    else:
        story.append(para("No MITRE ATT&CK techniques mapped."))

    # 5. Risk assessment
    story.append(para("5. Risk Assessment", "Section"))

    story.append(para(
        "Overall risk: " + str(
            risk.get("overall_risk", summary.get("overall_risk", "N/A"))
        )
    ))

    distribution = risk.get("severity_distribution") or {}

    for severity, count in distribution.items():
        story.append(para(str(severity).title() + ": " + str(count)))

    # 6. Recommendations
    story.append(para("6. Security Recommendations", "Section"))

    recommendations = report.get("recommendations") or []

    if recommendations:
        for index, item in enumerate(recommendations, 1):
            recommendation_list = item.get("recommendation", [])

            if not isinstance(recommendation_list, list):
                recommendation_list = [recommendation_list]

            block = [
                para(
                    str(index) + ". " + str(
                        item.get(
                            "technique_name",
                            item.get("category", "Security Improvement")
                        )
                    ),
                    "Heading3"
                ),
                para("Category: " + str(item.get("category", "General"))),
                para("Recommendations:")
            ]

            for value in recommendation_list:
                block.append(para("- " + str(value)))

            block.extend([
                para("Validation: " + str(item.get("validation", "N/A"))),
                Spacer(1, 6)
            ])

            story.append(KeepTogether(block))
    else:
        story.append(para("No recommendations were generated."))

    story.append(Spacer(1, 12))
    story.append(para(
        "End of Report | CYBER-TWIN Purple Agent",
        "SmallText"
    ))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(GREY)
        canvas.drawString(
            18 * mm, 10 * mm,
            "CYBER-TWIN | Confidential Assessment"
        )
        canvas.drawRightString(
            192 * mm, 10 * mm,
            "Page " + str(document.page)
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)

    return output_path
