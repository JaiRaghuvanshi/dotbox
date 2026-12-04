import json
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from engine import ScamGraphEngine

EXPORT_DIR = Path("exports")


def build_case_file_data(engine: ScamGraphEngine, campaign: dict):
    comp_set = set(campaign["indicator_ids"])
    nodes = [engine.G.nodes[n] for n in campaign["indicator_ids"]]

    upis = [n["value"] for n in nodes if n["type"] == "upi"]
    domains = [n["value"] for n in nodes if n["type"] == "domain"]
    phones = [n["value"] for n in nodes if n["type"] == "phone"]
    senders = [n["value"] for n in nodes if n["type"] in {"sms_sender", "telegram"}]

    # Collect timeline events for this campaign
    timeline = [
        ev for ev in engine.events if ev["indicator_id"] in comp_set
    ]

    # Top evidence links
    evidence_rows = []
    for u, v, d in engine.G.edges(data=True):
        if u in comp_set and v in comp_set and d["weight"] >= 0.55:
            evidence_rows.append({
                "source": engine.G.nodes[u]["value"],
                "target": engine.G.nodes[v]["value"],
                "relation": d["relation_type"],
                "confidence": d["weight"],
                "evidence": d["evidence"],
            })
    evidence_rows.sort(key=lambda x: -x["confidence"])

    summary = (
        f"This case file documents a coordinated '{campaign['scam_type']}' operation "
        f"active between {campaign['active_window']}. The network comprises {campaign['indicator_count']} "
        f"linked infrastructure indicators including {len(domains)} domains, {len(upis)} UPI payout handles, "
        f"and {len(phones)} phone numbers, tied together by shared technical fingerprints."
    )

    actions = [
        {
            "authority": "NPCI / Acquiring Bank (1930 Cybercrime Desk)",
            "action": f"Freeze and flag {len(upis)} UPI handles for suspicious merchant/payout activity.",
            "targets": upis,
        },
        {
            "authority": "Domain Registrar / CERT-In",
            "action": f"Suspend {len(domains)} lookalike domains hosting phishing/payment pages.",
            "targets": domains[:10],
        },
        {
            "authority": "TRAI / Telecom Service Providers",
            "action": f"Block {len(phones)} helpline numbers and {len(senders)} SMS/Telegram lure channels.",
            "targets": phones[:5] + senders[:5],
        },
    ]

    takedown_emails = {
        "bank_npci_email": (
            f"Subject: Urgent UPI Freeze Request - {campaign['scam_type']} ({campaign['campaign_id']})\n\n"
            f"Dear Nodal Officer,\n\n"
            f"Our investigation identified {len(upis)} UPI handles actively receiving payments from "
            f"{len(domains)} linked scam domains ({campaign['active_window']}):\n"
            + "\n".join(f"  - {u}" for u in upis)
            + "\n\nPlease initiate an immediate debit freeze and trace downstream beneficiary accounts.\n"
        ),
        "registrar_certin_email": (
            f"Subject: Abuse / Domain Suspension Request - {campaign['scam_type']} ({campaign['campaign_id']})\n\n"
            f"Dear Abuse Team,\n\n"
            f"The following domains share identical technical fingerprints (SSL/Analytics/WHOIS) and are part of an active phishing cluster:\n"
            + "\n".join(f"  - {d}" for d in domains[:10])
            + "\n\nPlease suspend these domains and preserve registration logs for law enforcement.\n"
        ),
    }

    return {
        "campaign_id": campaign["campaign_id"],
        "scam_type": campaign["scam_type"],
        "active_window": campaign["active_window"],
        "plain_language_summary": summary,
        "indicator_counts": campaign["breakdown"],
        "top_fingerprints": campaign["top_fingerprints"],
        "timeline": timeline,
        "evidence_sample": evidence_rows[:25],
        "actionable_next_steps": actions,
        "draft_takedown_emails": takedown_emails,
    }


def export_case_file(engine: ScamGraphEngine, campaign: dict, out_dir: Path = EXPORT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    data = build_case_file_data(engine, campaign)

    json_path = out_dir / f"case_file_{campaign['campaign_id']}.json"
    with open(json_path, "w") as f:
        json.dump(data, f, indent=2)

    pdf_path = out_dir / f"case_file_{campaign['campaign_id']}.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(f"POLICE & ANALYST CASE FILE: {data['scam_type']}", styles["Title"]))
    story.append(Paragraph(f"Campaign ID: {data['campaign_id']} | Active Window: {data['active_window']}", styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("1. Plain-Language Summary", styles["Heading2"]))
    story.append(Paragraph(data["plain_language_summary"], styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("2. Actionable Next Steps (Who Acts on What)", styles["Heading2"]))
    for act in data["actionable_next_steps"]:
        targets_str = ", ".join(act["targets"][:5])
        story.append(Paragraph(f"<b>{act['authority']}:</b> {act['action']} (Sample: {targets_str})", styles["Normal"]))
        story.append(Spacer(1, 4))
    story.append(Spacer(1, 8))

    story.append(Paragraph("3. Chronological Timeline", styles["Heading2"]))
    for ev in data["timeline"]:
        story.append(Paragraph(f"<b>{ev['date']}</b> [{ev['event_type']}]: {ev['summary']}", styles["Normal"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("4. Key Linked Evidence (Top 10 High-Confidence Links)", styles["Heading2"]))
    table_data = [["Source", "Target", "Relation", "Conf."]]
    for row in data["evidence_sample"][:10]:
        table_data.append([row["source"][:28], row["target"][:28], row["relation"], str(row["confidence"])])

    t = Table(table_data, colWidths=[150, 150, 110, 45])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ]))
    story.append(t)

    doc.build(story)
    return json_path, pdf_path, data


if __name__ == "__main__":
    eng = ScamGraphEngine()
    camps, _ = eng.unmask_campaigns()
    for c in camps:
        jp, pp, _ = export_case_file(eng, c)
        print(f"Exported {jp} and {pp}")
