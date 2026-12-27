from functools import wraps
from flask import current_app, jsonify, redirect, request, session, url_for


def is_coordinator_authenticated() -> bool:
    return bool(session.get("coordinator_authenticated"))


def get_current_actor() -> str:
    return session.get("coordinator_username", "coordinator")


def coordinator_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_app.config.get("TESTING"):
            return fn(*args, **kwargs)
        if not is_coordinator_authenticated():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Coordinator authentication required."}), 401
            return redirect(url_for("dashboard.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper
