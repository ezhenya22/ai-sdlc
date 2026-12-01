# The seed's expected measures, worked out by hand (G1 condition C1, DEP-12)

Worked out by the builder (build-story, ST-09, 2026-11-30) from the ten rows of `seed_room()`. **To be checked by someone
who did not build it** (the UAT helper or the product owner, DEP-12, owed 2026-12-01): redo each line below from the
seed rows, and sign at the end. Times are US Central (the demo org's sample zone); a business day is 24 hours of
Monday-to-Friday time (PRD, "How each is computed"); weekends are skipped. 2026-10-31 and 2026-11-01 are a Saturday and
a Sunday, so the end of daylight saving time (1 Nov) falls in a skipped weekend.

## M-01 · median business days from request to decision

| # | Trip | Submitted | Decided | Weekday hours | Decision |
|---|---|---|---|---|---|
| 1 | Harper · Chicago | Mon 10-05 09:00 | Mon 10-05 15:00 | 6 | Approved |
| 2 | Blake · Denver | Tue 10-06 10:00 | Wed 10-07 10:00 | 24 | Approved |
| 3 | Ellis · Toronto | Fri 10-09 15:00 | Mon 10-12 15:00 | 9 (Fri) + 15 (Mon) = 24 | Approved |
| 4 | Remy · Atlanta | Wed 10-14 11:00 | Wed 10-14 16:00 | 5 | Declined |
| 5 | Harper · Dallas | Thu 10-15 09:00 | Fri 10-16 13:00 | 15 + 13 = 28 | Approved |
| 6 | Blake · Seattle | Mon 10-19 08:00 | Tue 10-20 17:00 | 16 + 17 = 33 | Approved |
| 7 | Ellis · London | Tue 10-20 13:00 | Thu 10-22 09:00 | 11 + 24 + 9 = 44 | Approved |
| 8 | Remy · Phoenix | Mon 10-26 10:00 | Mon 10-26 14:00 | 4 | Approved (cancelled later) |
| 9 | Harper · Boston | Wed 10-28 09:00 | Wed 10-28 12:00 | 3 | Approved |
| 10 | Blake · New York | Mon 11-02 09:00 | Tue 11-03 09:00 | 24 | Approved |

Sorted waits (hours): 3, 4, 5, 6, 24, 24, 24, 28, 33, 44. Ten decisions, so the median is the mean of the 5th and 6th:
(24 + 24) / 2 = 24 hours = **1.0 business day**. Requests waiting: **0**.

## M-02 · Booked trips cleared on or before the booked date

Booked trips: #1, #2, #3, #5, #7, #9, #10 = **7**. Cleared (approved) date vs booked date: #1 10-05 ≤ 10-06 · #2 10-07 ≤
10-08 · #3 10-12 ≤ 10-13 · **#5 10-16 > 10-15 (booked before it was cleared)** · #7 10-22 ≤ 10-23 · #9 10-28 ≤ 10-29 ·
#10 11-03 ≤ 11-04. Cleared first: **6** of 7 = 85.71% → **86%** (whole percent, half up).

## M-03 · finished trips whose outcome is recorded

Trips whose latest submission was cleared and whose start date has passed (every seeded start date is in October or
November 2026): #1, #2, #3, #5, #6, #7, #8, #9, #10 = **9** (#4 was declined, not counted). Recorded in the app as
Booked or Cancelled: the seven Booked plus #8 Cancelled = **8**; #6 Seattle is still "Cleared to book". 8 of 9 = 88.89%
→ **89%**.

## Trips by status

Waiting 0 · Cleared to book 1 (#6) · Declined 1 (#4) · Booked 7 · Cancelled 1 (#8) = 10.

Checked by: **Eugene Tarasov (product owner, not the builder)** · date: **2026-12-01** · differences found: **none**.
His working, in his words: "weekday hours = 6/24/24/5/28/33/44/4/3/24; M-01 = 1.0 business days; M-02 = 86%; M-03 = 89%".
