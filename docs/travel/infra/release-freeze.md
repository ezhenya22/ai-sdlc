# Release freeze (ADR-009 "release-freeze" line, DEP-08)

No merge to main from 24 hours before the walkthrough except a fix the owner approves in writing. The deploy workflow
(`.github/workflows/deploy-pages.yml`) reads the line below: from that moment on, a push to main is built but **not
deployed** unless its commit message carries `freeze-exception:` followed by the reason and the owner's approval, for
example `freeze-exception: QR code unreadable on screen share, approved by Eugene Tarasov 2026-12-10`.

freeze_from: 2026-12-10T14:00:00-06:00

- Set 2026-12-05: the walkthrough is Friday 2026-12-11, 2:00 PM Central (DEP-13 resolved), so the freeze starts Thursday 2026-12-10, 2:00 PM Central. The rule: `none` until the timeslot is known, then 24 hours before the start, as an ISO-8601
  time with its offset, for example `2026-12-10T09:00:00-06:00` for a 9 AM Central start on 11 Dec.
- Changing this line is itself a commit to main: inside the freeze it needs a `freeze-exception:` like any other.
- What the freeze does not stop: CI runs as usual on every push, and the TEST project keeps working. It stops only
  the publish to eugenetarasov.com/ai-sdlc.
