
from flask import Flask, render_template, request, send_file
import os
import sqlite3
import uuid
import pandas as pd
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DATABASE = os.path.join(BASE_DIR, "datadoctor.db")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


# DATABASE CONNECTION
def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLE
def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS datasets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            total_rows INTEGER,
            total_columns INTEGER,
            missing_values INTEGER,
            duplicate_rows INTEGER,
            uploaded_at TEXT
        )
    """)

    conn.commit()
    conn.close()


init_db()


# DASHBOARD
@app.route("/")
def home():

    conn = get_db_connection()

    recent_uploads = conn.execute("""
        SELECT * FROM datasets
        ORDER BY id DESC
        LIMIT 5
    """).fetchall()

    conn.close()

    return render_template(
        "index.html",
        recent_uploads=recent_uploads
    )


# UPLOAD AND ANALYZE DATASET
@app.route("/upload", methods=["POST"])
def upload():

    file = request.files.get("dataset")

    if not file or file.filename == "":
        return "Please select a CSV file."

    if not file.filename.lower().endswith(".csv"):
        return "Only CSV files are allowed."

    original_name = secure_filename(file.filename)

    if not original_name:
        return "Invalid file name."

    unique_name = str(uuid.uuid4()) + ".csv"
    filepath = os.path.join(UPLOAD_FOLDER, unique_name)

    file.save(filepath)

    try:
        df = pd.read_csv(filepath)

        rows = len(df)
        columns = len(df.columns)
        missing = int(df.isnull().sum().sum())
        duplicates = int(df.duplicated().sum())

        recommendations = []

        if missing > 0:
            recommendations.append(
                "Missing values found. Fill or remove empty cells."
            )

        if duplicates > 0:
            recommendations.append(
                "Duplicate rows found. Remove duplicate records."
            )

        if len(df.select_dtypes(include="object").columns) > 0:
            recommendations.append(
                "Check text columns for spelling and formatting issues."
            )

        if not recommendations:
            recommendations.append(
                "No major data quality issues detected."
            )

        preview = df.head(5).to_html(
            index=False,
            classes="table",
            border=0
        )

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO datasets
            (filename, stored_filename, total_rows,
             total_columns, missing_values, duplicate_rows, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            original_name,
            unique_name,
            rows,
            columns,
            missing,
            duplicates,
            datetime.now().strftime("%d-%m-%Y %I:%M %p")
        ))

        conn.commit()
        conn.close()

        return render_template(
            "report.html",
            rows=rows,
            columns=columns,
            missing=missing,
            duplicates=duplicates,
            preview=preview,
            recommendations=recommendations,
            filename=original_name
        )

    except Exception:
        if os.path.exists(filepath):
            os.remove(filepath)

        return "Unable to read CSV file. Please check your dataset."


# CLEAN AND DOWNLOAD
@app.route("/clean", methods=["POST"])
def clean():

    conn = get_db_connection()

    dataset = conn.execute("""
        SELECT * FROM datasets
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    conn.close()

    if dataset is None:
        return "Please upload a dataset first."

    filepath = os.path.join(
        UPLOAD_FOLDER,
        dataset["stored_filename"]
    )

    if not os.path.exists(filepath):
        return "Dataset file not found."

    try:
        df = pd.read_csv(filepath)

        df = df.dropna()
        df = df.drop_duplicates()

        cleaned_path = os.path.join(
            UPLOAD_FOLDER,
            "cleaned_dataset.csv"
        )

        df.to_csv(cleaned_path, index=False)

        return send_file(
            cleaned_path,
            as_attachment=True
        )

    except Exception:
        return "Unable to clean the dataset."


if __name__ == "__main__":
    app.run(debug=True)
