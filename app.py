"""
app.py - Flask Web Application for Internal Material Certificate Processing Portal.
100% offline, zero database layers. Writes directly to local CSV.
"""

import os
import secrets
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_file, jsonify, Response, send_from_directory
)
import sqlite3
import pandas as pd
import joblib
import numpy as np
from parse_all import parse_single_mtc, CSV_HEADER

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "bhel_data.db")
ALLOWED_EXTENSIONS = {"pdf"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
# Stable secret key — persists across restarts so sessions are not invalidated
app.secret_key = "bhel-mtc-portal-secret-key-2025"

# ---------------------------------------------------------------------------
# Predictive Maintenance — load ML model on startup
# ---------------------------------------------------------------------------
PM_MODEL_PATH = os.path.join(BASE_DIR, "cnc_model.joblib")
pm_model = None
try:
    pm_model = joblib.load(PM_MODEL_PATH)
    print("[PM] cnc_model.joblib loaded successfully.")
except FileNotFoundError:
    print("[PM] WARNING: cnc_model.joblib not found. Run train_model.py first.")
except Exception as _e:
    print(f"[PM] WARNING: Could not load PM model: {_e}")

# ---------------------------------------------------------------------------
# Hard-coded credentials (fully offline — no DB)
# ---------------------------------------------------------------------------
USERS = {
    "admin": "bhel2025",
    "clerk": "material123",
}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    cols = ", ".join([f'"{col}" TEXT' for col in CSV_HEADER])
    c.execute(f"CREATE TABLE IF NOT EXISTS material_records (id INTEGER PRIMARY KEY AUTOINCREMENT, {cols})")
    conn.commit()
    conn.close()

init_db()


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    if session.get("logged_in"):
        return redirect(url_for("home_hub"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if username in USERS and USERS[username] == password:
            session["logged_in"] = True
            session["username"] = username
            flash("Login successful. Welcome back!", "success")
            return redirect(url_for("home_hub"))
        else:
            flash("Invalid credentials. Please try again.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Home Hub — central landing page after login
# ---------------------------------------------------------------------------
@app.route("/home_hub")
def home_hub():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return render_template("home_hub.html", username=session.get("username", ""))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM material_records ORDER BY id DESC")
    records = [dict(row) for row in c.fetchall()]
    conn.close()
    return render_template("dashboard.html", records=records, columns=CSV_HEADER,
                           username=session.get("username", ""),
                           active_pdf=session.get("active_pdf", None))


# ---------------------------------------------------------------------------
# File upload & parsing
# ---------------------------------------------------------------------------
@app.route("/upload", methods=["POST"])
def upload():
    if not session.get("logged_in"):
        return redirect(url_for("login"))

    if "pdf_files" not in request.files:
        flash("No file part in the request.", "danger")
        return redirect(url_for("dashboard"))

    files = request.files.getlist("pdf_files")
    if not files or all(f.filename == "" for f in files):
        flash("No files selected for upload.", "warning")
        return redirect(url_for("dashboard"))

    success_count = 0
    error_files = []

    for file in files:
        if file and file.filename and allowed_file(file.filename):
            filename = file.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)

            try:
                record = parse_single_mtc(filepath)
                if record:
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    cols = ", ".join([f'"{col}"' for col in CSV_HEADER])
                    placeholders = ", ".join(["?"] * len(CSV_HEADER))
                    values = [str(record.get(col, "")) for col in CSV_HEADER]
                    c.execute(f"INSERT INTO material_records ({cols}) VALUES ({placeholders})", values)
                    conn.commit()
                    conn.close()
                    success_count += 1
                    session['active_pdf'] = filename
                else:
                    error_files.append(filename)
            except Exception as e:
                error_files.append(f"{filename} ({e})")
        else:
            if file.filename:
                error_files.append(f"{file.filename} (not a PDF)")

    if success_count:
        flash(f"Successfully processed {success_count} certificate(s).", "success")
    if error_files:
        flash(f"Failed to process: {', '.join(error_files)}", "danger")

    return redirect(url_for("dashboard"))


@app.route("/view_pdf/<filename>")
def view_pdf(filename):
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/update_cell", methods=["POST"])
def update_cell():
    if not session.get("logged_in"):
        return jsonify({"success": False, "error": "unauthorized"}), 401
    
    data = request.get_json()
    row_id = data.get("id")
    column = data.get("column")
    value = data.get("value")
    
    if column not in CSV_HEADER:
        return jsonify({"success": False, "error": "Invalid column"}), 400
        
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute(f'UPDATE material_records SET "{column}" = ? WHERE id = ?', (value, row_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/delete_row/<int:record_id>", methods=["POST"])
def delete_row(record_id):
    if not session.get("logged_in"):
        return jsonify({"status": "error", "message": "unauthorized"}), 401
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM material_records WHERE id = ?", (record_id,))
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ---------------------------------------------------------------------------
# CSV download
# ---------------------------------------------------------------------------
@app.route("/download-csv")
def download_csv():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM material_records", conn)
    conn.close()
    
    if df.empty:
        flash("No data available yet. Upload certificates first.", "warning")
        return redirect(url_for("dashboard"))
        
    if 'id' in df.columns:
        df = df.drop(columns=['id'])
        
    csv_content = df.to_csv(index=False)
    
    response = Response(
        csv_content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="master_material_registry.csv"',
            "Content-Type": "text/csv; charset=utf-8",
        }
    )
    return response


# ---------------------------------------------------------------------------
# Clear data (utility)
# ---------------------------------------------------------------------------
@app.route("/clear-data", methods=["POST"])
def clear_data():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM material_records")
    conn.commit()
    conn.close()
    
    flash("All data has been cleared.", "info")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# API endpoint for AJAX table refresh
# ---------------------------------------------------------------------------
@app.route("/api/records")
def api_records():
    if not session.get("logged_in"):
        return jsonify({"error": "unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM material_records ORDER BY id DESC")
    records = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify(records)


# ---------------------------------------------------------------------------
# Predictive Maintenance routes
# ---------------------------------------------------------------------------
@app.route("/predictive_maintenance")
def predictive_maintenance():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return render_template("pm_dashboard.html",
                           username=session.get("username", ""),
                           model_loaded=(pm_model is not None))


@app.route('/predict_health', methods=['POST'])
def predict_health():
    data = request.json or {}
    try:
        # 1. Gather sliders and cast them strictly to floating point numbers
        air_temp = float(data.get('air_temp', 300))
        proc_temp = float(data.get('process_temp', 310))
        speed = float(data.get('speed', 1500))
        torque = float(data.get('torque', 40))
        tool_wear = float(data.get('tool_wear', 0))
        
        # 2. Compute true physical parameters
        temp_diff = proc_temp - air_temp
        
        # =====================================================================
        # HARD PHYSICAL SAFETY INTERLOCKS (BHEL SHOP-FLOOR PLC GUARDRAILS)
        # =====================================================================
        
        # INTERLOCK 1: Extreme Spindle Power & Stress Peak (Max Speed + Max Torque)
        if speed >= 2800.0 and torque >= 74.0:
            return jsonify({
                "status": "success",
                "prediction": 1,
                "confidence": 100.00,
                "message": "CRITICAL OVERLOAD: Spindle Power Limit Exceeded! Tool Shear / Motor Stall Imminent."
            })
            
        # INTERLOCK 2: Absolute Cumulative Strain Peak (Max Tool Wear + High Torque)
        if tool_wear >= 240.0 and torque >= 70.0:
            return jsonify({
                "status": "success",
                "prediction": 1,
                "confidence": 100.00,
                "message": "CRITICAL WEAR: Tool Wear Limit Reached under Severe Torque! Replace Cutting Insert."
            })
            
        # INTERLOCK 3: Thermodynamic Failure / Temperature Delta Collapse
        if (torque > 50.0 or speed > 2200.0) and temp_diff <= 1.0:
            return jsonify({
                "status": "success",
                "prediction": 1,
                "confidence": 99.90,
                "message": "THERMAL ANOMALY: Coolant System Failure or Thermal Sensor Stagnation Detected."
            })

        # =====================================================================
        # FALLBACK ENGINE: LIVE ML INFERENCE
        # =====================================================================
        power_kw = (speed * torque) / 9550
        overstrain = torque * tool_wear
        input_features = [[air_temp, proc_temp, speed, torque, tool_wear, temp_diff, power_kw, overstrain]]
        
        probabilities = pm_model.predict_proba(input_features)[0]
        failure_prob = probabilities[1]
        
        # Sensitivity check: alert if danger chance hits 30%
        prediction = 1 if failure_prob >= 0.30 else 0
        confidence_score = failure_prob if prediction == 1 else probabilities[0]
        
        return jsonify({
            "status": "success",
            "prediction": prediction,
            "confidence": round(confidence_score * 100, 2),
            "message": "Normal Operations Under AI Surveillance." if prediction == 0 else "Predictive Maintenance Required."
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"\n{'='*60}")
    print("  BHEL Material Certificate Processing Portal")
    print(f"  Server running at: http://localhost:5000")
    print(f"  Predictive Maintenance: http://localhost:5000/predictive_maintenance")
    print(f"  Database: {DB_PATH}")
    print(f"{'='*60}\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
