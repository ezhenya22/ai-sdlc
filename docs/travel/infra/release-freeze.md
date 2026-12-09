# Release freeze (ADR-009 "release-freeze" line, DEP-08)

No merge to main from 24 hours before the walkthrough except a fix the owner approves in writing. The deploy workflow
(`.github/workflows/deploy-pages.yml`) reads the line below: from that moment on, a push to main is built but **not
deployed** unless its commit message carries `freeze-exception:` followed by the reason and the owner's approval, for
example `freeze-exception: QR code unreadable on screen share, approved by Eugene Tarasov 2026-12-13`.

freeze_from: 2026-12-13T13:00:00-06:00

- Set 2026-12-09: the walkthrough is Monday 2026-12-14, 1:00 to 3:00 PM Central, on Zoom (DEP-13), so the freeze starts Sunday 2026-12-13, 1:00 PM Central. The owner's word for this change, 2026-12-09: "complete all that needs completing".
- History: set 2026-12-05 to `2026-12-10T14:00:00-06:00`, when the walkthrough was Friday 2026-12-11, 2:00 PM Central. The panel's recruiter moved the walkthrough on 2026-12-07 (the panel lead's availability) and the owner accepted the new slot the same day.
- The rule: `none` until the timeslot is known, then 24 hours before the start, as an ISO-8601
  time with its offset, for example `2026-12-13T09:00:00-06:00` for a 9 AM Central start on 14 Dec.
- Changing this line is itself a commit to main: inside the freeze it needs a `freeze-exception:` like any other.
- What the freeze does not stop: CI runs as usual on every push, and the TEST project keeps working. It stops only
  the publish to eugenetarasov.com/ai-sdlc.
