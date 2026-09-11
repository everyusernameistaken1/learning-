# Buyer-funded seller sourcing, adapted for one person

A working version of Calder Capital's outbound model, scaled down to a solo
broker with no buy-side retainers behind it.

Three things live here:

| File | What it does |
|---|---|
| `build_targets.py` | Turns Oregon public records into a filtered, de-duplicated target list |
| `cadence.py` | Runs the 7-touch / 2-week cadence, records dispositions, recycles the bank |
| `templates/` | The actual call and email copy, two hook families |
| `PLAYBOOK.md` | The model, the arithmetic, and the daily operating rhythm |
| `CRM.md` | Attio schema and the Make wiring, if you want this out of CSVs |
| `COMPLIANCE.md` | What to check before the sequences go live |

## Quickstart

```bash
cd sourcing
python3 cadence.py init                 # creates data/

# 1. Build a list. Contractors, three counties, 15+ years on the license.
python3 build_targets.py ccb \
    --counties Multnomah,Washington,Clackamas \
    --license-types "general contractor" \
    --min-years 15 \
    --out data/targets_contractors.csv

# 2. Enrich. Open the CSV, fill owner_name / direct_dial / email.
#    Nothing dials without a number.

# 3. Put a real buyer in data/buyers.csv, then queue the campaign.
export BROKER_NAME="..." BROKER_FIRM="IBA" BROKER_PHONE="..."
python3 cadence.py plan --targets data/targets_contractors.csv \
    --campaign pdx-contractors-q4 --hook buyer_in_hand --buyer-ref IBA-2291 \
    --new-per-day 5

# 4. Every morning:
python3 cadence.py today

# 5. After every conversation:
python3 cadence.py log --target ccb:214455 --touch 1 --outcome reached
python3 cadence.py disposition --target ccb:214455 --status later --note "after next season"

# 6. Monthly, and this is the part that compounds:
python3 cadence.py recycle --out data/recycled.csv
python3 cadence.py stats
```

`data/` is gitignored. Prospect lists and owner phone numbers do not belong in
a public repo.

## The honesty gate

`--hook buyer_in_hand` refuses to run unless the buyer you name exists in
`data/buyers.csv`, has written criteria, and was verified within 90 days. That
is deliberate. The entire advantage of this model is that "I represent a buyer
looking for a company like yours" is *true*; the moment it isn't, you have a
worse version of "thinking about selling?" plus a credibility problem. When
there's no live buyer for the sector, use `--hook exit_readiness`, which
promises only what you can actually deliver: a real valuation.

## What's verified vs. what's inferred

Verified from Calder's public material (September 2026):

- Buy-Side Gold: **$7,500/month**, work fees credited against the success fee,
  **10 guaranteed introductions** to sellers matching the buyer's industry,
  geography, and size criteria — or the client doesn't pay.
  ([Buy-Side Gold](https://www.caldergr.com/buy-side-gold/),
  [Buy-Side FAQs](https://www.caldergr.com/buy-side-faqs/))
- **Six-month minimum** commitment, then month-to-month with 14 days' notice.
- A **7-touch sequence over two weeks** — cold calls, cold emails, texts, and
  voicemail drops — averaging a **~40% response rate**; non-responders go into a
  drip loop. Interested sellers get a **30-minute qualifying interview** before
  any buyer introduction. ([Buy-Side FAQs](https://www.caldergr.com/buy-side-faqs/))
- A proprietary database of **350,000+ potential buyers** with automated
  multi-touch follow-up.
- **Paid internships, no experience required**, running outbound (calls, email,
  LinkedIn), maintaining CRM data, and handing qualified leads to the advisory
  team. ([Careers](https://www.caldergr.com/company-profile/careers-internships/),
  [Sell-Side BD internship](https://www.caldergr.com/sell-side-business-development-internship-grand-rapids-michigan/))

Inferred, and worth treating as a hypothesis rather than fact: the BDR-to-closer
ratio, the specific dialer and data vendors, and the CRM behind it. Their site
is not reachable from this environment, so the tech-stack fingerprint in the
original plan didn't get done — see the note at the bottom of `PLAYBOOK.md`.

Sources: [caldergr.com](https://www.caldergr.com/),
[Buy-Side Gold](https://www.caldergr.com/buy-side-gold/),
[Buy-Side FAQs](https://www.caldergr.com/buy-side-faqs/),
[Buy-Side M&A Advisory](https://www.caldergr.com/our-services/buy-side-m-a-advisory-firm/),
[Careers & internships](https://www.caldergr.com/company-profile/careers-internships/),
[CCB Active Licenses dataset](https://data.oregon.gov/business/CCB-Active-Licenses/g77e-6bhs),
[Oregon SOS public data](https://sos.oregon.gov/business/Pages/corporation-division-public-records-online.aspx)
