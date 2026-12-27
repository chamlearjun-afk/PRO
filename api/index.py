import os
import sys
import traceback

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

try:
    from app import app
except Exception:
    tb = traceback.format_exc()
    print("VERCEL_STARTUP_ERROR:\n", tb, file=sys.stderr)
    from flask import Flask
    app = Flask(__name__)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def startup_error(path):
        return f"<pre>SchedResQ Startup Error:\n{tb}</pre>", 500
