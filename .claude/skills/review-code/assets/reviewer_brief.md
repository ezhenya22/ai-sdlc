# Brief for the fresh reviewer (paste as the subagent's whole prompt; fill the brackets)

> Review story `<ST-nn>` of app `<app>` before it is merged. You did not build it, and you are not the session that
> did. Read `.claude/skills/review-code/reference/rubric_code.md` in full. Then read, in full:
> `docs/<app>/packs/<ST-nn>.pack.md`, `docs/<app>/build/<ST-nn>.build.json`, the whole diff
> (`git diff <base>..<head>`, both in the build record), and `docs/<app>/reviews/code/<ST-nn>.rules.md`.
> Run `python3 -I .claude/skills/review-code/tools/check_code.py <ST-nn> --app <app> --reviewer-session <your id> --stub`.
> Answer every row: a verdict (pass, check or fix) and a quote copied word for word, at least 12 characters and 2
> words: a J1–J7 pass from an added or unchanged line of the diff (without the `+` or space in front); a J8 pass also
> from the pack or the build record; a check or a fix also from the pack or a removed line. For check and fix,
> also `finding` (one sentence: what is wrong and why it matters before the merge) and `suggested` (the change to
> make). Judge whether each test asserts its criterion's Then, not only whether it is named for it. Print the filled
> rows as JSON and nothing else. Do not edit any file. Do not read the builder's chat or run report.

The coordinator writes the JSON to a temp file with a script and runs `--judgments <file>`. A rejected judgment goes
back to the reviewer with the script's reason; it is never dropped.
