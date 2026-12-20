# Did revisions change the outcome? (scripts/retest_patches.py)

## 200k

| Version | Revised patches | pass→pass | fail→pass | pass→fail | fail→fail |
|---|---|---|---|---|---|
| B | 17 | 3 | 0 | 0 | 14 |
| C | 14 | 0 | 0 | 0 | 14 |

## 300k

| Version | Revised patches | pass→pass | fail→pass | pass→fail | fail→fail |
|---|---|---|---|---|---|
| B | 21 | 6 | 2 | 1 | 12 |
| C | 18 | 4 | 1 | 1 | 12 |

## Checks

- Final patches that didn't reproduce the original reward: 0 of 70
- Trials missing a re-test result: 0 
- Re-test runs with an exception: 0 
