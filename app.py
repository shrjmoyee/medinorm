from flask import Flask, request, jsonify
from openai import OpenAI
import os
import logging
from datetime import datetime

from services.ai_extractor import extract_medical_data
from services.fhir_mapper import convert_to_fhir
from services.pdf_parser import extract_text

app = Flask(__name__)

# 🔑 Config
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'pdf'}

# 🔐 API KEY (safe fallback)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or "sk-xxxxxxxx"
client = OpenAI(api_key=OPENAI_API_KEY)

# 📜 Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# -------------------------------
# 📄 FILE VALIDATION
# -------------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# -------------------------------
# 💰 RECONCILIATION
# -------------------------------
def reconcile_revenue(extracted, fhir):
    issues = []

    entries = fhir.get("entry", [])

    has_condition = any(
        e.get("resource", {}).get("resourceType") == "Condition"
        for e in entries
    )

    has_claim = any(
        e.get("resource", {}).get("resourceType") == "Claim"
        for e in entries
    )

    if extracted.get("diagnosis") and not has_condition:
        issues.append("Diagnosis not mapped")

    if extracted.get("bill_amount") is None:
        issues.append("Missing billing amount")

    if extracted.get("bill_amount") and not has_claim:
        issues.append("Claim not generated")

    return {
        "issues": issues,
        "status": "clean" if not issues else "needs_review",
        "issue_count": len(issues)
    }

# -------------------------------
# 🚀 MAIN ROUTE
# -------------------------------
@app.route("/upload", methods=["POST"])
def upload_file():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file provided"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"success": False, "error": "Empty filename"}), 400

        if not allowed_file(file.filename):
            return jsonify({"success": False, "error": "Only PDF allowed"}), 400

        # Extract text
        text = extract_text(file.stream)

        if not text:
            return jsonify({"success": False, "error": "No text found"}), 400

        # AI extraction
        extracted = extract_medical_data(text)

        # FHIR mapping (ONLY ONCE ✅)
        fhir = convert_to_fhir(extracted)

        # Reconciliation
        reconciliation = reconcile_revenue(extracted, fhir)

        return jsonify({
            "success": True,
            "extracted_data": extracted,
            "fhir_bundle": fhir,
            "reconciliation": reconciliation,
            "stats": {
                "text_length": len(text),
                "resources": len(fhir.get("entry", []))
            }
        }), 200

    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    except Exception as e:
        logger.error(f"Server Error: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500

# -------------------------------
# ROOT (SAFE VERSION)
# -------------------------------
@app.route("/")
def home():
    return jsonify({
        "status": "RCM AI Engine Running ✅",
        "endpoint": "/upload (POST PDF)"
    })

# -------------------------------
# FILE SIZE ERROR
# -------------------------------
@app.errorhandler(413)
def too_large(e):
    return jsonify({"success": False, "error": "File too large (max 16MB)"}), 413

# -------------------------------
# RUN
# -------------------------------
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)