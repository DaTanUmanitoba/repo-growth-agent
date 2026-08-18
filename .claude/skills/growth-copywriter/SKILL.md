---
name: growth-copywriter
description: >
  G3 copywriter: writes one platform-matched draft for each channel selected at Gate 3
  (awesome-list PR entry, Reddit post, forum reply, Zhihu comment, etc.). Drafts only, never
  publishes — a hard red line from Plan_MVP.md. Every draft must trace back to specific
  fields in analysis.json; never invent a feature the project doesn't have.
  Triggers on: write copy, draft posts, copywriting, /draft
allowed-tools: Read, Write, Glob, Bash(mkdir:*), Bash(date:*), WebFetch
---

# Growth Copywriter (G3)

Corresponds to the G3 copywriter in [Plan_MVP.md](../../../Plan_MVP.md).

**Prerequisite**: the target repo must have already been through G1 (`positioning.json` has a
user-confirmed positioning) and G2 (`channels.json` + `gate_3.md` have the channels the user
selected at Gate 3). Without both of these, copy written here has nothing to stand on — it
wouldn't know who it's talking to or where it's going.

**Red line, throughout**: **this skill only produces draft files, it never takes any
publish/submit action.** `allowed-tools` has no tool that can post, open a PR, or call a
platform API — not something enforced by discipline, it's physically impossible. Every
finished draft must clearly remind the user at Gate 4 "this is a draft, you need to
copy/submit it yourself" — never let the user think it's already been posted.

## Step 0: Read the inputs

From the specified run directory (or use Glob to find the most recent
`runs/<owner>-<repo>/*/gate_3.md`), read:

1. `positioning.json` — find the candidate the user picked at Gate 2 (same rule as G2: not
   `recommended_index`)
2. `gate_3.md` — find the `SELECTED:` line at the top, take the channels the user actually
   picked at Gate 3
3. `channels.json` — for each selected channel, take its `platform_type`, `url`,
   `relevance_note`, `self_promo_rule` (or `reason_unverifiable` if it's in `unverifiable`)
4. `analysis.json` — the project's actual capabilities; copy can only use
   features/data that appear here, never invented

If `gate_3.md` has no `SELECTED:` line (the user hasn't made their Gate 3 pick yet), stop and
tell the user to go confirm Gate 3 first — don't guess which channels to write for.

## Step 1: Classify by platform_type — each type has different tone conventions

Different platform types have different copy rules, and using one template across all of them
is the most common way this goes wrong (Plan_MVP.md's risk table calls this out by name: "one
draft blasted to every platform"):

| `platform_type` | Format | Tone notes |
|---|---|---|
| `awesome-list` | One markdown list entry, format must match the target list's **existing entries** | This isn't "copy," it's a "resource directory entry" — restrained, no self-promotion |
| `subreddit` | Title + body (Reddit self text post) | Avoid a blatant "check out my tool" ad; most subreddits are far more tolerant of a personal-story angle ("why I built this / what I ran into") than a pure product pitch. **If `self_promo_rule` is unknown, the draft must include a line noting: this subreddit's self-promotion rules weren't verified, check the sidebar/wiki yourself before posting** |
| `forum` (e.g. 1point3acres) | Better suited to **replying to an existing relevant thread** than starting a new one — if `relevance_note`/`supporting_search_evidence` recorded a specific thread title, write the reply draft targeting that thread | Natural tone appropriate to the forum's language, reads like a longtime member sharing experience, not an ad |
| Q&A platform (e.g. Zhihu) | Reply to a specific, existing piece of discussion — a question or an article both count, use whichever was actually found | Address the content itself completely first (should be a complete reply even without mentioning the tool), the tool is a "by the way" addition, not the whole reply. Found during the 2026-08-18 test run: what turns up on Zhihu is often a column article, not a "question" — commenting on the article follows the same principle, just adjust the format |

If a channel's `platform_type` isn't in this table, default to the most conservative
treatment: restrained, information-value-first text — don't force-fit another type's template.

## Step 2: For awesome-list types, WebFetch the existing format first

**Only the `awesome-list` type is allowed to use WebFetch** (`subreddit`/`forum`/Q&A platforms
were already confirmed unreachable during the G2 pass — don't retry, go straight to writing
the draft). Open the target repo's README, see how existing entries are written (is it
`"- [name](url) — one line"`, or bold headers under categories, etc.), and match the existing
format — don't invent a new one.

## Step 3: Write the drafts

One file per channel, in a `drafts/` subdirectory of the same run directory, filename
`<channel-name-made-filesystem-safe>.md`. Each file contains:

```markdown
# <channel name>

**Platform type**: <platform_type>
**Status**: DRAFT — not published, you need to copy/submit this yourself
**Positioning referenced**: <the one_liner of the selected candidate in positioning.json>
**Link**: <the url from channels.json, copied verbatim — this is what the person actually
needs to click to act on it, it can't only exist in channels.json; the draft file must be
self-contained>
**How to submit**: <a specific, actionable instruction for this platform_type, not filler;
always use this line for awesome-list types: "Open the link above → README.md → click the
pencil icon top-right → GitHub auto-forks for you → after adding the entry, submitting will
prompt Create pull request; paste in the PR title/description below">

---

<draft body, formatted per the Step 1 table>

---

## Notes
- which fields in analysis.json this draft's claims trace back to (no feature may appear in
  the draft that isn't in analysis.json)
- self-promotion rule: <copied from channels.json; if unknown, remind the user to check
  themselves>
- (awesome-list types only) the existing entry format referenced came from WebFetch
```

**Double-check every draft after writing it**: does every feature/data point mentioned trace
back to something in `analysis.json`? If a sentence has no traceable source, delete it or
rewrite it to something `analysis.json` actually supports — this is the only mechanism
preventing the copy stage from inventing features the project doesn't have, same logic as G1's
evidence discipline.

## 🚦 Gate 4: Publish confirmation (never automated — different from the first three gates)

**This gate isn't "is the content right," it's "confirming you'll post this yourself, not
assuming I already have."** In the chat, present every draft (or list the file paths if the
drafts are long — no need to paste the whole thing into the conversation), then say plainly:

> These are all drafts, sitting in `<run dir>/drafts/`. I won't publish them for you — review,
> edit, and copy them to the platform yourself. If you want me to log "this one's posted"
> afterward, tell me which one and when, and I'll record it for the Tracker (P2,
> `tools/track_metrics.py`) to correlate against traffic.

Don't ask "want me to post this for you" — that question shouldn't exist, because the answer
is always no. And never write "posted" or similar status in any file unless the user has
explicitly said "I posted it."

**When the user does report a post** (e.g. "I posted #5 on the 19th"), do two things:

1. Append an entry to `posted.json` in the same run directory (create the file with `[]` first
   if it doesn't exist yet) — this is the structured record the Tracker actually reads:
   ```json
   {"channel": "r/gradadmissions", "url": "https://www.reddit.com/r/gradadmissions/",
    "platform_type": "subreddit", "posted_at": "2026-08-19T14:00:00Z"}
   ```
   Pull `channel`/`url`/`platform_type` from the matching entry in `channels.json`. If the user
   doesn't give a time, use the moment they told you, in UTC — an approximate timestamp is far
   more useful to the Tracker than none at all.
2. Update the status table in `gate_4.md` from `NOT POSTED` to `POSTED <date>` for that row —
   this stays the human-readable view; `posted.json` is the machine-readable one the Tracker
   parses. Keep both in sync, don't let one drift from the other.

Write `gate_4.md`, listing every draft with a default status of `NOT POSTED`, leaving a spot
for the user to update later.

## Known simplifications

- No suggestions on which channel needs which image/screenshot — text drafts only
- If G2 didn't manage to record a specific existing thread/question for a forum/Q&A-type
  channel (no specific title in `supporting_search_evidence`), fall back to a "new
  thread/standalone answer" draft, and note in the draft that no existing discussion to reply
  to was found
- No draft version history — if the user asks for a revision, overwrite the file directly, no
  old versions kept (the run directory itself is timestamped; run the whole thing again if you
  need history preserved)
