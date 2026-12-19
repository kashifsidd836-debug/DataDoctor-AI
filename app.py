
from flask import Flask, render_template, request, send_file, redirect, url_for, session, flash
import os
import sqlite3
import uuid
import pandas as pd
from datetime import datetime
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "datadoctor-development-key-change-before-deployment"
)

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


# CREATE AND UPDATE DATABASE TABLES
def init_db():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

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

    # Add user_id to an existing datasets table
    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(datasets)").fetchall()
    ]

    if "user_id" not in columns:
        conn.execute("ALTER TABLE datasets ADD COLUMN user_id INTEGER")

    conn.commit()
    conn.close()


init_db()


# LOGIN REQUIRED
def login_required(view):
    from functools import wraps

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


# SIGNUP
@app.route("/signup", methods=["GET", "POST"])
def signup():

    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("signup"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return redirect(url_for("signup"))

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (name, email, hashed_password))

            conn.commit()

            flash("Account created successfully. Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.", "error")
            return redirect(url_for("signup"))

        finally:
            conn.close()

    return render_template("signup.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()

        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()
    return redirect(url_for("login"))


# DASHBOARD
@app.route("/")
@login_required
def home():

    conn = get_db_connection()

    recent_uploads = conn.execute("""
        SELECT * FROM datasets
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "index.html",
        recent_uploads=recent_uploads
    )


# UPLOAD AND ANALYZE DATASET
@app.route("/upload", methods=["POST"])
@login_required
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
             total_columns, missing_values, duplicate_rows,
             uploaded_at, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            original_name,
            unique_name,
            rows,
            columns,
            missing,
            duplicates,
            datetime.now().strftime("%d-%m-%Y %I:%M %p"),
            session["user_id"]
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
@login_required
def clean():

    conn = get_db_connection()

    dataset = conn.execute("""
        SELECT * FROM datasets
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (session["user_id"],)).fetchone()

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
            "cleaned_" + dataset["stored_filename"]
        )

        df.to_csv(cleaned_path, index=False)

        return send_file(
            cleaned_path,
            as_attachment=True,
            download_name="cleaned_dataset.csv"
        )

    except Exception:
        return "Unable to clean the dataset."


if __name__ == "__main__":
    app.run(debug=True)
