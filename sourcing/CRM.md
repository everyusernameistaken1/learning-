# Getting this out of CSVs: Attio + Make

The CSVs are the system of record until they aren't. When the revisit bank gets
past a few hundred contacts, or you want the sequence to fire without you
running a script, move it. The schema below is the same one `cadence.py` uses,
so the CSV columns import directly.

> Attio isn't connected to this session, so none of the objects below were
> created — this is the spec to build from, not a record of work done.

## Objects

**Company** (standard object, extended)

| Attribute | Type | Notes |
|---|---|---|
| `target_id` | Text, unique | Matches the CSV. `ccb:214455`, `sos:1234567-89` |
| `source` | Select | CCB · SOS · ODA · ODOT · referral · inbound |
| `years_in_business` | Number | From first license/registration date |
| `first_licensed` | Date | The owner-age proxy |
| `county` | Select | |
| `industry` | Text | |
| `revenue_estimate` | Currency | |
| `employees` | Number | |

**Person** (standard object) — owner, with `owner_title` and `direct_dial`.

**Campaign** (custom object)

| Attribute | Type | Notes |
|---|---|---|
| `campaign_id` | Text, unique | |
| `hook` | Select | `buyer_in_hand` · `exit_readiness` |
| `buyer_ref` | Record link → Buyer | Required when hook is `buyer_in_hand` |
| `new_per_day` | Number | |

**Buyer** (custom object) — the registry buyers you're allowed to name.

| Attribute | Type | Notes |
|---|---|---|
| `buyer_ref` | Text, unique | |
| `criteria` | Text | Written as a noun phrase; this is read aloud on calls |
| `industries`, `geography`, `size_range` | Text | |
| `verified_date` | Date | **Re-verify every 90 days.** A stale buyer makes the script a lie |

**Touch** (custom object) — one record per scheduled touch.

| Attribute | Type | Notes |
|---|---|---|
| `touch_id` | Text, unique | `campaign:target:n` |
| `company` | Record link → Company | |
| `touch_no` | Number | 1–7 |
| `channel` | Select | call · email · linkedin |
| `scheduled_date` | Date | |
| `status` | Select | pending · done · canceled |
| `outcome` | Select | reached · voicemail · no_answer · sent · replied · bounced |

## The two attributes that matter most

On **Company**:

- `disposition` — Select: `untouched` · `in_cadence` · `yes` · `later` · `no` ·
  `dnc` · `bad_data`
- `revisit_date` — Date. Every `later` and `no` gets one. No exceptions.

Build one saved view — **Revisit due** — filtered to `revisit_date <= today`
and `disposition not in (dnc, bad_data)`. Check it weekly. That view is the
compounding asset the rest of this exists to produce.

## Make scenarios

**1. List intake** (scheduled, weekly)
`HTTP > Get a file` against the Socrata export → `CSV > Parse` → `Iterator` →
`Attio > Search Records` on `target_id` → router: not found → `Create Record`;
found → `Update Record`. Never create blind; duplicate owners in a cadence is
how you get hung up on.

**2. Sequence driver** (scheduled, weekdays 7:00am)
`Attio > Search Records` on Touch where `status = pending` and
`scheduled_date <= today` → router by `channel`:
- `email` → your sending tool → update Touch to `done`/`sent`
- `call` / `linkedin` → build the day's queue (Slack message, or an Attio task
  per contact). **Do not automate calls or LinkedIn.** The hook only works
  because a person is on the other end.

**3. Disposition fan-out** (Attio webhook on Company `disposition` change)
- `yes` → create the advisory task, send the financials request, notify you
- `later` / `no` → set `revisit_date` (+12 / +24 months), cancel pending Touch
  records for that company
- `dnc` → set a suppression flag and cancel everything. Check it on intake too,
  so a re-pull of the source list can never resurrect a suppressed owner.

**4. Revisit harvest** (scheduled, monthly)
Query the Revisit due view → create a new Campaign → generate Touch records.
This is scenario 2's input a year later, and the reason the whole thing
compounds.

## Migration order

Do it in this sequence, not all at once:

1. Companies and People (the list)
2. Dispositions and revisit dates (the asset — back-load every one you have)
3. Touch records and scenario 2 (the daily driver)
4. Buyers and the campaign-level hook gate

You can stop after step 2 and still have most of the value.
