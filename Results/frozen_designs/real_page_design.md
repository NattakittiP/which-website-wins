# Contrast reports on public home pages outside the platform

Status: `designed`. Scope: a plan and the scripts for measuring 100 public home pages. The scripts pass a test with made-up websites and a trial on five public pages that cannot be in the sample. No page of the sample has been visited. The plan is binding from the moment its hash and the hashes of the scripts are written in `Results/public_freeze_hashes.txt`, before the first visit to the sample.

## 1. Purpose of this phase

Every website in the study comes from one platform and uses React with Tailwind CSS 4. This phase asks whether the engines also lose contrast failures on ordinary public pages when text has a colour that the browser does not return as `rgb()`.

It tests the mechanism (RQ2) and the coverage against pixels (RQ3). It does not test the choice between two websites (RQ1), because public pages do not come in pairs that answer the same request.

## 2. Design

**Why a random sample of 100 pages is not enough.** A study of the CSS of home pages in 2026 reports `oklch()` on 1.89% of them (https://www.projectwallace.com/the-css-selection/2026, colour table, read through a page summary; the article names two different sample sizes). About two pages in a random hundred would use it. The plan therefore has two parts of 50 pages, and they are never pooled.

| Part | How pages enter | What it answers |
|---|---|---|
| R, random | The first 50 usable pages in the random order | How common such colours and low contrast are on popular pages |
| M, modern colours | The next 50 usable pages in the same order that have a text or background colour outside `rgb()` on at least 10% of their visible text elements | What the engines do with such text |

**List.** The Tranco list of one day, with its permanent ID in the paper (https://tranco-list.eu). Ranks 1 to 100,000 are put in random order with seed 20270616. Tranco states no licence of its own; two of its sources allow non-commercial use or sharing under the same terms only, so the list is not redistributed. The list used is WNVV9 (https://tranco-list.eu/list/WNVV9), downloaded on 31 December 2026.

**Stopping rule.** The visits end when both parts are full, at the latest after place 8,000 of the order. If fewer than 30 pages qualify, part M is reported without tests. The limit of 8,000 follows from the share above: if 1.89% of the pages use `oklch()`, if six in ten places give a usable page and if half of the pages with `oklch()` use it on enough text, then 8,000 places give about 45 pages for part M, and 2,500 would give about 14. The last two shares are assumptions.

**The choice of pages looks at no result.** A page enters by its answer, its address, its words, its number of text elements and its colours. These are read before the first engine runs. Which page belongs to which part depends on the order alone, and the speed of a page or of a worker has no influence.

**No page twice.** A page is left out if an earlier page of the order has the same listed domain after forwarding, the same name under another ending (such as `.com` and `.de`), or the same words without digits. Pages for trying out the scripts come from ranks above 100,000 and cannot be in the sample.

**A page is usable** if it answers with a normal page, has at least 20 visible text elements and is no block page, captcha, parked domain or adult site. The rules are word lists and limits in `reasonAgainst` of `Code/39_public_measure.cjs`. Unusable pages are counted by reason and replaced by the next in order. The reason is recorded before any engine runs. A usable page whose measurement fails in both visits is counted as "loaded, but not measured" and replaced. A page on which one engine gives no answer stays, and is missing for that engine only.

**Conduct of the visits.**

- One visit to the public home page, at most one repeat after a failure: `http://www.` in front of the name if the first address does not answer, the same address if the measurement failed. No crawl, no login, no form, no click. In a rare case a page is seen without engines and turns out to belong to part R; it is then visited once more.
- `robots.txt` is read first, with the rules of RFC 9309 for programs without a name. A page that it excludes is not visited, nor one whose `robots.txt` answers with a server error.
- Consent banners stay as they are. Nothing is accepted for anyone. If a banner covers the page, its text is measured like any other text and the page is marked, also if the banner sits in an open shadow root.
- No protection against automated visits is bypassed. The browser runs with its sandbox in a fresh profile, names itself as an automated Chrome, refuses downloads and closes second windows. `localhost` and private IP addresses named in a page are not opened.
- Only numbers are kept, besides the final address and a hash of the words, which stay on the computer of the author. Pictures are held in memory only. The paper names no website.

## 3. Definitions and tests

For page $i$ and engine $e$, $s_{ie}$ is the number of text elements that the engine fails for contrast as shipped, and $g_{ie}$ the number after all colours were rewritten as `rgb()` in the same visit. Then the original colours are put back and the engine counts once more, $s'_{ie}$. Public pages change by themselves, for example through advertisements and moving pictures. The direction is therefore

$$d_{ie}=\begin{cases}+1&g_{ie}>\max(s_{ie},s'_{ie})\\-1&g_{ie}<\min(s_{ie},s'_{ie})\\0&\text{otherwise.}\end{cases}$$

For E3 only failures on text below the limit in the pixels are counted, on pages that have such text. The text below the limit is the same set for all three counts, so the direction of the count is the direction of the share.

| Prediction, part M | Test |
|---|---|
| E1: IBM reports more contrast failures once colours are `rgb()` | exact sign test on pages with $d\ne 0$ |
| E2: HTML_CodeSniffer reports more | same |
| E3: IBM finds a larger share of the text that is below the limit in the pixels | same |

The three tests are two-sided at 0.05 with the Holm correction. With 50 pages that change, the strictest step needs 34 in one direction; its power is 0.9017 if three quarters of such pages change in that direction. With 30 pages it needs 22 and the power is 0.6736.

Reported without a test: the share of pages in part R with such colours and with text below the limit, with Wilson intervals; all engines on both parts with the share of their failures that the pixels support and the share of the low-contrast text that they find, with intervals from 5,000 draws of whole pages; the share of pages on which a count changes between $s$ and $s'$; pages with a large consent banner; pages with style sheets that Alfa cannot read.

## 4. Implementation

`Code/27_full_measure.cjs` measures one website in one visit with five engines, both colour arms and pixels. It is frozen. `Code/39_public_measure.cjs` loads its source and replaces six named passages, and one in the start script of `Code/03_audit.cjs`. If one of them is not found exactly once, the script stops. The differences are:

| Now | For public pages |
|---|---|
| Page served from a local file, network closed | Network open for the page and its resources |
| Images replaced by a neutral picture | Original images |
| Date and random numbers fixed | Real date, random numbers of the page |
| Shipped colours, then `rgb()` | Shipped colours, `rgb()`, shipped colours again |
| Engines start 1.5 s after loading | Same wait after loading; after 30 s of loading the page is measured as it is and marked |
| All style sheets readable | Sheets from other hosts cannot be read or edited by Alfa, so its diagnostic arm is left out and such pages are counted |

| Script | Task |
|---|---|
| `Code/public_rules.py` | Limits, choice of pages, direction of a change |
| `Code/39_public_measure.cjs` | Visit and measurement of one page |
| `Code/40_public_run.py` | List, random order, workers, progress, records |
| `Code/41_public_analyse.py` | Flow, shares, tests, engines |
| `Code/42_public_recount.py` | Second count of the choice and the tests with no shared code |
| `Code/43_public_selftest.py` | Test with made-up websites, no public page |

Order of work, from the project folder: `run_public.cmd test`; after `run_full.cmd` has finished `run_public.cmd trial`, which asks for consent, downloads the list and measures five pages outside the sample; hashes of plan, scripts, list and order in `Results/public_freeze_hashes.txt`; `run_public.cmd run`, which refuses to start without matching hashes and asks for consent again.

**Time.** In the trial a full measurement took 50 to 59 seconds, a page that was excluded after loading 11 seconds and a page excluded by `robots.txt` 1 second. If a visit without a full measurement takes about 10 seconds and four run at a time, 8,000 visits take between five and six hours. The full measurements of 100 pages add about half an hour.

## 5. Results

None.

## 6. Integrity and verification

**Test with made-up websites** (`Code/43_public_selftest.py`, no public page). A proxy on the same computer answers for 26 names. Every check passes:

- Reasons for exclusion: `robots.txt`, no answer, refusal, challenge page, parked domain, adult mark, too little text, no HTML page, server error, copy of an earlier page, same name under another ending.
- A page that answers only with `www.`, a page that never finishes loading, a page that forwards by script and a page with a dialog, a second window, a consent banner and a style sheet from another host are measured.
- On a page with 18 low-contrast sentences of 24, the pixels find 18. IBM and HTML_CodeSniffer report 18 with `rgb()` colours, 0 with `oklch()`, 18 after the rewriting and 0 again after the colours are put back.
- Text that a banner covers at every scroll position is counted as not measured.
- The choice of pages stays the same when the engine results in the records are replaced.
- No home page is opened more than twice, excluded ones never, and a new start visits nothing again.
- Analysis and recount agree on 20 random sets of 260 records. In the 6 sets with an effect 18 of 18 tests are supported, in the 14 sets without one 1 of 42.
- The run refuses scripts that differ from their hashes.
- The records hold no words of a page, and the result files hold no address.

**Trial on 31 December 2026** (`run_public.cmd trial`, started by the author; `Results/raw/public_trial_records.jsonl.gz`). Five pages with ranks above 100,000: three were measured, one was excluded by its `robots.txt` and one as an adult site. All five engines gave an answer on the three pages, with no error, and 284 of 306 text elements were measured in the pixels. The browser was Chrome 158.0.8127.110, the version of the full measurement. A second drawing from the downloaded list gives the stored order. Analysis and recount ran on the trial records and agree. The numbers of the trial enter no result.

**Change after the trial.** On one page a consent element was present and the page was not marked. Whether the banner was visible is not known, but the check did not look into shadow roots and would have missed it there. The check in `Code/39_public_measure.cjs` now does, and the made-up websites include such a banner. The mark is descriptive; it decides neither the choice of pages nor a test. All 55 checks of the self-test pass with the changed script.

Planned: hashes of plan, scripts, list and order before the first visit to the sample; a record of every visit with time, reason for exclusion and hash of the page source; the recount. Public pages change, so the visits cannot be repeated exactly.

## 7. Interpretation (phase-local)

If E1 and E2 are supported, the loss of reports is a property of the engines and the colour notation, and is not limited to the platform. If they are not supported, the paper keeps its present limit and reports the outcome. Part R shows how much this matters today: a low share there means that the problem is concentrated in recent tools.

## 8. What this does not establish

- Nothing about the choice between two websites.
- Nothing about pages behind the home page, about phones, or about pages that refuse automated browsers.
- Part M is chosen for its colours. Its shares do not describe the web.
- The page with `rgb()` colours is always measured between the two counts of the unchanged page. A change of the page that comes and goes at that moment would look like an effect of the colours.
- The word lists for block pages, parked domains and adult sites are mostly English. Some such pages in other languages can stay in the sample, if they have at least 20 text elements.
- Text inside shadow roots is not among the counted text elements, so nothing is said about it.
- Pixels judge contrast only, and no person takes part.

## 9. Evidence

`Code/27_full_measure.cjs`, the scripts of section 4, `Docs/Supplementary/Supplementary_full-measurement-and-heldout.md`. External: https://tranco-list.eu, https://tranco-list.eu/methodology, https://www.rfc-editor.org/rfc/rfc9309, https://www.projectwallace.com/the-css-selection/2026. For comparison, WebAIM found low-contrast text on 83.9% of a million home pages in February 2026 with a list derived from Tranco (https://webaim.org/projects/million/).
