"""
Report Exporter
Generates a formatted .docx clinical report from MedAgent output.
"""
import io
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


SEVERITY_COLORS = {
    "contraindicated": RGBColor(0xC0, 0x39, 0x2B),
    "major": RGBColor(0xE6, 0x7E, 0x22),
    "moderate": RGBColor(0xF3, 0x9C, 0x12),
    "minor": RGBColor(0x27, 0xAE, 0x60),
    "emergency": RGBColor(0xC0, 0x39, 0x2B),
    "urgent": RGBColor(0xE6, 0x7E, 0x22),
    "routine": RGBColor(0x27, 0xAE, 0x60),
}

PROB_COLORS = {
    "high": RGBColor(0xC0, 0x39, 0x2B),
    "moderate": RGBColor(0xE6, 0x7E, 0x22),
    "low": RGBColor(0x27, 0xAE, 0x60),
}


def _add_heading(doc: Document, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    h.runs[0].font.color.rgb = RGBColor(0x1A, 0x3A, 0x5C)


def _add_colored_run(para, text: str, color: RGBColor = None, bold: bool = False):
    run = para.add_run(text)
    if color:
        run.font.color.rgb = color
    run.bold = bold
    return run


def export_report(state: dict) -> bytes:
    """
    Generate a .docx report from MedAgent final state.
    Returns bytes for Streamlit download_button.
    """
    doc = Document()

    # ── Header ──
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("MedAgent Clinical Decision Support Report")
    run.font.size = Pt(18)
    run.bold = True
    run.font.color.rgb = RGBColor(0x1A, 0x3A, 0x5C)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.add_run(f"Generated: {datetime.now().strftime('%B %d, %Y — %H:%M')}")
    sub.add_run(f"   |   Session: {state.get('session_id', 'N/A')}")
    doc.add_paragraph()

    # ── Disclaimer ──
    disc = doc.add_paragraph()
    disc.add_run(
        "⚠️ DISCLAIMER: This report is AI-generated clinical decision support. "
        "It is NOT a substitute for professional medical judgment. "
        "Always apply clinical expertise and patient-specific context."
    ).bold = True
    doc.add_paragraph()

    # ── Patient Summary ──
    _add_heading(doc, "Patient Summary", 1)
    patient = state.get("patient", {})
    table = doc.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    cells = [
        ("Age / Sex", f"{patient.get('age', 'N/A')} / {patient.get('sex', 'N/A')}"),
        ("Symptoms", ", ".join(patient.get("symptoms", []))),
        ("Current Medications", ", ".join(patient.get("current_medications", [])) or "None"),
        ("Allergies", ", ".join(patient.get("allergies", [])) or "None"),
    ]
    for i, (label, value) in enumerate(cells):
        table.rows[i].cells[0].text = label
        table.rows[i].cells[0].paragraphs[0].runs[0].bold = True
        table.rows[i].cells[1].text = value
    doc.add_paragraph()

    # ── Safety / Triage ──
    _add_heading(doc, "Safety & Triage", 1)
    sr = state.get("safety_result", {})
    if sr:
        triage = sr.get("triage_level", "routine")
        p = doc.add_paragraph()
        p.add_run("Triage Level: ").bold = True
        _add_colored_run(
            p,
            triage.upper(),
            SEVERITY_COLORS.get(triage, RGBColor(0x27, 0xAE, 0x60)),
            bold=True,
        )
        if sr.get("is_emergency"):
            p2 = doc.add_paragraph()
            _add_colored_run(
                p2,
                f"⚠️ EMERGENCY: {sr.get('emergency_reason', '')}",
                RGBColor(0xC0, 0x39, 0x2B),
                bold=True,
            )
        flags = sr.get("red_flags_detected", [])
        if flags:
            doc.add_paragraph("Red Flags Detected:").runs[0].bold = True
            for flag in flags:
                doc.add_paragraph(flag, style="List Bullet")
        doc.add_paragraph(f"Action: {sr.get('action_required', '')}")
    doc.add_paragraph()

    # ── Differential Diagnosis ──
    _add_heading(doc, "Differential Diagnoses", 1)
    dx = state.get("diagnosis_result", {})
    if dx and dx.get("differentials"):
        for i, diff in enumerate(dx["differentials"], 1):
            p = doc.add_paragraph()
            p.add_run(f"{i}. {diff.get('condition', 'Unknown')} ").bold = True
            p.add_run(f"[{diff.get('icd10', '?')}]  ")
            prob = diff.get("probability", "unknown")
            _add_colored_run(p, f"● {prob.upper()}", PROB_COLORS.get(prob))
            doc.add_paragraph(f"   Reasoning: {diff.get('reasoning', '')}")
            if diff.get("ruling_out"):
                doc.add_paragraph(f"   Rule out: {diff.get('ruling_out', '')}")
        if dx.get("suggested_workup"):
            doc.add_paragraph("Suggested Workup:").runs[0].bold = True
            for item in dx["suggested_workup"]:
                doc.add_paragraph(item, style="List Bullet")
    else:
        doc.add_paragraph("No diagnosis data available.")
    doc.add_paragraph()

    # ── Treatment Plan ──
    _add_heading(doc, "Treatment Plan", 1)
    tx = state.get("treatment_result", {})
    if tx and tx.get("treatment_steps"):
        doc.add_paragraph(f"Target condition: {tx.get('primary_condition', '')}").runs[0].bold = True
        for i, step in enumerate(tx["treatment_steps"], 1):
            p = doc.add_paragraph(style="List Number")
            p.add_run(f"{step.get('step', '')}").bold = True
            if step.get("specific_agent"):
                p.add_run(f"  — {step.get('specific_agent')}")
            p.add_run(f"  [Evidence: {step.get('evidence_level', 'C')}]")
            if step.get("rationale"):
                doc.add_paragraph(f"     Rationale: {step.get('rationale', '')}")
        if tx.get("lifestyle_advice"):
            doc.add_paragraph("Lifestyle & Non-pharmacological:").runs[0].bold = True
            for advice in tx["lifestyle_advice"]:
                doc.add_paragraph(advice, style="List Bullet")
        doc.add_paragraph(f"Follow-up: {tx.get('follow_up', '')}")
    else:
        doc.add_paragraph("No treatment plan generated.")
    doc.add_paragraph()

    # ── Drug Interactions ──
    _add_heading(doc, "Drug Interaction Analysis", 1)
    drug = state.get("drug_result", {})
    if drug:
        interactions = drug.get("interactions_found", [])
        if interactions:
            for ix in interactions:
                sev = ix.get("severity", "minor")
                p = doc.add_paragraph()
                _add_colored_run(
                    p,
                    f"[{sev.upper()}] ",
                    SEVERITY_COLORS.get(sev),
                    bold=True,
                )
                p.add_run(f"{ix.get('drug_a', '?')} ↔ {ix.get('drug_b', '?')}: ")
                p.add_run(ix.get("description", ""))
                if ix.get("management"):
                    doc.add_paragraph(f"   Management: {ix.get('management', '')}")
        else:
            doc.add_paragraph("✓ No significant drug interactions detected.")
        if drug.get("contraindications"):
            doc.add_paragraph("Contraindications:").runs[0].bold = True
            for c in drug["contraindications"]:
                doc.add_paragraph(c, style="List Bullet")
        if drug.get("recommendations"):
            doc.add_paragraph("Recommendations:").runs[0].bold = True
            for r in drug["recommendations"]:
                doc.add_paragraph(r, style="List Bullet")
    doc.add_paragraph()

    # ── References ──
    citations = state.get("all_citations", [])
    if citations:
        _add_heading(doc, "References", 1)
        for i, c in enumerate(citations, 1):
            p = doc.add_paragraph(style="List Number")
            p.add_run(f"{c.get('title', 'Untitled')} — {c.get('source', '').upper()}")
            if c.get("pmid"):
                p.add_run(f"  PMID: {c.get('pmid')}")
            if c.get("url"):
                p.add_run(f"  {c.get('url')}")

    # ── Footer disclaimer ──
    doc.add_page_break()
    footer = doc.add_paragraph(
        "This report was generated by MedAgent, an AI clinical decision support tool. "
        "It is intended to assist — not replace — qualified healthcare professionals. "
        "Patient safety decisions must always involve a licensed clinician.\n"
        f"Generated: {datetime.now().isoformat()} | Model: claude-sonnet-4"
    )
    footer.runs[0].font.size = Pt(9)
    footer.runs[0].font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    # Serialize to bytes
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
