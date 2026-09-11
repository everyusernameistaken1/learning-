"""Build an outbound target list from Oregon public records.

Two sources:

  ccb   Pull the Construction Contractors Board "CCB Active Licenses" dataset
        live from Oregon's open data portal (Socrata dataset g77e-6bhs) and
        filter it down to owner-operated contractors old enough to have an
        owner near retirement.

  csv   Normalize any CSV you already have -- an Oregon Secretary of State
        bulk export, an ODA or ODOT registry, a purchased list -- into the
        same shape, so everything downstream works the same way.

Output is one CSV with a stable schema (see FIELDS) plus empty enrichment
columns for the parts a person or a data vendor has to fill in.

Stdlib only. Run it anywhere Python 3.9+ is installed.

    python build_targets.py ccb --counties Multnomah,Washington,Clackamas \
        --min-years 15 --out data/targets_contractors.csv

    python build_targets.py csv --in sos_export.csv \
        --map company=ENTITY_NAME,city=CITY,registry_id=REGISTRY_NUMBER \
        --out data/targets_sos.csv
"""

import argparse
import csv
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime

SOCRATA_HOST = "data.oregon.gov"
CCB_DATASET = "g77e-6bhs"  # State of Oregon - CCB Active Licenses
PAGE_SIZE = 10000

# The columns every downstream tool expects. Enrichment columns are written
# empty; cadence.py will not dial a row with no phone number.
FIELDS = [
    "target_id",
    "company",
    "dba",
    "industry",
    "address",
    "city",
    "county",
    "state",
    "zip",
    "phone",
    "years_in_business",
    "first_licensed",
    "source",
    "source_id",
    # enrichment -- filled by you, a VA, or a data vendor
    "owner_name",
    "owner_title",
    "direct_dial",
    "email",
    "linkedin_url",
    "employees",
    "revenue_estimate",
    "notes",
]

# Logical field -> candidate source column names, tried in order. Anything not
# matched exactly falls back to a substring search, because Socrata column
# names drift between dataset revisions and guessing them blind is how these
# scripts rot.
CCB_FIELD_CANDIDATES = {
    "company": ["businessname", "business_name", "name", "legalname", "legal_name"],
    "dba": ["dba", "doingbusinessas", "doing_business_as", "tradename"],
    "industry": ["licensetype", "license_type", "endorsement", "entitytype"],
    "address": ["address", "addressline1", "mailingaddress", "businessaddress", "address1"],
    "city": ["city", "mailingcity", "businesscity"],
    "county": ["county", "mailingcounty"],
    "state": ["state", "mailingstate"],
    "zip": ["zip", "zipcode", "zip_code", "postalcode", "mailingzip"],
    "phone": ["phone", "phonenumber", "phone_number", "businessphone", "telephone"],
    "first_licensed": [
        "firstissuedate", "first_issue_date", "originalissuedate",
        "licenseissuedate", "issuedate", "effectivedate", "licensedate",
    ],
    "source_id": ["licensenumber", "license_number", "ccbnumber", "licenseno", "ccb"],
    "status": ["status", "licensestatus", "license_status"],
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def resolve_columns(sample_row):
    """Map logical field names onto whatever this dataset actually calls them."""
    index = {norm(k): k for k in sample_row}
    resolved = {}
    for logical, candidates in CCB_FIELD_CANDIDATES.items():
        hit = None
        for cand in candidates:
            if norm(cand) in index:
                hit = index[norm(cand)]
                break
        if hit is None:  # substring fallback
            for cand in candidates:
                c = norm(cand)
                for key_norm, original in index.items():
                    if c and (c in key_norm or key_norm in c):
                        hit = original
                        break
                if hit:
                    break
        if hit:
            resolved[logical] = hit
    return resolved


def socrata_get(dataset, limit, offset, host=SOCRATA_HOST):
    params = {"$limit": limit, "$offset": offset}
    url = "https://%s/resource/%s.json?%s" % (host, dataset, urllib.parse.urlencode(params))
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    token = os.environ.get("SOCRATA_APP_TOKEN")
    if token:
        # Optional. Without a token you are rate limited but not blocked.
        req.add_header("X-App-Token", token)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_date(value):
    if not value:
        return None
    value = str(value).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
                "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value[:26], fmt).date()
        except ValueError:
            continue
    return None


def years_since(d):
    if not d:
        return None
    today = date.today()
    return today.year - d.year - ((today.month, today.day) < (d.month, d.day))


def clean_phone(value):
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return ""
    return "(%s) %s-%s" % (digits[:3], digits[3:6], digits[6:])


def make_target_id(source, source_id, company):
    key = "%s:%s" % (source, source_id or norm(company))
    return re.sub(r"[^A-Za-z0-9:_-]", "", key)[:64]


def blank_row():
    return {f: "" for f in FIELDS}


def pull_ccb(args):
    """Stream the CCB dataset, filter, and return normalized rows."""
    rows = []
    offset = 0
    cols = None
    counties = [c.strip().lower() for c in args.counties.split(",")] if args.counties else []
    cities = [c.strip().lower() for c in args.cities.split(",")] if args.cities else []
    kinds = [k.strip().lower() for k in args.license_types.split(",")] if args.license_types else []
    seen = set()

    while True:
        try:
            page = socrata_get(args.dataset, PAGE_SIZE, offset, host=args.host)
        except Exception as exc:  # network, rate limit, dataset moved
            sys.stderr.write(
                "\nCCB pull failed at offset %d: %s\n"
                "If the portal is unreachable, download the dataset manually from\n"
                "https://data.oregon.gov/business/CCB-Active-Licenses/%s and rerun with:\n"
                "  python build_targets.py csv --in <file>.csv --map company=<col>,...\n"
                % (offset, exc, args.dataset)
            )
            if not rows:
                sys.exit(1)
            break

        if not page:
            break
        if cols is None:
            cols = resolve_columns(page[0])
            missing = [k for k in ("company", "first_licensed") if k not in cols]
            if missing:
                sys.stderr.write(
                    "Could not locate columns %s in the dataset. Available: %s\n"
                    % (missing, ", ".join(sorted(page[0].keys())))
                )
                sys.exit(1)
            sys.stderr.write("Resolved columns: %s\n" % json.dumps(cols, indent=2))

        for rec in page:
            get = lambda f: str(rec.get(cols[f], "")).strip() if f in cols else ""

            if "status" in cols and args.active_only:
                if get("status") and "active" not in get("status").lower():
                    continue

            city = get("city")
            county = get("county")
            if counties and county.lower() not in counties:
                continue
            if cities and city.lower() not in cities:
                continue
            if kinds and not any(k in get("industry").lower() for k in kinds):
                continue

            first = parse_date(get("first_licensed"))
            yrs = years_since(first)
            if args.min_years and (yrs is None or yrs < args.min_years):
                continue
            if args.max_years and yrs is not None and yrs > args.max_years:
                continue

            company = get("company")
            if not company:
                continue
            source_id = get("source_id")
            tid = make_target_id("ccb", source_id, company)
            if tid in seen:
                continue
            seen.add(tid)

            row = blank_row()
            row.update({
                "target_id": tid,
                "company": company,
                "dba": get("dba"),
                "industry": get("industry") or "Construction contractor",
                "address": get("address"),
                "city": city,
                "county": county,
                "state": get("state") or "OR",
                "zip": get("zip"),
                "phone": clean_phone(get("phone")),
                "years_in_business": yrs if yrs is not None else "",
                "first_licensed": first.isoformat() if first else "",
                "source": "OR CCB Active Licenses",
                "source_id": source_id,
            })
            rows.append(row)

        offset += PAGE_SIZE
        sys.stderr.write("  %d scanned, %d kept\r" % (offset, len(rows)))
        if args.limit and len(rows) >= args.limit:
            rows = rows[: args.limit]
            break

    sys.stderr.write("\n")
    return rows


def pull_csv(args):
    """Normalize an arbitrary CSV using an explicit column map."""
    mapping = {}
    for pair in (args.map or "").split(","):
        pair = pair.strip()
        if not pair:
            continue
        if "=" not in pair:
            sys.exit("--map entries must look like logical=SourceColumn (got %r)" % pair)
        logical, source_col = pair.split("=", 1)
        logical = logical.strip()
        if logical not in FIELDS and logical != "first_licensed":
            sys.exit("Unknown logical field %r. Valid: %s" % (logical, ", ".join(FIELDS)))
        mapping[logical] = source_col.strip()

    if "company" not in mapping:
        sys.exit("--map must include company=<SourceColumn>")

    rows = []
    seen = set()
    with open(args.infile, newline="", encoding="utf-8-sig") as fh:
        for rec in csv.DictReader(fh):
            company = (rec.get(mapping["company"]) or "").strip()
            if not company:
                continue
            row = blank_row()
            for logical, source_col in mapping.items():
                row[logical] = (rec.get(source_col) or "").strip()
            row["phone"] = clean_phone(row.get("phone"))
            first = parse_date(row.get("first_licensed"))
            yrs = years_since(first)
            if args.min_years and (yrs is None or yrs < args.min_years):
                continue
            row["years_in_business"] = yrs if yrs is not None else row.get("years_in_business", "")
            row["first_licensed"] = first.isoformat() if first else ""
            row["state"] = row.get("state") or "OR"
            row["source"] = args.source_label or os.path.basename(args.infile)
            row["target_id"] = make_target_id(norm(row["source"]), row.get("source_id"), company)
            if row["target_id"] in seen:
                continue
            seen.add(row["target_id"])
            rows.append(row)
            if args.limit and len(rows) >= args.limit:
                break
    return rows


def write_rows(rows, out_path):
    directory = os.path.dirname(os.path.abspath(out_path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({f: row.get(f, "") for f in FIELDS})


def summarize(rows):
    with_phone = sum(1 for r in rows if r.get("phone"))
    yrs = [int(r["years_in_business"]) for r in rows if str(r.get("years_in_business")).isdigit()]
    print("targets:        %d" % len(rows))
    print("with a phone:   %d (%.0f%%)" % (with_phone, 100.0 * with_phone / len(rows) if rows else 0))
    if yrs:
        print("years in biz:   median %d, oldest %d" % (sorted(yrs)[len(yrs) // 2], max(yrs)))
    counties = {}
    for r in rows:
        counties[r.get("county") or r.get("city") or "?"] = counties.get(r.get("county") or r.get("city") or "?", 0) + 1
    top = sorted(counties.items(), key=lambda kv: -kv[1])[:8]
    print("top geographies: %s" % ", ".join("%s (%d)" % (k, v) for k, v in top))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("ccb", help="pull Oregon CCB active licenses")
    c.add_argument("--counties", default="", help="comma separated, e.g. Multnomah,Washington")
    c.add_argument("--cities", default="")
    c.add_argument("--license-types", default="", help="substring match, e.g. 'general contractor'")
    c.add_argument("--min-years", type=int, default=15, help="years since first licensed (owner-age proxy)")
    c.add_argument("--max-years", type=int, default=0)
    c.add_argument("--active-only", action="store_true", default=True)
    c.add_argument("--dataset", default=CCB_DATASET)
    c.add_argument("--host", default=SOCRATA_HOST)
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--out", default="data/targets_ccb.csv")

    v = sub.add_parser("csv", help="normalize an existing CSV (SOS, ODA, ODOT, purchased list)")
    v.add_argument("--in", dest="infile", required=True)
    v.add_argument("--map", required=True, help="logical=SourceColumn,logical=SourceColumn,...")
    v.add_argument("--source-label", default="")
    v.add_argument("--min-years", type=int, default=0)
    v.add_argument("--limit", type=int, default=0)
    v.add_argument("--out", default="data/targets.csv")

    args = p.parse_args()
    rows = pull_ccb(args) if args.cmd == "ccb" else pull_csv(args)
    write_rows(rows, args.out)
    print("wrote %s" % args.out)
    summarize(rows)


if __name__ == "__main__":
    main()
