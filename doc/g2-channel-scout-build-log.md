# G2 Channel Scout — Build Notes

Continues the architecture set by
[g1-diagnostician-build-log.md](g1-diagnostician-build-log.md): a Claude Code skill + command
file, no separate Python agent code, discipline written into SKILL.md and self-enforced by a
human (me). These notes only cover what's specific to G2 — the decisions that differ from G1 —
not the v1/v2 architecture trade-offs already covered there.

## One: G2's scope is narrower than Plan_MVP.md's original plan — the revise plan moved to G1

The original plan had G2 = revise plan + channel scouting. By the time G1 was actually being
built, the revise plan (`improvements.json`) had already been done in Step 2.5 — the reasoning
is simple: a revise plan is fundamentally "suggest actions for the fail/partial items in the
score," which shares its data source with scoring itself and has no overlap at all with
channel scouting. No reason to split that across two agents that would then need to pass data
between them. So G2 now does exactly one thing: channel scouting. This scope adjustment is
stated directly in `.claude/skills/channel-scout/SKILL.md`'s frontmatter, not a hidden change
in behavior.

## Two: Gate 3's default state is the opposite of Gate 1/2's

G1's two gates (fact check, positioning confirmation) are designed as "accept by default,
speak up if something's wrong" — render the result, and continue once the human confirms
nothing's off. Gate 3 deliberately does the opposite: "nothing selected by default, human
picks actively."

Reasoning: Gate 1/2 answer "is this judgment correct" — a factual question, where trusting the
analysis by default and only correcting errors makes sense. Gate 3 answers "do you want to
post here" — that's not a factual judgment, it's the user's own time investment and
personal-brand decision, and the agent has no standing to "accept on the user's behalf" by
default. This distinction is written into SKILL.md, not just mentioned in passing — Gate 3's
presentation is required to use wording like "tell me which ones you want" rather than
"continuing unless you say otherwise."

## Three: the `rejected` list is mandatory, not optional

The biggest risk in channel scouting is exactly what Plan_MVP.md's risk table calls
"hallucinated channels" — a search result that looks real but the link is dead, or the content
is completely off-topic. The defense is requiring every candidate to actually be opened via
WebFetch — but "verification" alone isn't enough: if candidates that fail verification are
just quietly dropped with no trace, there's no way to prove the verification actually happened
versus being made up. So `channels.json` requires the `rejected` array to exist (it can be
empty), recording failed candidates and why. SKILL.md includes a specific reminder: if not a
single candidate from Step 1 got rejected, first suspect whether verification wasn't strict
enough, rather than assuming the search was just unusually good — a reminder not to confuse
"wasn't checked carefully" with "got lucky and everything checked out."

## Four: finding the run directory — accepts either a repo name or a direct path

Every G1 run creates a new timestamped run directory (CiteScan, for instance, now has two runs
on record). G2 needs to know which one's `positioning.json` to use — if the user only gives a
repo name without a specific path, Step 0 uses Glob to find
`runs/<owner>-<repo>/*/positioning.json` and takes the most recent timestamp. This design
assumes "the most recent run's positioning is the currently valid one" — if the same repo's
positioning candidates ever get regenerated but the user hasn't yet reconfirmed Gate 2 on the
newest run, this assumption breaks. Not handled for now — deal with it if it comes up, no need
to design for it preemptively.

## Five: real test run — the predicted pitfall actually happened (2026-08-18, first CiteScan run)

Ran it against CiteScan the same day it was written (positioning: "Candidate 2: Advisor
Red-Flag Checker"), and the issue predicted in section four above hit exactly as expected:
**`WebFetch` flatly refuses the entire reddit.com domain** (error text verbatim: "Claude Code
is unable to fetch from www.reddit.com" — not a rate limit, not a timeout, a hard tool-level
refusal), and specific article links on 1point3acres and Zhihu both returned HTTP 403
(anti-bot blocking, not the site not existing or the link being dead).

These three platforms are exactly the most central channels for this particular positioning —
Reddit's r/gradadmissions/r/PhD, 1point3acres, and Zhihu are precisely the kind of "where the
audience actually is" communities that would score highest. Rigidly following the original
SKILL.md's "verification fails → rejected" would have wrongly discarded the most valuable
results from this whole channel search, for a reason that has nothing to do with whether these
communities are real.

**Fixed SKILL.md on the spot**: changed the "verified / rejected" binary into a three-way
split, adding `unverifiable` — candidates the tool can't open but that have concrete,
checkable search evidence (real post titles, URLs, not a vague "this probably exists"),
honestly labeled with "why it couldn't be opened + supporting evidence," neither pretending it
was verified nor discarding it as a hallucination. `rejected` is now reserved specifically for
"verification genuinely failed or there's no evidence at all." SKILL.md also notes: this run's
`rejected` array being empty doesn't mean the verification discipline got lax — the reason it's
empty is "a systemic tool restriction," not "wasn't checked carefully," and those two things
need to be kept distinct.

The full result from this run (4 verified awesome-lists + 5 unverifiable communities) is
archived in `runs/DaTanUmanitoba-CiteScan/20260817T231902Z/channels.json` and the `gate_3.md`
in the same directory.

Gate 3 defaulting to nothing-selected held up fine in practice, didn't feel tedious — the
candidate count wasn't huge (9), and splitting the presentation into two groups (verified /
unverifiable) actually made it clearer which ones were genuinely opened and checked versus
only search-corroborated — worth keeping.

## Six: not yet done

- Never tested "sort by relevance when verified channels exceed 10" — this run only had 9, so
  that branch never triggered
- Not a single newsletter-type channel was found/included this run — unclear whether the
  search keywords just didn't cover it, or whether newsletters simply aren't a major channel
  type for this particular positioning — worth watching next time a different positioning
  direction gets run
- Whether `unverifiable` channels should be treated differently at the future G3 (copywriting)
  stage (e.g. reminding the user "I couldn't confirm this platform's current rules, check
  yourself before posting") hasn't been designed yet — figure that out when G3 gets built
