"""Run a seven-touch, two-week outbound cadence as one person.

State lives in plain CSVs under data/ so it opens in Excel, imports into Attio
or any other CRM, and survives you changing your mind about tooling.

    python cadence.py init
    python cadence.py plan --targets data/targets_ccb.csv --campaign pdx-hvac \
        --hook buyer_in_hand --buyer-ref IBA-2291 --new-per-day 12
    python cadence.py today
    python cadence.py log --target ccb:214455 --touch 1 --outcome reached
    python cadence.py disposition --target ccb:214455 --status later --note "kid may take over"
    python cadence.py recycle --out data/recycled.csv
    python cadence.py stats

The cadence is the easy part. The disposition is the asset: every "not now"
gets a dated revisit, and recycle turns last year's no into this year's list.
"""

import argparse
import csv
import os
import re
import sys
import textwrap
from datetime import date, datetime, timedelta

DATA = os.environ.get("SOURCING_DATA", "data")
TEMPLATES = os.environ.get("SOURCING_TEMPLATES", "templates")

# touch_no -> (business-day offset, channel, template file stem)
CADENCE = [
    (1, 0, "call", "01_call"),
    (2, 1, "email", "02_email"),
    (3, 3, "call", "03_call"),
    (4, 5, "linkedin", "04_linkedin"),
    (5, 7, "call", "05_call"),
    (6, 8, "email", "06_email"),
    (7, 10, "call", "07_call"),
]

CHANNEL_REQUIRES = {"call": "phone_any", "email": "email", "linkedin": "linkedin_url"}

DISPOSITIONS = {
    # status -> default months until the target comes back around
    "yes": 0,        # hand to the advisory side now
    "later": 12,     # the compounding bucket
    "no": 24,        # a soft no is not a permanent no
    "dnc": None,     # never again, and suppressed from every future campaign
    "bad_data": 0,   # wrong number / out of business
}

TOUCH_FIELDS = ["touch_id", "campaign_id", "target_id", "touch_no", "channel",
                "template", "scheduled_date", "status", "completed_date", "outcome", "note"]
CAMPAIGN_FIELDS = ["campaign_id", "hook", "buyer_ref", "created", "new_per_day", "targets_file"]
DISPO_FIELDS = ["target_id", "campaign_id", "status", "revisit_date", "recorded_date", "note"]
BUYER_FIELDS = ["buyer_ref", "source", "criteria", "industries", "geography",
                "size_range", "verified_date", "notes"]


# ---------------------------------------------------------------- plumbing

def path(name):
    return os.path.join(DATA, name)


def read_csv(name, fields=None):
    p = path(name) if not os.path.sep in name else name
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def write_csv(name, fields, rows):
    p = path(name) if not os.path.sep in name else name
    directory = os.path.dirname(os.path.abspath(p))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({f: r.get(f, "") for f in fields})


def append_csv(name, fields, row):
    rows = read_csv(name, fields)
    rows.append(row)
    write_csv(name, fields, rows)


def parse_day(s):
    if not s:
        return None
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def add_business_days(start, n):
    d = start
    added = 0
    while added < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d


def next_business_day(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def months_out(d, months):
    year = d.year + (d.month - 1 + months) // 12
    month = (d.month - 1 + months) % 12 + 1
    day = min(d.day, [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28,
                      31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


# ---------------------------------------------------------------- templates

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def render(text, ctx):
    """Substitute {placeholders}. Anything missing is shouted, not silently blank --
    a script that reads '<<owner_name?>>' on screen is one you fix before dialing."""
    def sub(m):
        key = m.group(1)
        val = str(ctx.get(key, "")).strip()
        return val if val else "<<%s?>>" % key
    return PLACEHOLDER.sub(sub, text)


LIST_MARKER = re.compile(r"^\s*(?:[-*>]|\d+[.)])\s")


def reflow(text, width=76):
    """Re-wrap the rendered script.

    Templates are hand-wrapped, but substituting a long buyer criteria blows
    past the margin. Reflow runs of lines that share an indent and aren't list
    items, so prose comes out clean and structure survives.
    """
    out = []
    block = []
    block_indent = None

    def flush():
        if not block:
            return
        joined = " ".join(l.strip() for l in block)
        for chunk in textwrap.wrap(joined, width=max(20, width - len(block_indent))) or [""]:
            out.append(block_indent + chunk)
        del block[:]

    for line in text.rstrip().splitlines():
        indent = line[: len(line) - len(line.lstrip())]
        if not line.strip() or LIST_MARKER.match(line):
            flush()
            block_indent = None
            out.append(line.rstrip())
            continue
        if block_indent is None or indent == block_indent:
            block_indent = indent
            block.append(line)
        else:
            flush()
            block_indent = indent
            block.append(line)
    flush()
    return out


def load_template(hook, stem):
    p = os.path.join(TEMPLATES, hook, stem + ".txt")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def hooks_available():
    if not os.path.isdir(TEMPLATES):
        return []
    return sorted(d for d in os.listdir(TEMPLATES) if os.path.isdir(os.path.join(TEMPLATES, d)))


# ---------------------------------------------------------------- commands

def cmd_init(args):
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(path("buyers.csv")):
        write_csv("buyers.csv", BUYER_FIELDS, [{
            "buyer_ref": "IBA-EXAMPLE",
            "source": "IBA buyer registry",
            "criteria": "a mechanical or HVAC contractor in the Portland metro doing $1.5M to $4M",
            "industries": "HVAC; plumbing; mechanical",
            "geography": "Multnomah, Washington, Clackamas",
            "size_range": "$1.5M-$4M revenue",
            "verified_date": date.today().isoformat(),
            "notes": "REPLACE ME. Only real, currently-active registry buyers belong here. Write criteria as a noun phrase -- the scripts read 'a buyer looking for {criteria}'.",
        }])
    for name, fields in (("campaigns.csv", CAMPAIGN_FIELDS),
                         ("touches.csv", TOUCH_FIELDS),
                         ("dispositions.csv", DISPO_FIELDS)):
        if not os.path.exists(path(name)):
            write_csv(name, fields, [])
    print("initialized %s/ (buyers.csv, campaigns.csv, touches.csv, dispositions.csv)" % DATA)


def verify_buyer(buyer_ref, max_age_days):
    """The guarantee behind the hook. No verified buyer, no buyer-in-hand script."""
    buyers = {b["buyer_ref"]: b for b in read_csv("buyers.csv", BUYER_FIELDS)}
    b = buyers.get(buyer_ref)
    if not b:
        sys.exit("No buyer %r in %s. The buyer-in-hand hook requires a real registry buyer."
                 % (buyer_ref, path("buyers.csv")))
    if not b.get("criteria"):
        sys.exit("Buyer %s has no stated criteria. You cannot describe what they are looking for." % buyer_ref)
    verified = parse_day(b.get("verified_date"))
    if not verified:
        sys.exit("Buyer %s has no verified_date. Confirm they are still active before you use them." % buyer_ref)
    age = (date.today() - verified).days
    if age > max_age_days:
        sys.exit("Buyer %s was last verified %d days ago (limit %d). Re-confirm the search is live, "
                 "then update verified_date." % (buyer_ref, age, max_age_days))
    return b


def cmd_plan(args):
    hook = args.hook
    if hook not in hooks_available():
        sys.exit("Unknown hook %r. Available: %s" % (hook, ", ".join(hooks_available()) or "(none)"))

    buyer = None
    if hook == "buyer_in_hand":
        buyer = verify_buyer(args.buyer_ref, args.buyer_max_age_days)
    elif args.buyer_ref:
        sys.exit("--buyer-ref only applies to the buyer_in_hand hook.")

    targets = read_csv(args.targets)
    if not targets:
        sys.exit("No rows in %s" % args.targets)

    suppressed = {d["target_id"] for d in read_csv("dispositions.csv", DISPO_FIELDS)
                  if d.get("status") in ("dnc", "bad_data")}
    open_dispo = {}
    for d in read_csv("dispositions.csv", DISPO_FIELDS):
        rv = parse_day(d.get("revisit_date"))
        if rv and rv > date.today():
            open_dispo[d["target_id"]] = rv

    existing = read_csv("touches.csv", TOUCH_FIELDS)
    already = {(t["campaign_id"], t["target_id"]) for t in existing}

    start = parse_day(args.start) or date.today()
    start = next_business_day(start)

    queued, skipped_suppressed, skipped_early, skipped_dupe, skipped_nochannel = [], 0, 0, 0, 0
    admitted_today, cohort_start = 0, start

    for t in targets:
        tid = t.get("target_id") or t.get("company")
        if not tid:
            continue
        if tid in suppressed:
            skipped_suppressed += 1
            continue
        if tid in open_dispo:
            skipped_early += 1
            continue
        if (args.campaign, tid) in already:
            skipped_dupe += 1
            continue
        has_phone = bool(t.get("direct_dial") or t.get("phone"))
        if not (has_phone or t.get("email") or t.get("linkedin_url")):
            skipped_nochannel += 1
            continue

        if admitted_today >= args.new_per_day:
            cohort_start = add_business_days(cohort_start, 1)
            admitted_today = 0
        admitted_today += 1

        for touch_no, offset, channel, stem in CADENCE:
            queued.append({
                "touch_id": "%s:%s:%d" % (args.campaign, tid, touch_no),
                "campaign_id": args.campaign,
                "target_id": tid,
                "touch_no": touch_no,
                "channel": channel,
                "template": "%s/%s" % (hook, stem),
                "scheduled_date": next_business_day(add_business_days(cohort_start, offset)).isoformat(),
                "status": "pending",
                "completed_date": "",
                "outcome": "",
                "note": "",
            })
        if args.limit and len({q["target_id"] for q in queued}) >= args.limit:
            break

    write_csv("touches.csv", TOUCH_FIELDS, existing + queued)

    campaigns = [c for c in read_csv("campaigns.csv", CAMPAIGN_FIELDS) if c["campaign_id"] != args.campaign]
    campaigns.append({
        "campaign_id": args.campaign,
        "hook": hook,
        "buyer_ref": args.buyer_ref or "",
        "created": date.today().isoformat(),
        "new_per_day": args.new_per_day,
        "targets_file": args.targets,
    })
    write_csv("campaigns.csv", CAMPAIGN_FIELDS, campaigns)

    contacts = len({q["target_id"] for q in queued})
    print("campaign %s / hook %s%s" % (args.campaign, hook, " / buyer %s" % args.buyer_ref if buyer else ""))
    if buyer:
        print("  promise you are making: %s" % buyer["criteria"])
    print("  %d contacts queued, %d touches, %d per day admitted" % (contacts, len(queued), args.new_per_day))
    print("  runs %s through %s" % (start.isoformat(),
          max((q["scheduled_date"] for q in queued), default=start.isoformat())))
    print("  skipped: %d suppressed (dnc/bad data), %d inside a revisit window, %d already in campaign, "
          "%d with no reachable channel" % (skipped_suppressed, skipped_early, skipped_dupe, skipped_nochannel))
    if contacts:
        print("  daily load at steady state: ~%d touches" % round(len(CADENCE) * args.new_per_day / 2.0))


def load_targets_index():
    index = {}
    for c in read_csv("campaigns.csv", CAMPAIGN_FIELDS):
        for t in read_csv(c.get("targets_file", "")):
            tid = t.get("target_id") or t.get("company")
            if tid:
                index.setdefault(tid, t)
    return index


def cmd_today(args):
    when = parse_day(args.date) or date.today()
    touches = read_csv("touches.csv", TOUCH_FIELDS)
    campaigns = {c["campaign_id"]: c for c in read_csv("campaigns.csv", CAMPAIGN_FIELDS)}
    targets = load_targets_index()
    buyers = {b["buyer_ref"]: b for b in read_csv("buyers.csv", BUYER_FIELDS)}

    due = [t for t in touches
           if t["status"] == "pending" and (parse_day(t["scheduled_date"]) or when) <= when]
    due.sort(key=lambda t: (t["channel"] != "call", t["scheduled_date"], t["target_id"]))

    if not due:
        print("Nothing due on %s." % when.isoformat())
        return

    overdue = sum(1 for t in due if (parse_day(t["scheduled_date"]) or when) < when)
    print("=" * 72)
    print("QUEUE FOR %s  --  %d due (%d carried over)" % (when.isoformat(), len(due), overdue))
    print("=" * 72)

    shown, needs_enrichment = {"call": 0, "email": 0, "linkedin": 0}, []
    caps = {"call": args.max_calls, "email": args.max_emails, "linkedin": args.max_linkedin}

    for t in due:
        tgt = targets.get(t["target_id"], {})
        camp = campaigns.get(t["campaign_id"], {})
        buyer = buyers.get(camp.get("buyer_ref", ""), {})
        phone = tgt.get("direct_dial") or tgt.get("phone")
        reachable = {"call": phone, "email": tgt.get("email"), "linkedin": tgt.get("linkedin_url")}[t["channel"]]
        if not reachable:
            needs_enrichment.append((t, tgt))
            continue
        if shown[t["channel"]] >= caps[t["channel"]]:
            continue
        shown[t["channel"]] += 1

        ctx = dict(tgt)
        ctx.update({
            "buyer_criteria": buyer.get("criteria", ""),
            "buyer_industries": buyer.get("industries", ""),
            "buyer_geography": buyer.get("geography", ""),
            "buyer_size": buyer.get("size_range", ""),
            "broker_name": os.environ.get("BROKER_NAME", ""),
            "broker_firm": os.environ.get("BROKER_FIRM", "IBA"),
            "broker_phone": os.environ.get("BROKER_PHONE", ""),
        })
        body = load_template(camp.get("hook", ""), t["template"].split("/")[-1])
        print("\n--- touch %s/%s  %s  %s" % (t["touch_no"], len(CADENCE), t["channel"].upper(), t["target_id"]))
        print("    %s -- %s, %s -- %s yrs -- %s" % (
            tgt.get("company", "?"), tgt.get("city", "?"), tgt.get("state", "OR"),
            tgt.get("years_in_business", "?"), reachable))
        if body:
            print()
            for line in reflow(render(body, ctx)):
                print(("    " + line).rstrip())
        print("    log: python cadence.py log --target %s --touch %s --outcome reached|voicemail|no_answer|sent"
              % (t["target_id"], t["touch_no"]))

    print("\n" + "-" * 72)
    print("shown: %d calls, %d emails, %d linkedin" % (shown["call"], shown["email"], shown["linkedin"]))
    if needs_enrichment:
        print("blocked on enrichment (%d): %s%s" % (
            len(needs_enrichment),
            ", ".join(t["target_id"] for t, _ in needs_enrichment[:10]),
            " ..." if len(needs_enrichment) > 10 else ""))
        print("  -> fill direct_dial / email / linkedin_url in the targets file, or disposition them bad_data")


def cmd_log(args):
    touches = read_csv("touches.csv", TOUCH_FIELDS)
    hits = [t for t in touches if t["target_id"] == args.target and str(t["touch_no"]) == str(args.touch)]
    if not hits:
        sys.exit("No touch %s for %s" % (args.touch, args.target))
    for t in hits:
        t["status"] = "done"
        t["completed_date"] = (parse_day(args.date) or date.today()).isoformat()
        t["outcome"] = args.outcome
        t["note"] = args.note or t.get("note", "")
    write_csv("touches.csv", TOUCH_FIELDS, touches)
    print("logged touch %s for %s: %s" % (args.touch, args.target, args.outcome))
    if args.outcome == "reached":
        print("  -> now disposition it: python cadence.py disposition --target %s --status yes|no|later|dnc"
              % args.target)


def cmd_disposition(args):
    if args.status not in DISPOSITIONS:
        sys.exit("status must be one of: %s" % ", ".join(DISPOSITIONS))
    months = args.revisit_months if args.revisit_months is not None else DISPOSITIONS[args.status]
    revisit = months_out(date.today(), months).isoformat() if months else ""

    touches = read_csv("touches.csv", TOUCH_FIELDS)
    campaign = args.campaign or ""
    canceled = 0
    for t in touches:
        if t["target_id"] == args.target and t["status"] == "pending":
            if campaign and t["campaign_id"] != campaign:
                continue
            t["status"] = "canceled"
            t["note"] = "dispositioned %s" % args.status
            canceled += 1
            campaign = campaign or t["campaign_id"]
    write_csv("touches.csv", TOUCH_FIELDS, touches)

    rows = [d for d in read_csv("dispositions.csv", DISPO_FIELDS)
            if not (d["target_id"] == args.target and d["campaign_id"] == campaign)]
    rows.append({
        "target_id": args.target,
        "campaign_id": campaign,
        "status": args.status,
        "revisit_date": revisit,
        "recorded_date": date.today().isoformat(),
        "note": args.note or "",
    })
    write_csv("dispositions.csv", DISPO_FIELDS, rows)
    print("%s -> %s%s; %d remaining touches canceled"
          % (args.target, args.status, " (revisit %s)" % revisit if revisit else "", canceled))
    if args.status == "yes":
        print("  -> hand to advisory: financials request, NDA, evaluation")


def cmd_recycle(args):
    when = parse_day(args.on) or date.today()
    dispositions = read_csv("dispositions.csv", DISPO_FIELDS)
    targets = load_targets_index()
    due = []
    for d in dispositions:
        rv = parse_day(d.get("revisit_date"))
        if not rv or rv > when:
            continue
        if d["status"] in ("dnc", "bad_data"):
            continue
        row = dict(targets.get(d["target_id"], {"target_id": d["target_id"]}))
        row["notes"] = ("%s | %s said %s on %s: %s" % (
            row.get("notes", ""), d["campaign_id"], d["status"], d["recorded_date"], d.get("note", ""))).strip(" |")
        due.append(row)

    if not due:
        print("Nothing to recycle as of %s." % when.isoformat())
        return
    fields = list(dict.fromkeys([k for r in due for k in r]))
    write_csv(args.out, fields, due)
    print("wrote %s -- %d contacts whose revisit date has landed" % (args.out, len(due)))
    print("these are warm: they already told you when to call back. Plan them as their own campaign.")


def cmd_stats(args):
    touches = read_csv("touches.csv", TOUCH_FIELDS)
    dispositions = read_csv("dispositions.csv", DISPO_FIELDS)
    since = parse_day(args.since)
    if args.campaign:
        touches = [t for t in touches if t["campaign_id"] == args.campaign]
        dispositions = [d for d in dispositions if d["campaign_id"] == args.campaign]

    done = [t for t in touches if t["status"] == "done"
            and (not since or (parse_day(t["completed_date"]) or date.today()) >= since)]
    by_channel, by_outcome = {}, {}
    for t in done:
        by_channel[t["channel"]] = by_channel.get(t["channel"], 0) + 1
        by_outcome[t["outcome"] or "?"] = by_outcome.get(t["outcome"] or "?", 0) + 1

    contacts = {t["target_id"] for t in touches}
    worked = {t["target_id"] for t in done}
    reached = {t["target_id"] for t in done if t["outcome"] == "reached"}
    pending_today = sum(1 for t in touches if t["status"] == "pending"
                        and (parse_day(t["scheduled_date"]) or date.today()) <= date.today())

    print("contacts in cadence      %d" % len(contacts))
    print("contacts touched         %d" % len(worked))
    print("contacts reached         %d  (%.0f%% of touched)"
          % (len(reached), 100.0 * len(reached) / len(worked) if worked else 0))
    print("touches completed        %d  (%s)" % (len(done), ", ".join("%s %d" % kv for kv in sorted(by_channel.items()))))
    print("outcomes                 %s" % ", ".join("%s %d" % kv for kv in sorted(by_outcome.items())))
    print("dispositioned            %d  (%.0f%% of reached)"
          % (len(dispositions), 100.0 * len(dispositions) / len(reached) if reached else 0))
    counts = {}
    for d in dispositions:
        counts[d["status"]] = counts.get(d["status"], 0) + 1
    for status in ("yes", "later", "no", "dnc", "bad_data"):
        if counts.get(status):
            print("   %-9s %d" % (status, counts[status]))
    future = [d for d in dispositions if (parse_day(d.get("revisit_date")) or date.today()) > date.today()]
    print("revisit bank             %d contacts dated forward" % len(future))
    print("due right now            %d touches" % pending_today)
    if reached and not counts.get("later"):
        print("\nwarning: nobody is landing in 'later'. That bucket is the compounding asset --"
              " if every no is a hard no you are not asking the follow-up question.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create the data files")

    pl = sub.add_parser("plan", help="queue a campaign's touches")
    pl.add_argument("--targets", required=True)
    pl.add_argument("--campaign", required=True)
    pl.add_argument("--hook", required=True, help="template folder: buyer_in_hand or exit_readiness")
    pl.add_argument("--buyer-ref", default="")
    pl.add_argument("--buyer-max-age-days", type=int, default=90)
    pl.add_argument("--new-per-day", type=int, default=10)
    pl.add_argument("--start", default="")
    pl.add_argument("--limit", type=int, default=0)

    td = sub.add_parser("today", help="print the work queue with rendered scripts")
    td.add_argument("--date", default="")
    td.add_argument("--max-calls", type=int, default=30)
    td.add_argument("--max-emails", type=int, default=40)
    td.add_argument("--max-linkedin", type=int, default=20)

    lg = sub.add_parser("log", help="mark a touch complete")
    lg.add_argument("--target", required=True)
    lg.add_argument("--touch", required=True)
    lg.add_argument("--outcome", required=True,
                    choices=["reached", "voicemail", "no_answer", "sent", "replied", "bounced", "skipped"])
    lg.add_argument("--date", default="")
    lg.add_argument("--note", default="")

    ds = sub.add_parser("disposition", help="record the answer and set the revisit date")
    ds.add_argument("--target", required=True)
    ds.add_argument("--status", required=True)
    ds.add_argument("--campaign", default="")
    ds.add_argument("--revisit-months", type=int, default=None)
    ds.add_argument("--note", default="")

    rc = sub.add_parser("recycle", help="pull contacts whose revisit date has arrived")
    rc.add_argument("--on", default="")
    rc.add_argument("--out", default="data/recycled.csv")

    st = sub.add_parser("stats", help="the numbers you would report to a manager")
    st.add_argument("--campaign", default="")
    st.add_argument("--since", default="")

    args = p.parse_args()
    {"init": cmd_init, "plan": cmd_plan, "today": cmd_today, "log": cmd_log,
     "disposition": cmd_disposition, "recycle": cmd_recycle, "stats": cmd_stats}[args.cmd](args)


if __name__ == "__main__":
    main()
