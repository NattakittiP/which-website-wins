<p align="center"><img src="assets/hero.svg" width="100%" alt="Which Website Wins? Two websites built from one prompt. axe-core finds 3 and 6 failures, so website A wins. IBM finds 23 and 6, so website B wins."></p>

**Accessibility checkers are used to choose between websites built by AI. This study shows that the choice often depends on the checker.**

Code, derived data and results, by Nattakitti Piyavechvirat.

## How it works

<p align="center"><img src="assets/flow.svg" width="100%" alt="Flowchart: one prompt gives two websites. Both are loaded under the same conditions. Five checkers count failures and the rendered pixels show the real contrast. If the winners are the same the choice holds, otherwise it flips."></p>

## What we found

<p align="center"><img src="assets/results.svg" width="100%" alt="Bar chart of how often the winner changes, and a comparison of two checkers before and after colours are rewritten as rgb(). The numbers are in the table below."></p>

- **One in four choices flips** when IBM replaces axe-core.
- **IBM and HTML_CodeSniffer skip modern colours** such as `oklch()`. Once they can read them, they pick opposite websites more than twice as often.
- **Readable colours bring IBM closer to the pixels.** It agrees with the measured contrast in 70.3% of the battles, up from 37.1%. It still contradicts them about as often (230 battles, 241 before).

<details>
<summary><b>All numbers and their files</b></summary>

| Result, 1,766 new battles | Count | Share | File in `Results/` |
|---|---|---|---|
| Winner flips: IBM instead of axe-core | 448 | 25.4% | `full_holdout_reversals.csv` |
| Winner flips: Lighthouse score instead of a count | 426 | 24.1% | `full_holdout_reversals.csv` |
| Winner flips: HTML_CodeSniffer instead of axe-core | 360 | 20.4% | `full_holdout_reversals.csv` |
| Winner flips: failures per 100 elements | 210 | 11.9% | `full_holdout_reversals.csv` |
| Winner flips: page scrolled first | 51 | 2.9% | `full_holdout_reversals.csv` |
| IBM and the pixels agree (same website, or a tie on both sides), as shipped → `rgb()` | 656 → 1,242 | 37.1% → 70.3% | `full_holdout_battles.csv` |
| IBM and HTML_CodeSniffer pick opposite websites on the shared checks, as shipped → `rgb()` | 133 → 306 | 7.5% → 17.3% | `full_holdout_tests.csv` |

Of the five predictions fixed before these battles were measured, four are supported (`full_holdout_tests.csv`). The one that failed: IBM should contradict the pixels less often once it reads the colours (p = 0.5644). Three of three predictions on public home pages are supported (`public_tests.csv`). In the check by eight people, 188 of 208 answers are on the same side as the pixels for texts at least 10% from the limit (`human_results.csv`).

All websites use React and Tailwind CSS and come from one platform. The pixels judge contrast only, and the raters saw pictures of single texts, so nothing here shows how people use the websites.

</details>

## Try it

Python 3.13, about 3 GB of free memory and 1 GB of disk. No website is opened.

```
python -m pip install -r requirements.txt
python reproduce.py
```

`reproduce.py` repeats the analyses in a separate `work/` folder and compares every result file with the stored one. For single scripts, add their numbers: `python reproduce.py 30 47`.

## What is inside

| Path | Content |
|---|---|
| `reproduce.py` | Repeats and checks the analyses |
| `Code/` | All scripts; the first lines of each one explain it |
| `Results/` | Result tables, samples, logs and hashes of the fixed files |
| `Results/raw/` | Packed reports of the checkers and measured contrast, by battle id |

## Details

<details>
<summary><b>Repeat the measurements from the start</b></summary>

`reproduce.py` does not cover this part. The scripts were run on Windows with Chrome 158.0.8127.110, and script 28 needs Windows.

1. Download `data/preference.parquet` from the dataset [lmarena-ai/arena-webdev-preferences](https://huggingface.co/datasets/lmarena-ai/arena-webdev-preferences). No script reads the column with the users' votes.
2. Make a work folder outside the repository. Each pair below is a `package.json` with its lock file; rename both files and run `npm ci`.

   | Folder | Files from `Code/` | Use |
   |---|---|---|
   | `<work>/build` | `build-package.json`, `build-lock.json`, and a copy of `02_build.mjs` | builds the websites |
   | `<work>/node` | `engines-main-package.json`, `engines-main-lock.json` | axe-core 4.14.1, IBM accessibility-checker-engine 4.0.36, HTML_CodeSniffer 2.5.1, Playwright 1.66.1 |
   | `<work>/eng2` | `engines-extra-package.json`, `engines-extra-lock.json` | Alfa (alfa-rules 0.121.0), QualWeb (core 0.10.0, act-rules 0.8.6) |

3. Draw the samples with scripts 00 and 29. `Results/pilot.csv` lists the pilot battles that they leave out.
4. Write the source files with script 01 to `<work>/build/main` and `<work>/build/holdout`. Build the main sample with `02_build.mjs`; script 28 builds the new websites.
5. Run the audits of the main sample (03), the pixel checks (10, 11, 14) and the reloads (19).
6. Run all engines and the contrast of all visible text on both samples: `python Code/28_run_full.py <work> Results`. It can be stopped and started again.
7. Scripts 04, 12, 24, 31 and 32 test the engines and the pixel measurement on pages with known answers.

Script 40 visits public home pages and obeys `robots.txt`. Script 43 tests the same code with made-up websites on the local computer.

</details>

<details>
<summary><b>What is not included, and why</b></summary>

| Left out | Reason | Affected scripts |
|---|---|---|
| Websites built by the models, and pictures of their text | They are under the terms of the model providers | 02, 03, 06, 11, 14, 19, 27, 38 and 49 need a new build |
| Names of the public home pages, the order of visits, their records and the table with one row per page | No visited website is named, and the order would reveal the names | 41, 42, 53 |
| Single answers of the raters | Only summaries are shared. They use the codes R1 to R8 and hold no personal data | 37 (`analyse`), 45, the last table of 59 |
| Design documents of the check by people | Their hashes are in `human_freeze_hashes.txt`; the kit and the analysis are in `Code/` | none |

The hash files also list these files, and some older states of scripts and figures. Local folder names in the build logs are replaced by `<work>`, so the hash of `build_log_first_pass.jsonl` in `run_hashes.txt` does not match.

</details>

<details>
<summary><b>Known differences between the two counts</b></summary>

Scripts 08, 17, 47, 56 and 60 are second counts that share no code with the analyses. Script 47 finds 152 of 154 values equal for the new battles and for the strict sample, and script 60 finds 627 of 629. The differences come from one battle: the fixed rule mapping does not recognise two messages of HTML_CodeSniffer, so the recount gives 132 where the fixed script gives 133. The results use the fixed script. `reproduce.py` accepts these lines only if they equal the stored logs `full_verify.txt`, `scope_recount_main.txt` and `scope_recount_holdout.txt`.

</details>

## Data source

The battles come from [ArenaWebdevPreferences](https://huggingface.co/datasets/lmarena-ai/arena-webdev-preferences) (Chi et al., [Interaction-as-a-Judge](https://arxiv.org/abs/2610.17895), 2026), which licenses its prompts under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This repository holds battle ids, categories, model names and a shortened hash of each prompt. It does not hold the prompts or the websites.

## Licence

The code is under the [MIT licence](LICENSE): use it and change it, and keep the copyright notice.
