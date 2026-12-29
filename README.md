# SignCounter — ASL-first parcel counter (IRIS 5 Hackathon)

**Pitch:** Deaf customers sign to a parcel counter; IRIS 5 turns ASL into text, SignCounter turns it into a large-text ticket and a concrete staff action — no speaking, no hearing your name called.

**Problem / who:** Parcel pickup counters assume speech + hearing a name/number called. SignCounter removes both: signed request → transcript + timed segments → intent (pickup / return / address change / lost / hours / help) → priority ticket shown in large text, with the exact staff action (e.g. show pickup-code screen, print return label, open lost-parcel case with visual case number).

## How it uses the Sign-Speak API (meaningful use)
- `POST https://api.sign-speak.com/v1/sign/translations` with `model: "iris.5.glance"`, `sign_language: "ase"`, `language: "en"`, `response_format: "srt"`, `Idempotency-Key` header (per docs.sign-speak.com/quickstart), then polls `GET /sign/translations/{id}` until `completed`; uses returned `text` + timed `segments`, and regenerates SRT captions.
- `POST /sign/generations` client included for the signing-avatar reply path.
- Auth: `Authorization: Bearer $SIGN_SPEAK_API_KEY` (secret key `s8k_sk_…`, env only, never committed).

## Run
```bash
export SIGN_SPEAK_API_KEY=...   # omit for clearly-labelled MOCK demo
python3 app.py                  # http://127.0.0.1:8765
python3 -m unittest discover -s tests -v
```
No dependencies (Python stdlib only). Without a key the demo returns a canned transcript with `source: "MOCK-no-api-key"` — it never pretends to be a real translation.

## Honest disclosure
- Built with AI assistance (code, tests, docs) by Xixin Ke, solo, during the submission period; all project code is new.
- Mock mode is a demo fallback only. Real ASL recognition requires the entrant's Sign-Speak API key + a consented ASL video; no ASL video of any person is included in this repo.
- Intent classification is a transparent keyword ruleset (auditable, no hidden model); production would add staff confirmation before acting on address/lost cases.
- Not affiliated with Sign-Speak. No payment, no ID documents used.

## Submission checklist (official rules, due 2026-12-31 23:59 ET)
- [ ] Activate API access at client.sign-speak.com, set key, run one real consented ASL video end-to-end, screenshot/record result
- [ ] Public repo (this folder) + live link or install steps free through judging (Jan 1–5, 2027)
- [ ] Demo video ≤3 min, public/unlisted YouTube or Vimeo, showing it working
- [ ] Form on sign-speak.com/hackathon: name, one-line pitch, description, API-use explanation, technical verification (repo) — entries are final once submitted
