# G3 Copywriter — Build Notes

Same architecture as G1/G2 (a Claude Code skill, discipline written into SKILL.md). These
notes only cover what's specific to G3.

## One: how the red line actually gets enforced — not by discipline, by `allowed-tools` having nothing that can publish

Plan_MVP.md wrote Gate 4's "never automated" rule a long time ago, but just saying "don't
auto-publish" in a document isn't reliable enough — what actually makes it hold is that
`growth-copywriter/SKILL.md`'s `allowed-tools` includes no tool that can submit content
anywhere (nothing that can open a PR, nothing that can send an HTTP POST, no browser
automation). This way "no publishing" isn't a rule that has to be remembered and followed
every time — it's something this skill **cannot do**, at the tool-permission level. Same idea
as "no automated posting" in G2, just a heavier red line this time, worth calling out on its
own.

## Two: one template per `platform_type`, not one draft blasted everywhere

Plan_MVP.md's risk table calls out "one draft for every platform" by name as a common failure.
G2's `channels.json` tags every channel with a `platform_type` (`subreddit` / `awesome-list` /
`forum` / Q&A platform), and G3 routes directly off that field, with four different tone/format
requirements:
- awesome-list: not "copy," a resource-directory entry — must match the target list's
  **existing entry format** exactly; this is also the only reason this skill keeps WebFetch
  access
- subreddit: personal-story angle takes priority over a product pitch, and if G2 couldn't
  verify that subreddit's self-promotion rules (`unverifiable` status), the draft must include
  a line reminding "this rule wasn't verified, check yourself before posting"
- forum (e.g. 1point3acres): prefer replying to a specific thread G2 already found, rather
  than starting a new one
- Q&A platform (e.g. Zhihu): fully answer the content itself first, the tool is a "by the
  way" mention, not the whole reply

## Three: same evidence discipline as G1, applied to a different stage

G1's "every judgment must be traceable to evidence" becomes, in G3, "every feature/data point
in a draft must trace back to `analysis.json`." Guards against the same failure mode: the most
common mistake at the copywriting stage isn't wrong tone, it's inventing a feature the project
doesn't actually have to make it sound more impressive — this check is carried over directly,
no need to reinvent it.

## Four: Gate 4's wording is deliberate

SKILL.md explicitly says "don't ask 'want me to post this for you' — that question shouldn't
exist, because the answer is always no." This isn't over-caution — it guards against a specific
failure mode: if the question "want me to post this for you" gets asked every time, sooner or
later the user will be tired/rushed enough to say "sure, go ahead," and once that door opens
once, the entire "never auto-publish" design becomes meaningless. The safer approach is for
that question to never appear in the conversation in the first place.

## Five: real test run — validated against CiteScan (2026-08-18, all 9 channels selected)

Ran it the same day it was written — the user later expanded their Gate 3 selection from "just
2" to "all 9," which turned out to be a good stress test: all 4 `platform_type` values, all 4
awesome-lists + all 5 unverifiable communities covered.

**Step 2 (WebFetch the existing format) earned its keep**: fetched the raw README from each of
the 4 awesome-lists individually and got each list's actual entry format — turns out the four
lists' formats **were all different** (`helenahartmann` uses
`[UPPERCASE-NAME](url): conversational description`, `pliang279` uses title-only links with no
description, `poloclub` uses `* [title](url)` with an indented sub-item, and `jedyang97`
simply has no matching section at all). Without this step, all four drafts would likely have
been written off the same template, reading like obviously bot-inserted entries — this step
paid for itself, keep doing it every run.

**Found a situation SKILL.md hadn't anticipated**: `jedyang97/awesome-cs-phd-application-advice`
genuinely has no section for "choosing/vetting an advisor," unlike the other three. The
response was to say so plainly ("this list doesn't really have a matching spot"), mark it
low-priority, and still produce a draft but with lowered expectations — rather than forcing a
fit into a section that doesn't really match. Worth writing back into SKILL.md, but observing
whether one sample run is representative enough first — not rushing to change it.

**The Zhihu draft didn't quite match SKILL.md's assumption**: SKILL.md assumed a Q&A platform
means "answer a specific question," but what turned up in the Zhihu search was actually column
articles, not something in an answerable "question" format. Handled by switching to "comment
under the relevant column," same underlying principle (reply to something real and existing,
don't post cold), just adjusted format — and the draft's own notes section states this
adjustment honestly. Not every run will land on a "question"-shaped result, so SKILL.md's
wording was loosened to "reply to a specific, existing piece of discussion (question or
article both count)," which is more accurate than the original "answer a specific question."

**Gate 4's wording did successfully block "want me to post this for you"**: throughout this
run, the question "want me to submit this PR / post this for you" never came up once —
`gate_4.md` went straight to a status table + "I have no way to publish and won't use one,"
leaving no opening for the conversation to drift toward "okay, just post it for me." This
design appears to be working as intended.

All 9 drafts + `gate_4.md` are archived in
`runs/DaTanUmanitoba-CiteScan/20260817T231902Z/drafts/`.

## Six: not yet done

- Never validated the loop of "the user actually publishes something, then comes back and
  says which one, and gate_4.md gets its status updated" — this run only went as far as
  producing drafts; the publish-confirmation status update flow hasn't been triggered for
  real yet
- The two edge cases in SKILL.md — "what if platform_type isn't in the table" and "what if an
  awesome-list has no matching section" — were both handled ad hoc during this run and haven't
  been written back as formal rules yet. Watching whether these come up again before deciding
  whether to codify them into SKILL.md — not rushing to change the document off one sample
