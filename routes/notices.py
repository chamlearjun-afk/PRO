from flask import Blueprint, jsonify, render_template, request
from models import ClassGroup, Disruption, StudentNotice

notices_bp = Blueprint("notices", __name__)


def _query_notices():
    class_id = request.args.get("class_id", type=int)
    disruption_id = request.args.get("disruption_id", type=int)
    q = StudentNotice.query
    if class_id:
        q = q.filter(StudentNotice.class_group_id == class_id)
    if disruption_id:
        q = q.filter(StudentNotice.disruption_id == disruption_id)
    return q.order_by(StudentNotice.created_at.desc()).all()


@notices_bp.route("/notices")
def index():
    notices = _query_notices()
    classes = ClassGroup.query.order_by(ClassGroup.name).all()
    disruptions = Disruption.query.order_by(Disruption.created_at.desc()).all()
    return render_template("notices.html", notices=notices, classes=classes, disruptions=disruptions)


@notices_bp.route("/api/notices")
def api_notices():
    return jsonify([n.to_dict() for n in _query_notices()]), 200
