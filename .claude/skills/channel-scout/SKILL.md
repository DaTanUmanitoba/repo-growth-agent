---
name: channel-scout
description: >
  G2 strategist: finds real distribution channels (subreddits, forums, newsletters,
  awesome-lists) for a repo that's already been through G1 diagnosis with a positioning
  confirmed at Gate 2. Every candidate must be attempted via WebFetch; ones that open
  successfully are recorded normally; ones that are blocked but backed by solid search
  evidence (e.g. Reddit blocked at the tool level) are honestly marked unverifiable rather
  than being treated as either verified or a hallucination.
  Triggers on: find channels, channel scouting, scout channels, /scout
allowed-tools: Read, Write, Glob, Bash(mkdir:*), Bash(date:*), WebSearch, WebFetch
---

# Channel Scout (G2)

Corresponds to the G2 strategist in [Plan_MVP.md](../../../Plan_MVP.md). **The original plan
had G2 also covering "revise plan," but that half already got done in G1 diagnostician's
Step 2.5** (see [repo-diagnostician/SKILL.md](../repo-diagnostician/SKILL.md)), so this skill
only does the channel-scouting half.

**Prerequisite**: the target repo must have already been through G1 diagnosis, with a
positioning confirmed at Gate 2 (`positioning.json` needs to show which candidate the *user*
picked, not just the agent's recommendation). Without this, there's nothing to search
around — channel scouting revolves entirely around "who's the target audience," and without a
locked-in positioning, searching for channels is just guessing.

**Core discipline**: this step allows web search, but **search results can't go straight into
the list** — every candidate must be attempted via WebFetch first. Anything that can't be
opened, doesn't match, or can't be substantiated must not be quietly dropped — it goes either
into `unverifiable` (tool-blocked but backed by solid evidence) or `rejected` (genuinely
couldn't be found or didn't match). These two lists are themselves the proof that the
discipline was actually followed.

## Trigger conditions

The user says "find channels for xxx," "channel scouting for <repo>," "/scout <repo or run
directory>," or follows up right after confirming positioning at G1's Gate 2 with "find
channels."

## Step 0: Read the positioning

If the user gave a run directory path, use it directly. If they only gave a repo name, use
Glob to find `runs/<owner>-<repo>/*/positioning.json` and take the most recent timestamp.

Read `positioning.json` in that directory: **take the candidate the user actually picked at
Gate 2, not `recommended_index`**. If neither the conversation history nor the files make it
clear which one the user picked, ask directly — don't decide on the user's behalf using
`recommended_index`.

Also read `analysis.json` in the same directory to understand the project's actual
capabilities — this avoids inventing features the project doesn't have when writing
relevance notes later.

## Step 1: Search for candidate channels (web access allowed, no verification yet)

Using the selected candidate's `target_audience` and `keywords`, run WebSearch across:
- Subreddits (keyword + "best subreddit for," or keyword + site:reddit.com)
- Vertical forums/communities (search both English and non-English — if the audience signals
  point to a non-English community, like Zhihu or 1point3acres showing up in the positioning,
  search those too, don't limit to English)
- Awesome-lists (search "awesome-list" + keyword)
- Newsletters (search keyword + newsletter)

A single search pass usually turns up 10–20 candidates. Record them all first (name + URL +
whatever description showed up in the search) without making any keep/drop decisions yet —
everything goes to Step 2 for individual verification.

## Step 2: Verify each one individually (skip none)

**Every candidate must actually be attempted via WebFetch**, checking three things:

1. The link is genuinely reachable (not a 404, not defunct, not a squatted domain)
2. The content actually matches what the candidate claims to be about (not a keyword match
   that happened to land on an unrelated page)
3. Whether there's any self-promotion rule (a subreddit's self-promotion policy, a karma
   requirement, restriction to a fixed weekly thread, that kind of thing) — record whatever
   was actually fetched; if no explicit rule is visible, write `"unknown"`, don't guess
   "probably works like this"

**Three outcomes, not two** — this is a lesson learned the hard way running CiteScan on
2026-08-18: `WebFetch` refuses the entire reddit.com domain outright ("Claude Code is unable
to fetch from www.reddit.com"), and Chinese communities like 1point3acres and Zhihu commonly
return 403 (anti-bot, not "the site doesn't exist"). **A tool being unable to open something
is a different problem from content failing verification** — a tool limitation can't be used
as grounds to reject a community that plainly exists at the scale of Reddit, but it's equally
wrong to pretend it was actually opened and checked. Hence three buckets:

- **`channels`**: WebFetch opened successfully, content confirmed to match → recorded
  normally, `verified: true`
- **`unverifiable`**: WebFetch couldn't open it due to a tool-level restriction (domain
  blocked, 403 anti-bot), but there's **multiple independent WebSearch results** (concrete
  post titles, URLs — not a vague "this community probably exists") backing up that the
  channel is real and relevant → recorded, with the block reason and supporting evidence
  stated honestly, no pretending it was verified
- **`rejected`**: WebFetch opened it but the content genuinely doesn't match (404, defunct,
  off-topic), or there's **no** solid search evidence supporting its existence beyond the tool
  block → dropped, with the reason written down

Write `channels.json`:

```json
{
  "run_dir": "runs/<owner>-<repo>/<timestamp>",
  "positioning_selected": "Candidate 2: Advisor Red-Flag Checker",
  "channels": [
    {
      "name": "helenahartmann/awesome-PhD",
      "url": "https://github.com/...",
      "platform_type": "awesome-list",
      "relevance_note": "why this channel matches the selected candidate's audience/positioning, specific to the actual audience, not vague",
      "verified": true,
      "verification_note": "summary of the fetched content, showing it's actually active and on-topic",
      "self_promo_rule": "excerpted from a fetched rules page/CONTRIBUTING; write unknown if none was found"
    }
  ],
  "unverifiable": [
    {
      "name": "r/gradadmissions",
      "url": "https://www.reddit.com/r/gradadmissions/",
      "platform_type": "subreddit",
      "relevance_note": "why this channel matches the selected candidate's audience/positioning",
      "reason_unverifiable": "WebFetch is blocked from the entire reddit.com domain at the tool level, not a content issue",
      "supporting_search_evidence": "which specific WebSearch results back up this channel's existence and relevance"
    }
  ],
  "rejected": [
    {"candidate": "name/URL that was found but failed verification", "reason": "404 / content mismatch / defunct / no solid evidence of existence"}
  ]
}
```

The `rejected` array is allowed to be empty, but if nothing found in Step 1 got rejected,
stop and think about whether that's "this search was genuinely high quality" or "verification
wasn't strict enough" — note this is a different question from "WebFetch got tool-blocked":
hitting a systemic tool restriction (an entire platform being unreachable) doesn't mean the
discipline was relaxed, as long as what's in `unverifiable` is backed by solid, specific
search results rather than a vague "probably exists."

## 🚦 Gate 3: Channel scope (defaults to nothing selected — different from G1's gates)

**This gate's default state is "nothing selected," not "accept by default."** G1's two gates
answer "is this judgment correct" — a factual question, where trusting the analysis by default
and only correcting what's wrong makes sense. Gate 3 answers "do you actually want to post
here" — that's not a factual question, it's the user's own time investment and personal-brand
call, and the agent has no standing to "accept on the user's behalf" by default.

In the chat, list the two groups separately (don't mix them together): first the `verified:
true` entries in `channels` (name + relevance note + self-promotion rule), then the entries in
`unverifiable` (name + relevance + why it couldn't be opened + supporting evidence). **Also
write a `gate_3.md`** to the same run directory, and briefly mention how many entries are in
`rejected` and why (proof the verification was done seriously). Then ask:

> Which of these channels do you actually want to pursue? Give me the numbers — I'll only act
> on the ones you pick (once G3 writes copy), anything not picked doesn't automatically move
> forward.

**Don't assume "select all" or "select none" before the user responds explicitly.** Once they
reply, record the selection (e.g. add a `SELECTED: r/gradadmissions, r/PhD` line at the top of
`gate_3.md`) so G3 (copywriting, not built yet) can read it directly when it picks this up.

## Known simplifications

- This step only verifies "does it exist + is it relevant" — it does not score channel
  quality/traffic. Whether a channel is worth pursuing is left to the user's own judgment, not
  this skill's call.
- Newsletters/mailing lists with no public page that WebFetch can verify are simply skipped
  and not listed as candidates — unless there's a public sign-up page or archive page that can
  be verified.
- No automated posting, no touching anything account-related — this is a hard red line from
  Plan_MVP.md, and this skill's `allowed-tools` doesn't include anything that could post
  either, so it's physically impossible.
- There's no hard cap on how many channels get searched/verified in one pass, but if more than
  10 pass verification, sort Gate 3's presentation by relevance instead of dumping an
  unordered wall of options on the user.
