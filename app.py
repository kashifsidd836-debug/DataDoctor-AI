
from flask import Flask, render_template_string

app = Flask(__name__)

@app.route("/")
def home():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>DataDoctor AI</title>
        <style>
            body {
                font-family: Arial;
                background: #f4f6fb;
                text-align: center;
                padding: 80px;
            }
            .container {
                background: white;
                padding: 40px;
                border-radius: 12px;
                max-width: 600px;
                margin: auto;
            }
            h1 { color: #2563eb; }
            p { color: #555; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>DataDoctor AI</h1>
            <h2>Smart Data Cleaning and Analysis</h2>
            <p>Welcome to our AI-based data analysis platform.</p>
            <p>Our application will help users identify
            missing values, duplicate records and data issues.</p>
            <p>Website development is in progress!</p>
        </div>
    </body>
    </html>
    """)

if __name__ == "__main__":
    app.run(debug=True)
