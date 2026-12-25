---
name: zero-door-figures
description: 'Use when making, changing or judging a ZERO DOOR figure or chart for the paper, Word report, slides or poster: "vẽ hình", "vẽ biểu đồ", "hình xấu", "phèn", "nhìn AI".'
---

# Figures

Goal: a figure that would pass in a good conference paper. The first set (24/12/2026) was rejected as generic.
Causes: no reference figure was opened, a web dashboard style was used in print, nobody asked what each
figure had to prove, and only the numbers were checked. For print these rules win over a general chart skill.

## Before drawing

1. Write one sentence per figure: "The reader must see that ...". No sentence, no figure; use a table or the text.
2. Open two or three figures of the same kind in strong papers and look at them. Starting points:
   [XRP](https://www.usenix.org/system/files/osdi22-zhong_1.pdf) (OSDI 2022),
   [Autothrottle](https://www.usenix.org/system/files/nsdi24-wang-zibo.pdf) (NSDI 2024), the
   [Nature figure guide](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/) and
   [Weissgerber 2015](https://pubmed.ncbi.nlm.nih.gov/25901488/) on small samples. Good figures are plain.
   Do not download files without approval, and never copy a figure.
3. Choose the form from the sentence, not from habit:

| To show | Form |
|---|---|
| Paired change, few pairs | One line per pair, B1 to B2; mark the pairs that go the other way |
| Where a difference comes from | Waterfall of the means, next to every pair per stage |
| Parts of each run, order or a limit | Stacked bars split into panels, total in a column, dashed limit line |
| How the system works | Right-angled diagram; shade only the part that changes |

   With a small sample show every point. A bar of means alone hides the finding.

## Drawing

- Draw at the printed width and insert at 100%. Paper text width is 6.14 in; measure it again for another document.
- Arial 7.5 to 8.5 pt at final size, PNG at 600 dpi. Slides and posters need larger text: redraw, do not stretch.
- Axis ticks, a name and the unit in brackets. No grid, top or right frame, shadow, gradient, icon or rounded box.
- Two or three colours with a fixed meaning in all figures, from the Wong palette, grey for the rest. Add a second cue
  (dash, hollow marker, label) so that it also reads in grey print.
- Panels (a), (b) with short titles. Vietnamese labels, decimal comma, real minus sign.
- One script and one set of style constants for all figures. Start from
  `docs/de-tai/3_BAN_DANG_LAM/bai_tap_chi/nguon/figs.py` (local only) and read the data from the closed dataset. Never type in results,
  invent points, or mix studies. Zero-based bars; one y scale per panel.

## Check by looking

1. Open each PNG, then the page in the final PDF at reading size. Look for text outside its box, labels on labels,
   numbers on lines and crowded ticks. The first redraw had all four.
2. Cover the caption: is the sentence from step 1 still visible? If not, change the form, not the colours.
3. Put it beside the reference figures. If it looks like a dashboard or a default chart, redraw before showing it.
4. Caption and text match the panels, and post hoc analysis is labelled. Then run the number checks (verify skill).
5. Tell Hoang what changed and why. When Hoang corrects a figure, add the lesson here in one line.
