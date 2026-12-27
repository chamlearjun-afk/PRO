from models import AuditLog, Disruption, RepairProposal, StudentNotice, TimetableVersion


def get_disruption_history() -> list[dict]:
    disruptions = Disruption.query.order_by(Disruption.created_at.desc()).all()
    items = []
    for d in disruptions:
        approved_prop = next((p for p in d.proposals if p.status == "APPROVED"), None)
        items.append({
            "disruption": d.to_dict(),
            "proposals_count": len(d.proposals),
            "approved_proposal": approved_prop.to_dict() if approved_prop else None,
        })
    return items


def get_repair_intelligence_report(disruption_id: int) -> dict | None:
    d = Disruption.query.get(disruption_id)
    if not d:
        return None
    approved = next((p for p in d.proposals if p.status == "APPROVED"), None)
    rejected = [p.to_dict() for p in d.proposals if p.status != "APPROVED"]
    notices = [n.to_dict() for n in StudentNotice.query.filter_by(disruption_id=d.id).all()]
    audits = [
        a.to_dict()
        for a in AuditLog.query.filter(
            AuditLog.entity_type.in_(["Disruption", "RepairProposal", "TimetableVersion"])
        )
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    ]
    return {
        "disruption": d.to_dict(),
        "approved_proposal": approved.to_dict() if approved else None,
        "other_proposals": rejected,
        "notices": notices,
        "recent_audits": audits,
    }
