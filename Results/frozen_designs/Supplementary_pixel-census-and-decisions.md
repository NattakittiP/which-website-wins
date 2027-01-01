# Rendered-pixel census of contrast failures and its effect on decisions

Status: `designed`. Scope: every element on the 1,640 analysed sites that any of the three engines fails for contrast, and the 820 battles they belong to; desktop reference load, scrolled state.

## 1. Purpose of this phase

The sampled check in `Supplementary_pixel-contrast-check.md` compares engines on elements where they disagree. This phase measures all reported elements, so that a pixel-based count exists for each website. It asks three questions.

1. How many of each engine's contrast failures does the rendered picture support, and how many supported failures does each engine leave out?
2. How often does a decision based on one engine favour the website with more supported failures, with colours as shipped and with colours as rgb?
3. How much low-contrast text does no engine report?

**Timing of the rules.** This phase was designed after the main results were known and while the sampled check was being measured, before any result of that check was read. The sites, measurement, estimates and tests below were fixed with hashes in `Results/pixel_freeze_hashes.txt` before any site of this phase was measured. The scripts were developed on pilot battles that are not in the main sample.

## 2. Design / configuration

**Elements.** On each site all three engines run once with colours as shipped and once with colours as rgb, in the same load and in the engine order of the main run. Every element that at least one engine fails for contrast in at least one of the two runs is measured.

**Unreported text.** On both websites of 100 randomly chosen battles (seed 20270616), up to 300 other elements with visible text of their own are measured as well, in a fixed random order. They are weighted back to all such elements of the site.

**Measurement.** The functions, classes and thresholds are those of `Supplementary_pixel-contrast-check.md`, section 3. The one difference is a wait of 120 ms after scrolling, 400 ms after a repeated attempt.

## 3. Definitions and equations

For site $s$, let $F_s$ be the measured elements reported by any engine and $b_{sj}=1$ if element $j$ is below its threshold and not on a disabled control. The pixel reference is the count

$$c_s=\sum_{j\in F_s} b_{sj}$$

and it prefers the website of a battle with the smaller $c_s$. An engine prefers the website with fewer contrast failures. The two are **opposite** when both have a preference and the preferences differ. Two simple combinations of engines are treated in the same way: a failure reported by any engine, and a failure reported by at least two.

The cost of a rule is the number of extra supported failures on the website it prefers, compared with the better website of the battle. A tie of the rule counts as the mean of both websites.

**Change with colours as rgb.** For each engine, the share of opposite decisions as shipped minus the share as rgb, on the same battles, with an exact McNemar test and Holm's correction over the three engines. This is the confirmatory comparison of this phase. All other quantities are descriptive.

**Intervals.** 95% percentile intervals from 2,000 resamples of prompts.

**Sensitivity.** Elements that could not be measured counted as below; without elements near the threshold or with mixed backgrounds; without elements under an endless animation; and, on the 100 battles, a reference that also contains the weighted count of unreported text.

**Limit of the reference.** $c_s$ contains only failures that some engine reports. The 100 battles show how much this leaves out.
