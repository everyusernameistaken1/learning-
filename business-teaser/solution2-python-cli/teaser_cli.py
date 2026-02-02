"""
Business-for-Sale Teaser Generator — CLI Version
Run:  python teaser_cli.py
No external dependencies required (Python 3.6+).
Prompts for business details, outputs a professional HTML teaser file.
"""

import os
import sys
from datetime import date


def prompt(label, example=""):
    hint = f" (e.g. {example})" if example else ""
    return input(f"  {label}{hint}: ").strip()


def fmt_currency(value):
    """Format a numeric string as $X,XXX,XXX."""
    try:
        num = float(value.replace(",", "").replace("$", ""))
        return f"${num:,.0f}"
    except (ValueError, AttributeError):
        return value or "—"


def calc_multiple(price_str, metric_str):
    try:
        price = float(price_str.replace(",", "").replace("$", ""))
        metric = float(metric_str.replace(",", "").replace("$", ""))
        if metric == 0:
            return "—"
        return f"{price / metric:.1f}x"
    except (ValueError, AttributeError, ZeroDivisionError):
        return "—"


def calc_margin(revenue_str, ebitda_str):
    try:
        rev = float(revenue_str.replace(",", "").replace("$", ""))
        ebitda = float(ebitda_str.replace(",", "").replace("$", ""))
        if rev == 0:
            return "—"
        return f"{(ebitda / rev) * 100:.1f}%"
    except (ValueError, AttributeError, ZeroDivisionError):
        return "—"


def escape_html(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


TEASER_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{name} — Confidential Teaser</title>
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: 'Inter', 'Segoe UI', system-ui, sans-serif; color: #1e293b; background: #fff; }}
    .teaser {{ max-width: 720px; margin: 0 auto; padding: 2.5rem 2rem; }}

    .header {{ border-bottom: 3px solid #1e3a5f; padding-bottom: 1.25rem; margin-bottom: 1.75rem; }}
    .confidential {{
        display: inline-block; background: #1e3a5f; color: #fff;
        font-size: 0.65rem; font-weight: 700; letter-spacing: 0.12em;
        text-transform: uppercase; padding: 0.25rem 0.6rem; border-radius: 3px;
        margin-bottom: 0.75rem;
    }}
    .header h1 {{ font-size: 1.6rem; font-weight: 700; color: #1e3a5f; line-height: 1.2; }}
    .header .subtitle {{ font-size: 0.9rem; color: #64748b; margin-top: 0.3rem; }}

    .overview {{ font-size: 0.95rem; line-height: 1.7; color: #334155; margin-bottom: 1.75rem; }}

    .kpi-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 1.75rem; }}
    .kpi {{
        background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px;
        padding: 1rem; text-align: center;
    }}
    .kpi .label {{
        font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em;
        color: #64748b; font-weight: 600; margin-bottom: 0.35rem;
    }}
    .kpi .value {{ font-size: 1.15rem; font-weight: 700; color: #1e3a5f; }}

    .section-title {{
        font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.08em;
        font-weight: 700; color: #1e3a5f; border-bottom: 1px solid #e2e8f0;
        padding-bottom: 0.4rem; margin-bottom: 0.75rem; margin-top: 1.5rem;
    }}
    .detail-table {{ width: 100%; font-size: 0.88rem; border-collapse: collapse; }}
    .detail-table td {{ padding: 0.5rem 0; }}
    .detail-table td:first-child {{ color: #64748b; width: 45%; }}
    .detail-table td:last-child {{ font-weight: 600; text-align: right; }}
    .detail-table tr + tr td {{ border-top: 1px solid #f1f5f9; }}

    .footer {{
        margin-top: 2rem; padding-top: 1rem; border-top: 1px solid #e2e8f0;
        font-size: 0.75rem; color: #94a3b8; text-align: center; line-height: 1.6;
    }}
    @media print {{
        body {{ background: #fff; }}
        .teaser {{ padding: 0; }}
    }}
</style>
</head>
<body>
<div class="teaser">
    <div class="header">
        <div class="confidential">Confidential Investment Memorandum</div>
        <h1>{name}</h1>
        <div class="subtitle">{industry} &bull; {location}</div>
    </div>

    <div class="overview">{description}</div>

    <div class="kpi-grid">
        <div class="kpi"><div class="label">Revenue</div><div class="value">{revenue}</div></div>
        <div class="kpi"><div class="label">EBITDA</div><div class="value">{ebitda}</div></div>
        <div class="kpi"><div class="label">Asking Price</div><div class="value">{asking_price}</div></div>
    </div>

    <div class="section-title">Valuation Metrics</div>
    <table class="detail-table">
        <tr><td>Revenue Multiple</td><td>{rev_multiple}</td></tr>
        <tr><td>EBITDA Multiple</td><td>{ebitda_multiple}</td></tr>
        <tr><td>EBITDA Margin</td><td>{margin}</td></tr>
    </table>

    <div class="section-title">Quick Facts</div>
    <table class="detail-table">
        <tr><td>Business Name</td><td>{name}</td></tr>
        <tr><td>Industry</td><td>{industry}</td></tr>
        <tr><td>Location</td><td>{location}</td></tr>
    </table>

    <div class="footer">
        This document is confidential and intended solely for the use of the intended recipient.<br>
        Prepared on {date}.
    </div>
</div>
</body>
</html>"""


def main():
    print("\n=== Business-for-Sale Teaser Generator (CLI) ===\n")

    name = prompt("Business Name", "Acme Manufacturing Co.")
    industry = prompt("Industry", "SaaS / Manufacturing")
    location = prompt("Location", "Austin, TX")
    revenue_raw = prompt("Annual Revenue", "2500000")
    ebitda_raw = prompt("EBITDA", "750000")
    asking_raw = prompt("Asking Price", "3000000")
    description = prompt("Brief Description")

    if not name:
        print("Error: Business name is required.")
        sys.exit(1)

    html = TEASER_TEMPLATE.format(
        name=escape_html(name),
        industry=escape_html(industry or "—"),
        location=escape_html(location or "—"),
        description=escape_html(description or "No description provided."),
        revenue=fmt_currency(revenue_raw),
        ebitda=fmt_currency(ebitda_raw),
        asking_price=fmt_currency(asking_raw),
        rev_multiple=calc_multiple(asking_raw, revenue_raw),
        ebitda_multiple=calc_multiple(asking_raw, ebitda_raw),
        margin=calc_margin(revenue_raw, ebitda_raw),
        date=date.today().strftime("%B %d, %Y"),
    )

    slug = name.lower()
    for ch in " /\\:*?\"<>|":
        slug = slug.replace(ch, "-")
    filename = f"{slug}-teaser.html"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    full_path = os.path.abspath(filename)
    print(f"\n  Teaser saved to: {full_path}")
    print(f"  Open it in your browser or print to PDF.\n")


if __name__ == "__main__":
    main()
