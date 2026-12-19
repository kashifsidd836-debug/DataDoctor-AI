
from flask import Flask, render_template, request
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

    filepath = os.path.join(app.config["UPLOAD_FOLDER"], "dataset.csv")
    file.save(filepath)

    try:
        df = pd.read_csv(filepath)

        rows = len(df)
        columns = len(df.columns)
        missing = int(df.isnull().sum().sum())
        duplicates = int(df.duplicated().sum())

        preview = df.head(5).to_html(
            classes="table",
            index=False,
            border=0
        )

        return render_template(
            "report.html",
            rows=rows,
            columns=columns,
            missing=missing,
            duplicates=duplicates,
            preview=preview
        )

    except Exception:
        return "Unable to read CSV file. Please check your dataset."

if __name__ == "__main__":
    app.run(debug=True)
