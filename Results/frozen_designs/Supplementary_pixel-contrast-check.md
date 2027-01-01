# Rendered-pixel check of contrast failures

Status: `designed`. Scope: elements on the 1,640 analysed sites where the three engines disagree about text contrast, desktop reference load, scrolled state.

## 1. Purpose of this phase

The main run shows that engines disagree about contrast. It does not show which engine matches the page a reader sees. This phase measures the contrast of sampled text from the rendered picture and compares it with each engine's failures.

**Timing of the rules.** This phase was designed after the main results were known, at the author's request, so it is not part of the frozen protocol. Its sample, measurement, classes and estimates were fixed, with hashes in `Results/pixel_freeze_hashes.txt`, before any element of the main sample was measured. The method was developed on the separate pilot sites.

## 2. Design / configuration

**Frame.** Every element that at least one engine fails for contrast, taken from the saved audit records, once with colours as shipped and once with colours as rgb. A stratum is the set of engines that fail the element: axe-core only, IBM only, HTML_CodeSniffer only, each pair, or all three. "Does not fail" includes a pass, a needs-review result and no result.

**Control.** Elements that axe-core and IBM both pass and HTML_CodeSniffer does not fail.

**Sample.** 150 elements at random from each of the 8 strata in each colour arm, 2,400 in total on 764 sites (`Results/pixel_sample.csv`, seed 20270616).

**Load.** Each page is loaded and audited again with the code of `Code/03_audit.cjs`, so that element numbers match the saved records. An element is used only if its tag and the set of failing engines are the same in the new load. The rgb rewrite is then undone, so both arms are measured on the colours as shipped.

## 3. Definitions and equations

Finite animations are finished, endless ones are paused and script-driven frames are held. The element is scrolled to the middle of the window and five pictures are taken at 4 device pixels per CSS pixel: as shipped, own text black, own text white, own text removed, and as shipped again. For pixel $x$ inside the element's own text boxes the glyph coverage is

$$c(x)=\frac{1}{3\cdot 255}\sum_{k\in\{R,G,B\}}\big(W_k(x)-K_k(x)\big)$$

where $W$ and $K$ are the pictures with white and black text. Pixels with $c(x)\ge 0.99\max c$ are fully covered. There the shipped picture $A$ gives the text colour and the picture without text $T$ gives the background, including gradients, transparency and layers. The contrast is the WCAG ratio with relative luminance $L$:

$$r(x)=\frac{\max(L(A(x)),L(T(x)))+0.05}{\min(L(A(x)),L(T(x)))+0.05}$$

The element's value is the median of $r(x)$. The threshold is 3 for text of at least 24 px, or at least 18.66 px and bold, and 4.5 otherwise. Worked example: `#777777` on white gives 4.4781 and is below 4.5; `#767676` gives 4.5422 and is not.

| Class | Rule |
|---|---|
| Below | median ratio under the threshold, control not disabled |
| Exempt | median ratio under the threshold on a disabled control or its label, which WCAG 1.4.3 leaves out |
| Above | median ratio at or over the threshold |
| Not measured | no text of its own, no visible glyph pixel, glyph that ignores text colour (emoji), no fully covered pixel, or a picture that changes between the first and last shot after 3 tries |

**Estimates.** Strata are weighted by their size $N_h$ in the frame. For engine $e$, with $b_h$, $a_h$ and $x_h$ the shares of relocated elements in stratum $h$ that are below, above and exempt:

$$\text{confirmed}_e=\frac{\sum_{h\ni e}N_h b_h}{\sum_{h\ni e}N_h(b_h+a_h+x_h)},\qquad \text{found}_e=\frac{\sum_{h\ni e}N_h b_h}{\sum_{h}N_h b_h}$$

"Confirmed" is the share of an engine's measured failures that the pixels support. "Found" is the engine's share of all supported failures reported by any of the three engines; failures that all three miss are outside it. For a pair of engines, the pixels side with the engine that fails the element if its class is below, and with the other engine if it is above or exempt.

**Intervals.** 95% percentile intervals from 2,000 resamples of sites, with stratum sizes fixed. When every element of a stratum has the same class the interval has no width and says nothing about sampling error; the exact binomial interval is given instead and ignores clustering. No hypothesis test is made.

**Sensitivity.** Repeated without elements whose 5th and 95th percentile ratios lie on different sides of the threshold or whose median is within 0.1 of it, and without elements under an endless animation.
