"""
Business-for-Sale Teaser Generator — Flask Web App
Install:  pip install flask
Run:      python app.py
Open:     http://localhost:5000
"""

from flask import Flask, render_template, request, jsonify
from datetime import date

app = Flask(__name__)


def fmt_currency(value):
    try:
        num = float(value.replace(",", "").replace("$", ""))
        return f"${num:,.0f}"
    except (ValueError, AttributeError):
        return value or "\u2014"


def calc_multiple(price_str, metric_str):
    try:
        price = float(price_str.replace(",", "").replace("$", ""))
        metric = float(metric_str.replace(",", "").replace("$", ""))
        if metric == 0:
            return "\u2014"
        return f"{price / metric:.1f}x"
    except (ValueError, AttributeError, ZeroDivisionError):
        return "\u2014"


def calc_margin(revenue_str, ebitda_str):
    try:
        rev = float(revenue_str.replace(",", "").replace("$", ""))
        ebitda = float(ebitda_str.replace(",", "").replace("$", ""))
        if rev == 0:
            return "\u2014"
        return f"{(ebitda / rev) * 100:.1f}%"
    except (ValueError, AttributeError, ZeroDivisionError):
        return "\u2014"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json()

    name = data.get("name", "").strip() or "Business Name"
    industry = data.get("industry", "").strip() or "\u2014"
    location = data.get("location", "").strip() or "\u2014"
    revenue_raw = data.get("revenue", "").strip()
    ebitda_raw = data.get("ebitda", "").strip()
    asking_raw = data.get("askingPrice", "").strip()
    description = data.get("description", "").strip() or "No description provided."

    context = {
        "name": name,
        "industry": industry,
        "location": location,
        "description": description,
        "revenue": fmt_currency(revenue_raw),
        "ebitda": fmt_currency(ebitda_raw),
        "asking_price": fmt_currency(asking_raw),
        "rev_multiple": calc_multiple(asking_raw, revenue_raw),
        "ebitda_multiple": calc_multiple(asking_raw, ebitda_raw),
        "margin": calc_margin(revenue_raw, ebitda_raw),
        "date": date.today().strftime("%B %d, %Y"),
    }

    html = render_template("teaser.html", **context)
    return jsonify({"html": html})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
