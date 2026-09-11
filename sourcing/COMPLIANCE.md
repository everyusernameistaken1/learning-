# Before the sequences go live

Not legal advice. This is a checklist for a conversation with counsel, and
several of these are fact-specific enough that guessing is expensive.

## Calls

- **Federal DNC.** Calls to a business line about a B2B matter are largely
  outside the federal do-not-call rules. That exemption is about the *nature of
  the call and the line*, not your intent — an owner's cell that doubles as the
  business number is not obviously a business line.
- **Cell phones and autodialers.** The TCPA's restrictions on automated dialing
  and prerecorded messages to wireless numbers are where the real exposure is.
  The cadence here is designed to be manually dialed for exactly this reason.
  If you ever add a power dialer or ringless voicemail drops, get an opinion
  first — that is a different legal posture, not a productivity upgrade.
- **Oregon.** ORS ch. 646 has its own telemarketing provisions, including
  disclosure and calling-hour requirements, and its own definitions that don't
  map cleanly onto the federal ones. Have counsel confirm how they apply to
  M&A solicitation of business owners.
- **Calling hours.** Keep to normal business hours in the prospect's time zone
  regardless of what any exemption permits.
- **Internal DNC list.** Maintain one, honor requests immediately and
  permanently, and check it on every list rebuild. `disposition --status dnc`
  writes to `data/dispositions.csv`, and `plan` suppresses those contacts on
  every future campaign. That's the mechanism; keeping it accurate is on you.

## Email

- **CAN-SPAM** applies to commercial email regardless of B2B status: accurate
  headers and subject line, a physical postal address, a working opt-out
  honored within 10 business days. The templates carry an opt-out line — keep
  it there.
- Cold outreach from your IBA domain puts the firm's sending reputation at
  risk. Use a separate sending domain, warm it, and keep daily volume low.
  Thirty a day is fine; three hundred is how a domain dies.
- If any prospect is outside the US, other regimes (CASL in Canada, GDPR in the
  EU) are considerably stricter and consent-based. Filter them out unless you
  have specifically dealt with it.

## Texts

The playbook's source model includes texting. **The templates here don't**, and
that's on purpose — texting a cell without prior express consent is the highest-
risk channel in the stack. Don't add it on a hunch.

## Data

- CCB and SOS records are public. That doesn't make everything you build from
  them public: your enriched list, with direct dials and owner notes, is
  confidential business information. `data/` is gitignored.
- Anything an owner tells you on a first call is confidential in practice long
  before any NDA is signed. Treat the notes field accordingly.

## Firm-level

- IBA's own policies on solicitation, use of the buyer registry, and what you
  may represent about a registry buyer govern before any of the above. Confirm
  the buyer-in-hand hook is something the firm is comfortable with you saying,
  in those words, before the first call.
