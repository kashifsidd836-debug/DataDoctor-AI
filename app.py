
from flask import Flask, render_template, request, send_file
import os
import pandas as pd

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():

    file = request.files.get("dataset")

    if not file or file.filename == "":
        return "Please select a CSV file."

    if not file.filename.lower().endswith(".csv"):
        return "Only CSV files are allowed."

    filepath = os.path.join(UPLOAD_FOLDER, "dataset.csv")
    file.save(filepath)

    try:
        df = pd.read_csv(filepath)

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

        chart_labels = ["Rows", "Columns", "Missing", "Duplicates"]

        chart_values = [
            len(df),
            len(df.columns),
            missing,
            duplicates
        ]

        return render_template(
            "report.html",
            rows=len(df),
            columns=len(df.columns),
            missing=missing,
            duplicates=duplicates,
            preview=preview,
            recommendations=recommendations,
            chart_labels=chart_labels,
            chart_values=chart_values
        )

    except Exception:
        return "Unable to read CSV file. Please check your dataset."


@app.route("/clean", methods=["POST"])
def clean():

    filepath = os.path.join(UPLOAD_FOLDER, "dataset.csv")

    if not os.path.exists(filepath):
        return "Please upload a dataset first."

    try:
        df = pd.read_csv(filepath)

        df = df.dropna()
        df = df.drop_duplicates()

        cleaned_path = os.path.join(
            UPLOAD_FOLDER,
            "cleaned_dataset.csv"
        )

        df.to_csv(cleaned_path, index=False)

        return send_file(cleaned_path, as_attachment=True)

    except Exception:
        return "Unable to clean the dataset."


if __name__ == "__main__":
    app.run(debug=True)
