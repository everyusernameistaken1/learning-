# The playbook

## What Calder actually built

The insight isn't the cold calling. It's who pays for it.

Calder sells buy-side engagements at $7,500/month with a guarantee: ten
introductions to sellers matching the buyer's criteria, or the client doesn't
pay. The buyer's retainer funds the list building, the interns, the dialers,
and the CRM. That money buys outbound that would be a cost center at any other
brokerage — and the outbound produces two assets at once:

1. **The buyer's ten introductions.** What the client paid for.
2. **Everything else the campaign turned up.** Every owner who said "not now,"
   every "call me in a year," every company that didn't fit this buyer but
   fits the market. That's a sell-side pipeline, already qualified, already
   dispositioned, paid for by somebody else.

The buy-side pays for the list. The sell-side harvests it. Run that for a few
years and you have a proprietary database of owners who have already told you
when to call back.

The second insight is what the funding does to the script. "Are you thinking
about selling?" is a question the owner has no reason to answer. "I represent
a buyer looking for a company like yours" is a *reason for the call*, and it
survives the first ten seconds. Their own seller testimonials describe the
initial cold call as a conversation about the owner's company and the
industries it served — not a pitch. That's what a funded hook buys you: the
freedom to spend the call being interested rather than selling.

## The machinery

**Cadence.** Seven touches over two weeks — calls, emails, texts, voicemail
drops — reaching roughly 40% of owners. Non-responders roll into a drip loop.
Interested sellers get a 30-minute qualifying interview before any buyer sees
them.

**Labor.** Paid interns, no experience required, doing calls, email, LinkedIn,
and CRM hygiene against reported metrics (call volume, email volume, meetings
booked), handing qualified leads to advisors. The advisors stay off the phones.

**Tooling.** A 350,000+ buyer database with automated NDA and qualification on
the buy-side, CRM automation throughout.

**Proof.** A LinkedIn feed that is almost entirely closed deals with seller
quotes. The proof loop feeds the next buy-side sale, which funds the next
campaign.

## What you can and can't copy

You don't have buy-side retainers, interns, or a 350,000-name database. You
have one phone and part of a day. Three things do transfer:

- **The disposition discipline.** Costs nothing, compounds forever.
- **A true reason for the call.** Two are available to you: an IBA registry
  buyer who is actually active in the target's sector, and the exit-readiness
  conversation, where the deliverable is a real evaluation rather than a
  listing agreement.
- **Tight targeting.** Their advantage is volume. Yours has to be list quality:
  15+ years on the license, owner-operated, in a sector where you can name a
  buyer or cite a comp.

## The arithmetic, solo

Thirty touches a day, five days a week, is a real number for one person who
also has deals to run. At seven touches per contact over ten business days:

| | |
|---|---|
| Touches per working day | 30 |
| New contacts admitted per day | ~4 (30 ÷ 7) |
| Contacts in flight at steady state | ~43 |
| New contacts per month | ~90 |
| Owners reached per month, at 40% | ~36 |
| Landing in "later" at ~20% of reached | ~7/month |
| **Revisit bank after 12 months** | **~85 owners with a date on them** |

Those last two lines are the whole business case. In year one you are building
the asset. In year two, `recycle` hands you a list of owners who already told
you when to call — and that list converts at a completely different rate than
a cold one.

Set `--new-per-day` to admit new contacts at a flat rate rather than dumping a
list in at once. Otherwise every touch lands in the same three days and you
spend two weeks with nothing to do.

## The operating rhythm

**Daily (60–90 min).** `cadence.py today`, work the call block first while
people answer phones, emails after. Log every touch. Disposition every
conversation the same day — a disposition written from memory on Friday is
worth nothing.

**Weekly.** `cadence.py stats`. Three numbers matter: touches completed,
contacts reached, and how many landed in `later`. If nobody lands in `later`,
you aren't asking the horizon question and you're burning the list.

**Monthly.** `recycle`, then re-plan the returned contacts as their own
campaign. Refresh `buyers.csv` — pull the dead buyers out, re-verify the live
ones. Rebuild the target list from source; businesses close and licenses lapse.

**Quarterly.** Re-read your own dispositions. The notes are where the real
market intelligence is: who's got a son coming up, who just lost a big account,
who's had a health scare.

## KPIs worth tracking

Steal Calder's intern metrics — they're the right ones:

- Call volume and email volume (activity — the only thing you fully control)
- Contacts reached / contacts touched (list quality plus your opener)
- Dispositions recorded / contacts reached (discipline; should approach 100%)
- Meetings booked
- Revisit bank size and its year-over-year growth (the asset)

## The reverse-engineering steps that remain

Of the six in the original plan, four are still open and worth an hour each:

1. **Register as a buyer** to receive their teaser sequence, NDA flow, and
   follow-up cadence first-hand. Your call to make — it means signing up with a
   competitor under criteria you'd have to actually mean, so do it as a real
   inquiry or not at all.
2. **Fingerprint caldergr.com** with Wappalyzer or BuiltWith. Couldn't be done
   from here; the site is unreachable through this environment's network
   policy. Takes two minutes in a browser.
3. **Read a Sales Development posting as a spec sheet** — it will name the
   dialer and the data vendor. Their careers page and the university job boards
   that syndicate it are the source.
4. **Map the org on LinkedIn** — count BDRs and interns against advisors and
   analysts. That ratio is the model in one number.

The two that are done: their content *is* the script (the objection handling in
`templates/` is built on the arguments their seller-education material makes),
and the offer design is the innovation worth copying — a guarantee is the
strongest promise in the business, and the whole model is downstream of being
able to make one.
