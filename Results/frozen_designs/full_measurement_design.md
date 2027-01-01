# Full text measurement, two further engines and a held-out sample

Status: `designed`. Scope: one run that measures the rendered contrast of every visible text element on every website, with five audit engines and the accessible names that the browser computes, on the main sample and on battles that were never used before. The analysis script, the predictions and the decision rules below were written and hashed before the run started (`Results/full_freeze_hashes.txt`).

## 1. Purpose of this phase

Each part answers one objection that the completed phases leave open.

| Objection | What this phase adds |
|---|---|
| The pixel reference is built from elements that some engine fails, and all text was measured on 99 battles only | Every visible text element is measured on every website, whatever the engines say |
| The colour findings were formulated after the results were known | The predictions are fixed first and tested on 2,040 battles that were never built, audited or looked at |
| Three engines may be an arbitrary choice | Alfa 0.121.0 and QualWeb (`@qualweb/act-rules` 0.8.6) run on the same loads |
| Only contrast has a reference outside the engines | Names of buttons, links, form fields and images are compared with the accessibility tree of the browser |
| The pixel method itself could be wrong | Contrast is also calculated from the style sheet for plain cases, a random share is measured twice, and the known-answer page is repeated |
| The WCAG 2 formula is disputed | The same measured colours are scored with APCA |
| Teams use the Lighthouse score, not a count | The score is calculated from the axe-core outcomes and compared with the count |

## 2. Design / configuration

**Samples.** The main sample is the one in `Supplementary_data-and-build.md`: 853 planned battles, of which 820 were analysed. The held-out sample applies every rule of `Code/00_sample.py` except the last, which keeps battles whose two models are both among the 24 most frequent. That leaves 2,040 battles, 4,080 websites, 1,820 prompts and 70 models, 46 of them absent from the main sample (`Results/holdout_sample.csv`). 193 of these battles share a prompt with the main sample. The primary held-out analysis uses the 1,847 battles with other prompts. The vote column is not read.

**One load per website.** Desktop viewport 1280 by 800, light scheme, fixed clock, fixed random numbers and the network rules of the main run. The steps are, in this order:

1. axe-core, IBM and HTML_CodeSniffer in the state after load;
2. a scroll through the page, then the same three engines again;
3. computed colours rewritten as `rgb()`, the three engines a third time, and the original styles restored;
4. the accessibility tree of the browser;
5. Alfa and QualWeb;
6. the pixel measurement of all visible text;
7. Alfa once more, after at-rules of kinds that it does not know have been deleted.

The two new engines run after the three main ones, so they cannot change what those see.

**Pixel measurement.** An element is measured from five pictures at four times the normal scale, exactly as in `Supplementary_pixel-contrast-check.md`. Pictures are taken once for all elements that are fully in view and do not overlap each other. An element is measured alone, with the earlier procedure, when the group measurement gives no value, when its median ratio lies within 0.25 of the threshold, when the 5th and 95th percentiles lie on different sides of the threshold, or when it has clipped text, is a form field or does not fit in the window. Moving text that is out of its frame gets up to three attempts. A fixed random 3% of the group measurements is repeated alone.

**Order and failures.** Battles are visited in an order fixed by a hash, so a stopped run is a random part of the sample. A website gets two attempts. Websites that fail both are listed in `full_<set>_flow.json`, and their battles leave the analysis.

## 3. Definitions and equations

Let $b_{sj}=1$ if visible text element $j$ of website $s$ has a measured ratio below its WCAG 1.4.3 threshold and is not disabled. The reference count and decision are

$$c_s=\sum_{j\in V_s} b_{sj},\qquad d_c(i)=\operatorname{sign}\big(c_{i_b}-c_{i_a}\big)$$

where $V_s$ is the set of all visible text elements. For an engine with count $n_s$, $d_e(i)$ is defined in the same way, and the engine contradicts the pixels when $d_e(i)\,d_c(i)=-1$.

**Primary quantities.** The change in the share of battles that contradict the pixels when colours are given as `rgb()`, for IBM and for HTML_CodeSniffer; the change in the share of equal decisions when Alfa keeps the style sheet; and, on the held-out sample, the change in the share of reversals between engine pairs on the five shared checks. Each change is tested with an exact McNemar test. Intervals are 95% percentile intervals from 2,000 resamples of prompts, seed 20270616.

**Predictions, fixed before the run.**

| Prediction | Main sample | Held-out sample |
|---|---|---|
| IBM contradicts the pixels less often once it reads the colours | tested | tested |
| HTML_CodeSniffer contradicts the pixels more often once it reads the colours | tested | tested |
| Alfa agrees with the pixels more often once it keeps the style sheet | tested | tested |
| IBM and HTML_CodeSniffer reverse each other more often once both read the colours | known already | tested |
| axe-core and IBM reverse each other less often once IBM reads the colours | known already | tested |

A prediction counts as supported when the Holm-adjusted p-value within its sample is below 0.05 and the direction is as stated. In the main sample the test uses only battles whose text had not all been measured before. The choice of engine counts as larger than ordinary reloads when the lower limit of the reversal rate is above 0.0124, the upper exact 95% limit of the axe-core reload rate in the main sample.

**Sensitivity analyses, fixed before the run.** Elements that could not be measured counted as failures; elements near the threshold or with mixed ratios left out; elements hidden from assistive technology, pictographs and moving elements left out; each combination of colour, background and size counted once; failing share in place of failing count; engine counts with "needs review" included; and an APCA criterion of 60, or 45 for large text.

**Lighthouse score.** With $w_r$ the weights of Lighthouse 13.9.1 (`Code/lighthouse-weights.json`), the score is $100\sum_r w_r\,[r\text{ not failed}]/\sum_r w_r$ over the axe-core rules that apply to the page. It is an approximation, because Lighthouse loads and throttles the page in its own way.

## 4. Implementation

| Step | Command | Output |
|---|---|---|
| Held-out sample | `python Code/29_holdout_sample.py <parquet> Code/build-package.json <pilot.csv> Results/sample.csv Results/holdout_sample.csv` | `Results/holdout_sample.csv` |
| Extract | `python Code/01_extract_sites.py <parquet> <workdir>/build/holdout Results/holdout_sample.csv` | 4,080 source folders |
| Build, measure, pack | `run_full.cmd`, which calls `Code/28_run_full.py` and `Code/27_full_measure.cjs` | `Results/raw/full_main_records.jsonl.gz`, `Results/raw/full_holdout_records.jsonl.gz` |
| Analyse | `python Code/30_full_analyse.py <records> <sample> main or holdout Results Results/census_sites.csv` | `Results/full_<set>_*.csv` |

Package versions of the two further engines are in `Code/engines-extra-package.json` and `Code/engines-extra-lock.json`.

## 5. Results

The run has not taken place. The checks that were made to accept the method are in section 6.

## 6. Integrity and verification

**Agreement with the earlier measurement (diagnostic).** 24 websites of the main sample, 18 of them with all text measured in the pixel census, went through the full script. It measured 2,179 text elements, 1,806 of them in a group. 1,554 elements also have an earlier single measurement from another load. Each is placed in one of three classes: above the threshold, below it, or not measured.

| Measured now | Compared | Same class as the earlier single measurement | Share |
|---|---|---|---|
| in a group | 1,258 | 1,249 | 0.9928 |
| alone | 296 | 288 | 0.9730 |

For comparison, two single measurements of the same element agreed for 1,580 of 1,634 elements (0.9670) in the pixel census. The group result therefore differs from the earlier value no more often than a repeated single measurement does. The two groups contain different elements, because hard cases are always measured alone, so the shares do not rank the two procedures. The elements chosen for a second, single measurement in the same load kept their class in 54 of 54 cases. The calculation from the style sheet gave the same class for 1,604 of 1,609 elements. The websites and the output are in `Results/full_pilot_agreement.txt` and `Results/raw/full_pilot_records.jsonl.gz`. The pilot was used to choose the number of parallel workers and to correct the script. No held-out website was opened for it.

**Known-answer page.** The page of `Code/12_pixel_fixtures.py` goes through the full script. All 14 visible text elements give the expected value or the expected reason, 6 of them in a group and 8 alone (`Results/full_fixture_check.txt`).

**Notation page for five engines.** 44 cells combine 11 ways to write a colour with text or background and with a true pass or fail. The colours are written as plain values in custom properties, as Tailwind 4 writes them. The page is audited seven times: without an extra rule, and with one additional at-rule in the same style sheet (`Results/notation_five_engines.csv`).

| Engine | Failures missed of 22, no extra rule | False failures of 22 | Failures missed of 22 with `@property`, `@container` or `@starting-style` |
|---|---|---|---|
| axe-core 4.14.1 | 0 | 0 | 0 |
| IBM | 14 | 7 | 14 |
| HTML_CodeSniffer | 16 | 0 | 16 |
| Alfa 0.121.0 | 0 | 0 | 22 |
| QualWeb act-rules 0.8.6 | 0 | 0 | 0 |

`@layer`, `@supports` and `@media` do not change the outcome of any engine. The source of Alfa (`alfa-dom`, function `toSheet`) empties a style sheet when a rule of an unknown kind raises an error. Its issue tracker describes the same mechanism for `@container` (https://github.com/Siteimprove/alfa/issues/2188, open on 29 December 2026). Tailwind 4 writes `@property` rules into its output.

## 7. Interpretation (phase-local)

The two checks support the use of the group measurement and show that reading a modern colour is not the only way in which a current engine can fail: Alfa understands every notation on the page and still reports no contrast failure when one unknown at-rule is present. How often this happens on real websites, and whether it changes decisions, is what the run measures.

## 8. What this does not establish

- The held-out battles come from the same platform, the same period and the same build procedure. Support there says nothing about other platforms or frameworks.
- 193 held-out battles share a prompt with the main sample. They are left out of the primary held-out analysis and appear only in the analysis of all battles.
- Pixels show the contrast that is displayed. They do not show whether a person can read or use the page. No people took part.
- The accessibility tree tells whether a name exists. It does not tell whether the name is useful.
- Alfa with deleted rules is a diagnostic arm. It is not a product that anyone can use.

## 9. Evidence

- `Results/holdout_sample.csv`, `Results/full_freeze_hashes.txt`
- `Results/full_fixture_check.txt`, `Results/notation_five_engines.csv`, `Results/full_pilot_agreement.txt`
- `Code/27_full_measure.cjs`, `Code/28_run_full.py`, `Code/29_holdout_sample.py`, `Code/30_full_analyse.py`, `Code/31_five_engine_fixtures.cjs`, `Code/32_full_fixture_check.py`
