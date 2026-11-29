# Run report · review-doc · PRD v4 reviewed: Ready, Fix 0, Check 7

Stage 2 Define · 2026-11-29

## Yours to do

- [ ] Read the 7 Checks and the borderline grade on AC-20.3 in docs/travel/gates/G2.md
- [ ] Decide whether a PRD v5 folds them in before G4 (the maker's recommendation: yes, one pass, re-reviewed)

## Produced

| Artifact | State |
|---|---|
| `docs/travel/reviews/01-prd.review.md` | v4 · Ready · Fix 0 · Check 7 · 8 of 8 criteria · coverage 17 of 17 · since last run: 7 new, 11 resolved |
| `docs/travel/reviews/01-prd.rules.md` | v4 · Rules pass · Fix 0 · Check 0 (rerun after the status changed to approved) |
| `docs/travel/reviews/00-brief.review.md` | v6 · Ready · Fix 0 · Check 4 · 6 of 6 criteria · since last run: 3 new, 0 resolved |

## Findings

- Five reviews in this stage, each by a separate fresh-context agent: brief v6 (Fix 0, Check 4), PRD v1 (Fix 1, Check 20), v2 (0, 7), v3 (0, 11), v4 (0, 7). Each merged in one attempt with 0 rejected quotes.
- v4: all 11 findings of v3 are resolved. Of the 7 new Checks, three stop a build agent that obeys the document's own 'stop and ask' rules (AC-20.3, four actions missing from the permission matrix, ST-06 waiting on Q-08). A fourth stop is outside the rubric: the line that says what binds the build leaves out the measure definitions and Terms.
- One grade is borderline and the reviewer said so: AC-20.3 'Then it is allowed' is graded Check; by the rubric's letter it could be read as a Fix, which would make v4 Needs work. The session that wrote the PRD did not regrade it.
- The reviewer checked row ids, ranges and numbers by hand and found one wrong range (AC-04.1 cites PF-03). Those checks are owed in code.
- Counts of Checks do not fall with each version (20, 7, 11, 7): each rewrite adds text and a cold read finds new gaps in it. Fix stayed at 0 from v2 on.

## What I did NOT do

- Did not edit the PRD or the brief: the checker never edits.
- Did not re-merge the v4 judgments to reword the borderline finding: a second merge would reset the since-last-run count.
- Did not run a sixth review: nothing in the PRD changed after v4 except its status line.
- The reports of the earlier four reviews of this stage are not kept as files: each review overwrote the record of the one before, and the counts above come from the session log.
