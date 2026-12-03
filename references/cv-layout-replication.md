# CV layout replication: matching a source document's exact visual design

Used when the user asks for a tailored CV that must look like the original
("same layout as his", "same page count") rather than a generic template.

## 1. Extract the concrete visual spec from the original

Render the source PDF and read it with vision, don't guess the layout from
the text alone:

```python
pypdfium2.PdfDocument(path)[0].render(scale=2.5).to_pil()
```
Then `vision_analyze` the PNG for: fonts, alignment, column structure,
section-header styling (letter spacing, bold, rule lines), how a title and a
date share one line, link colors, bullet/indent style, margins.

## 2. Build with a direct python-docx script, not the generic JSON spec

The `microsoft-office` skill's `docx_create.py` JSON spec has no paragraph
alignment, borders, tab stops, or per-run color/size — it cannot reproduce a
centered header block, a right-aligned date sharing a line with a bold
title, or a horizontal rule under a section heading. Use direct
`python-docx` calls instead:

- `paragraph_format.alignment` for centering/right-alignment.
- `paragraph_format.tab_stops.add_tab_stop(Mm(x), WD_TAB_ALIGNMENT.RIGHT)`
  for a title+date sharing one line.
- A raw OOXML `w:pBdr`/`w:bottom` element for a rule line under a heading
  (no python-docx wrapper for this — build the `OxmlElement` directly and
  append it to the paragraph's `pPr`).

## 3. Verify page count against the original, not just structural XML

A correct-looking XML tree can still overflow to an extra page. Use the
`microsoft-office` skill's Word-COM fallback (`doc.ComputeStatistics(2)`) for
an exact page count, and render the result the same way as step 1 for a
visual side-by-side check.

If it overflows by a line or two, tighten margins/spacing iteratively
(section header space_before/after, bullet spacing, line spacing) and
re-check the page count each time — small per-element trims often need
several rounds before they clear a page boundary. Don't guess at one big
margin cut; iterate.
