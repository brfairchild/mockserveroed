import os
import json
import uuid
from datetime import datetime
from flask import Flask, jsonify, request, render_template_string
import socket

# --- CONFIGURATION ---
HOST = os.getenv("HOST", "0.0.0.0")
DEFAULT_PORT = int(os.getenv("PORT", 8000))  # Default port; may change if in use

app = Flask(__name__)

# Metrics Tracker with History
metrics = {
    "total_calls": 0,
    "data_points": 0,
    "errors": 0,
    "history": {
        "calls": [],
        "data": [],
        "error_logs": []
    }
}

def generate_metasys_event(code, msg, is_error=False):
    return {
        "event": "3D_mapping_upload_failed" if is_error else "data_stream_success",
        "user_id": "01",
        "error_code": str(code),
        "log_level": "ERROR" if is_error else "INFO",
        "log_message": f"[{'ERROR' if is_error else 'INFO'}@{datetime.now().strftime('%H:%M:%S')}] {msg}",
        "meter_id": 22,
        "building": "Robert_Bell",
        "isReliable": "True" if not is_error else "False"
    }

# --- ROUTES ---
@app.route("/status", methods=["GET"])
def status():
    return jsonify({"metrics": metrics})

@app.route("/", methods=["GET"])
def index():
    return render_template_string(_ui_html())

@app.route("/<path:subpath>", methods=["GET"])
def api(subpath):
    metrics["total_calls"] += 1
    call_entry = {"ts": datetime.now().isoformat(), "path": request.path, "ip": request.remote_addr}
    metrics["history"]["calls"].append(call_entry)

    if "objectIdentifiers" in subpath or "samples" in subpath:
        # SUCCESS
        metrics["data_points"] += 5
        data_feed = {"id": str(uuid.uuid4()), "item": "JC-Meter-01", "val": 1200}
        metrics["history"]["data"].append(data_feed)

        event = generate_metasys_event(200, f"Successful feed to {request.path}")
        metrics["history"]["error_logs"].append(event)  # Log success too
        return jsonify(data_feed)
    else:
        # ERROR
        metrics["errors"] += 1
        event = generate_metasys_event(404, f"ID not found: {request.path}", is_error=True)
        metrics["history"]["error_logs"].append(event)
        return jsonify(event), 404

# --- UI HTML ---
def _ui_html():
    return """
<html><head>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=JetBrains+Mono&display=swap" rel="stylesheet">
<style>
body { font-family: 'Inter'; background: #F8F9FA; padding: 40px; color: #1d1d1f; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; max-width: 900px; margin: 0 auto 30px; }
.card { 
    background: white; padding: 24px; border-radius: 12px; border: 1px solid #EEE; 
    box-shadow: 0 2px 5px rgba(0,0,0,0.05); cursor: pointer; transition: all 0.2s;
}
.card:hover { transform: translateY(-3px); border-color: #007AFF; box-shadow: 0 10px 15px rgba(0,0,0,0.05); }
.card:active { transform: translateY(0); }
.val { font-size: 36px; font-weight: 600; color: #007AFF; pointer-events: none; }
.label { font-size: 11px; color: #888; text-transform: uppercase; font-weight: 600; pointer-events: none; }

.inspector { background: white; border: 1px solid #EEE; border-radius: 12px; max-width: 900px; margin: 0 auto; overflow: hidden; }
.inspector-header { background: #F1F3F5; padding: 12px 20px; font-size: 13px; font-weight: 600; border-bottom: 1px solid #EEE; }
.log-area { 
    background: #1e1e1e; color: #D4D4D4; padding: 20px; 
    font-family: 'JetBrains Mono'; font-size: 12px; height: 400px; overflow-y: auto; white-space: pre-wrap; 
}
.active-card { border: 2px solid #007AFF !important; background: #F0F7FF; }
</style></head><body>
    <div class="grid">
        <div class="card" onclick="setView('calls', this)">
            <div class="label">Total API Calls</div>
            <div class="val" id="c">0</div>
        </div>
        <div class="card" onclick="setView('data', this)">
            <div class="label">Data Points Served</div>
            <div class="val" id="p">0</div>
        </div>
        <div class="card" onclick="setView('errors', this)">
            <div class="label">System Events / Errors</div>
            <div class="val" id="e" style="color:#FF3B30">0</div>
        </div>
    </div>

    <div class="inspector">
        <div class="inspector-header" id="view-title">Inspector: Select a category above</div>
        <div class="log-area" id="log-box">Click a card to view detailed raw data logs...</div>
    </div>

    <script>
        let currentView = 'errors';
        let rawData = {};

        async function update() {
            const r = await fetch('/status'); 
            rawData = await r.json();

            document.getElementById('c').innerText = rawData.metrics.total_calls;
            document.getElementById('p').innerText = rawData.metrics.data_points;
            document.getElementById('e').innerText = rawData.metrics.errors;

            renderView();
        }

        function setView(view, el) {
            currentView = view;
            document.querySelectorAll('.card').forEach(c => c.classList.remove('active-card'));
            el.classList.add('active-card');
            renderView();
        }

        function renderView() {
            const box = document.getElementById('log-box');
            const title = document.getElementById('view-title');

            if (!rawData.metrics) return;

            if (currentView === 'calls') {
                title.innerText = "Inspector: Connection History (Raw IP/Path)";
                box.innerText = JSON.stringify(rawData.metrics.history.calls, null, 4);
            } else if (currentView === 'data') {
                title.innerText = "Inspector: Data Points Served (JSON Payload)";
                box.innerText = JSON.stringify(rawData.metrics.history.data, null, 4);
            } else {
                title.innerText = "Inspector: Metasys System Events (JSON Format)";
                box.innerText = JSON.stringify(rawData.metrics.history.error_logs, null, 4);
            }
        }

        setInterval(update, 1000);
        update();
    </script>
</body></html>
"""

# --- FUNCTION TO PICK A FREE PORT ---
def get_free_port(default_port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, default_port))
        port = sock.getsockname()[1]
    except OSError:
        # Port in use → bind to port 0 to let OS pick
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    finally:
        sock.close()
    return port

# --- RUN SERVER ---
if __name__ == "__main__":
    port = get_free_port(DEFAULT_PORT)
    print(f"Interactive Metrics Server running at http://{HOST}:{port}")
    app.run(host=HOST, port=port, debug=True)