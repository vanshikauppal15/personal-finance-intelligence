import os
import tempfile

from flask import Blueprint, current_app, jsonify, request

from app.data.validation import CSVValidationError
from app.services.pipeline import run_pipeline

api = Blueprint("api", __name__, url_prefix="/api")


@api.post("/upload")
def upload():
    file = request.files.get("file")
    if file is None or file.filename == "":
        return jsonify(error="No file was uploaded. Choose a CSV file and try again."), 400
    if not file.filename.lower().endswith(".csv"):
        return jsonify(error="Only .csv files are supported."), 400

    temp_path = None
    try:
        # The pipeline reads from a file path, so keep a temporary copy
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as temp:
            file.save(temp)
            temp_path = temp.name
        return jsonify(run_pipeline(temp_path))
    except (CSVValidationError, ValueError) as error:
        return jsonify(error=str(error)), 400
    except Exception as error:
        if current_app.debug:
            current_app.logger.exception("Upload failed")
        else:
            current_app.logger.error("Upload failed: %s", type(error).__name__)
        return jsonify(error="Something went wrong while analysing this file."), 500
    finally:
        # Always delete the temporary copy, even when something failed
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)