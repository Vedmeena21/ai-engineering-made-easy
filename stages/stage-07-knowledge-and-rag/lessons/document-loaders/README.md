# Document loaders

## The idea in a paragraph

A document loader takes a file, a page or a recording and turns it into something a pipeline can use later: a piece of text paired with metadata that says where that text came from. Whatever the source format, nearly every loader lands on this same shape, text plus metadata, because everything downstream (splitting the text into chunks, embedding it, searching it) needs clean, comparable input rather than a format's own internal representation. The hard part is not the shape. It is getting there. A real file was built for a person to look at, not for code to read back out. A PDF stores drawing instructions (put this character at this position on the page) rather than a stream of sentences. A scanned page is a photograph with no text inside it at all. An HTML page mixes the content you want with menus and scripts. A Word file has headings and tables that mean something to a reader and are just more characters to a parser that does not know to look for them. Loading a document is the step that absorbs that mess so the rest of a pipeline can assume the input is already clean.

## How it works

### Why plain text extraction is not enough

Three separate problems stack on top of each other, and one document can hit all three at once.

The first is that the text might not exist as text at all. A file can be "born digital," meaning the format stores actual character codes a program can read directly, or it can be an image of text: a scan, a photographed form, a fax. Only the first kind can be read off the file as it is. The second kind has to be recognized visually first, the same way a person reading a photo of a page has to look at shapes and decide what letters they are.

The second is that even when the text does exist, where it sits on the page does not tell you what order to read it in. A page with two newspaper-style columns stores every character at an x and y position, and a naive reader that works left to right across the whole width of the page picks up half of one column, then half of the other, then back again. The result reads like two unrelated articles chopped up and shuffled together, even though every individual word was extracted correctly.

The third is that structure a reader relies on without thinking about it, a heading, a table, a footnote, has no single way of being marked. One format marks a heading with a bigger font. Another uses a style name. A third has no marker at all and expects a human to notice. A loader has to work out what counts as a heading rather than read it off a label that might not exist.

### The two ways to get text out

Every loader solves "get the text out of this file" with one of two mechanisms, and knowing which one a tool is using explains most of what it gets wrong.

Text-layer extraction reads characters the file already stores as text. A born-digital PDF, a Word file, an HTML page: all of these already contain actual text, so the loader just reformats what is there. This is fast and needs no recognition model, because nothing has to be guessed. Its weakness is that it only sees what the format recorded as text. It cannot read inside an embedded image, and it tends to make a mess of layout the format was never designed to describe in reading order, such as two columns or a dense equation, because the file never recorded "read this block fully before that one." It only recorded where each character sits.

Optical character recognition, OCR, is the other mechanism, and it applies when there is no text layer to read: a scanned page, a photo of a document, a flattened page that is really just one big image. OCR treats the page as a picture and recognizes characters from pixels, the way a person reading the same photo would. It can recover text that text-layer extraction cannot reach at all, but it needs a trained recognition model, runs slower, can genuinely misread a character, and has to be told which language or languages to expect.

Because real documents mix both cases, a scanned cover page followed by pages with a real text layer, or a PDF with an embedded screenshot inside an otherwise normal page, a capable loader does not commit to one mechanism for an entire file. It looks at each page or region and sends text-bearing parts through direct extraction while sending image-only parts, or the whole page as a fallback, through OCR.

Unstructured, an open source parsing tool, names this choice directly: it offers separate partitioning strategies so a caller can pick fast text-layer extraction, a slower layout-aware model for pages with awkward structure, or OCR-only for pages with no text layer, rather than forcing one approach on every page in a batch.

### Keeping the structure, not just the characters

Getting the right characters in the right order is necessary, but it is not the whole job. A separate goal is holding on to the document's structure: which line is a heading rather than a sentence, which cells belong to the same table row, what order the sections run in, and what metadata describes each piece, which file it came from, which page, which section.

Tools differ in how far they go with this. The simplest loaders return one long string per document or per page, attaching only coarse metadata such as a file name and a page number. Headings and ordinary sentences come out at the same level, and nothing downstream can tell them apart unless something re-derives the difference later.

More capable tools classify every piece of extracted content into a type: a title, a paragraph, a list item, a table, a header, a footer, and keep that typing rather than collapsing everything into one string. Docling, a document-parsing project originally built at IBM Research, goes a step further and builds a full intermediate representation of the whole document, called a DoclingDocument, that tracks reading order, table shape and heading level before exporting the result to a clean format such as Markdown or JSON. Because a PDF has no explicit heading tag, Docling recovers heading level from secondary signals such as bookmark entries or a consistent font size rather than guessing from where a line sits on the page.

Metadata itself is not a side detail. It is what makes anything built on top of a loader traceable. Knowing which page, section or file a piece of text came from is what lets a later system point back to "page 14 of the handbook" instead of returning an answer with no way to check where it came from.

### Concrete ways this goes wrong

A few specific failures come up often enough to name directly, rather than a general warning that parsing is hard.

A two-column page can come out scrambled even though extraction technically succeeded, because reading left to right across the full width interleaves both columns' sentences. This is exactly the case layout-aware or OCR-based processing exists for, even on a page that already has a usable text layer, because a layout-blind read of that text layer cannot recover the right order on its own.

A scanned or image-only page returns nothing useful from text-layer extraction, sometimes literally nothing, sometimes a few stray characters from embedded metadata that have nothing to do with the page's content. Only OCR can recover anything real from it.

Mathematical notation gets flattened into meaningless fragments, because a PDF's internal format never records "this is a fraction" or "this is a matrix." It records a pile of individually positioned glyphs and lines. Extracting that as a flat character stream drops exactly the structure that made it a formula rather than a scattering of symbols. Nougat, a model built at Meta AI, exists specifically because of this gap: instead of reading an academic PDF's text layer at all, it treats each page as an image and produces markup directly, recovering formulas that text-layer extraction would have destroyed.

Parsing accuracy is also not one number. A parser that does well on a clean academic paper can do much worse on a handwritten note or a densely typeset newspaper page, because layout patterns, font variety and noise differ sharply between document kinds. OmniDocBench, a benchmark covering nine different document source types with detailed layout and attribute labels, was built specifically to score parsers category by category rather than with a single blended accuracy figure, because one average can hide a tool that is excellent on one kind of document and poor on another.

Last, the specific tool you pick today may not be the tool you are using in a year. LangChain's own documentation lists several named PDF loaders it has deprecated in favor of more general, partner-maintained loaders as the surrounding tooling consolidated around dedicated parsing services. Code that is written against one narrow, specific loader class risks a rewrite later for reasons that have nothing to do with the documents getting harder to read.

### What is settled and what is not

A loader's output being text plus metadata holds regardless of source format, and text-layer extraction and OCR being two different mechanisms with different strengths is not in dispute either; most real pipelines need both. Parsing quality genuinely is uneven across document types rather than a single number, and single-purpose, format-specific loaders really are being displaced by more general parsing layers as of the tooling in place through 2026.

Two things are still open rather than settled. How much structure-recovery belongs inside the loader versus a later pipeline stage is a design choice, not a fact: some tools treat loading as a thin "get text and light metadata out" step and push type classification elsewhere, others build a full structured representation as part of loading itself, and which is right depends on what the system built on top of it actually needs. Whether the long-run answer to hard layouts, math, multiple columns, dense tables, is better layout-aware extraction of existing structure, or models that skip text-layer extraction and go straight from a page image to markup, is also not settled; the evidence so far compares the two approaches on one narrow case, academic documents with heavy math, and does not establish a general winner.

### Common mistakes

Treating "I got some text out" as success without checking that the reading order is right is the most common one. A scrambled multi-column page can read fluently in places and nothing in the output format flags that it happened.

Assuming one strategy works for an entire collection of documents is another. Real collections mix born-digital files, scans and oddly laid-out pages. Picking one fixed strategy for all of them either wastes time running OCR on pages that never needed it, or quietly returns nothing useful for the pages that did.

Dropping metadata to keep "just the text" throws away something that costs almost nothing to keep and cannot be recovered once it is gone: a page number or section name is what lets a later answer be traced back to where it came from.

Hardcoding one specific loader class as if it were permanent ages badly, given how often single-purpose loaders in this space have already been retired.

Finally, trusting OCR output as an exact transcription rather than a recognition model's best guess from pixels means inheriting whatever error rate that model has, silently.

## A small version in code

The code in the `code/` folder needs only the Python standard library: no PDF reader, no OCR, no API key. It works on three hand-written strings that each stand in for one real loading problem, without touching a real file format. Of the three structural problems named earlier, heading detection and column-order scrambling get a working code demonstration here; the table-row problem is discussed in prose only and has no code counterpart in this toy version.

`clean_whitespace` collapses runs of blank lines and strips trailing spaces, as a separate step from anything structural:

```python
def clean_whitespace(text):
    """Collapse runs of blank lines down to one, and strip trailing
    spaces from every line. This removes noise only; it does not touch
    anything that carries meaning."""
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = []
    blank_run = 0
    for line in lines:
        if line == "":
            blank_run += 1
            if blank_run > 1:
                continue
        else:
            blank_run = 0
        cleaned.append(line)
    while cleaned and cleaned[0] == "":
        cleaned.pop(0)
    while cleaned and cleaned[-1] == "":
        cleaned.pop()
    return "\n".join(cleaned)
```

`detect_headings` classifies each line as a heading or body line using a small heuristic: a `#`-style marker with real text after it, or a short line where every letter is upper case. This is a toy stand-in for the real problem that different formats signal "this is a heading" in different ways, with no single flag to read:

```python
def detect_headings(lines):
    typed = []
    for line in lines:
        stripped = line.strip()
        if stripped == "":
            continue
        match = _MD_HEADING.match(stripped)
        if match:
            title = match.group(2).strip()
            if title:
                typed.append(("heading", title))
            else:
                typed.append(("body", stripped))
            continue
        letters = [c for c in stripped if c.isalpha()]
        looks_like_caps_heading = (
            bool(letters)
            and all(c.isupper() for c in letters)
            and len(stripped.split()) <= 10
        )
        if looks_like_caps_heading:
            typed.append(("heading", stripped))
        else:
            typed.append(("body", stripped))
    return typed
```

A bare `#` with nothing after it is treated as a malformed marker and kept as body text rather than silently dropped.

`fix_fake_columns` takes one line that is really two unrelated fragments glued together at a known character offset, and splits it into two separate lines. On a real page, finding that offset needs layout analysis; here it is given on purpose, so the function isolates what fixing reading order buys (two coherent lines) from the separate problem of detecting where the split should be:

```python
def fix_fake_columns(line, split_at):
    if split_at < 0 or split_at > len(line):
        raise ValueError("split_at is outside the line")
    left = line[:split_at].rstrip()
    right = line[split_at:].strip()
    return left, right
```

`load` ties the first two functions together: it cleans the text, detects headings, and groups each run of body lines under the heading that came before it, producing the same (text, metadata) shape every real loader is aiming for. That grouping is a loading-stage concern, deciding which body lines sit under which heading; it is distinct from text-splitting or chunking, a later pipeline stage that can still cut those same body lines into smaller pieces for embedding.

Running `python3 load_docs.py` prints a genuine before and after for three invented documents. The first is a Markdown-style string with headings and stray extra blank lines:

```text
--- doc_a: before (raw, noisy) ---
'# Shipping notes\n\n\n\n## Returns   \nItems can be sent back within 30 days.   \n\n\n## Damaged goods\nPhotograph the box before opening it.\n#\n'
--- doc_a: after (loaded chunks) ---
{'text': 'Shipping notes', 'metadata': {'source': 'doc_a', 'section': 'Shipping notes', 'kind': 'heading'}}
{'text': 'Returns', 'metadata': {'source': 'doc_a', 'section': 'Returns', 'kind': 'heading'}}
{'text': 'Items can be sent back within 30 days.', 'metadata': {'source': 'doc_a', 'section': 'Returns', 'kind': 'body'}}
{'text': 'Damaged goods', 'metadata': {'source': 'doc_a', 'section': 'Damaged goods', 'kind': 'heading'}}
{'text': 'Photograph the box before opening it. #', 'metadata': {'source': 'doc_a', 'section': 'Damaged goods', 'kind': 'body'}}
```

The stray blank lines collapse away, each heading becomes its own chunk, and the trailing bare `#` is kept as part of the body text under "Damaged goods" instead of being treated as a heading or silently dropped.

The second is a single line faking a two-column page, where reading left to right glues two unrelated sentences together:

```text
--- doc_b: before (one braided line) ---
'Battery life is long     Install the bracket first'
--- doc_b: after (reading order fixed) ---
left column:  'Battery life is long'
right column: 'Install the bracket first'
```

Given the split point, the two sentences separate cleanly into two readable lines instead of one garbled one.

The third has a heading signalled only by capital letters, standing in for a format with no explicit heading tag:

```text
--- doc_c: before (raw, caps heading) ---
'QUARTERLY SAFETY BRIEFING\nAll staff must attend the session.\nSign-in sheets are kept for two years.\n'
--- doc_c: after (loaded chunks) ---
{'text': 'QUARTERLY SAFETY BRIEFING', 'metadata': {'source': 'doc_c', 'section': 'QUARTERLY SAFETY BRIEFING', 'kind': 'heading'}}
{'text': 'All staff must attend the session. Sign-in sheets are kept for two years.', 'metadata': {'source': 'doc_c', 'section': 'QUARTERLY SAFETY BRIEFING', 'kind': 'body'}}
```

The all-caps line is correctly read as a heading even though it carries no markup telling the code so, and the two sentences after it are grouped together as one body chunk under that heading.

Across all three, the shape of the output never changes: a list of `{"text": ..., "metadata": {"source", "section", "kind"}}` entries. What a real loader adds on top is everything this toy version leaves out on purpose: finding where a real column split happens, telling a scanned image apart from a page that already has text, and recovering heading level from a font rather than from capitalization.

## Where it goes wrong

- Checking only that text came out, not that it reads in the right order. A scrambled two-column page can look like fluent prose and nothing in the output signals the scramble.
- Picking one extraction strategy for a whole batch of mixed documents instead of routing by page or region. A fixed choice either wastes time running OCR where it was not needed, or returns nothing where it was.
- Dropping page numbers, section names or source paths to save space. That information is nearly free to keep and cannot be reconstructed once it is gone.
- Writing code against one specific, narrow loader class as if it will stay available. Specific loaders in this space have already been retired in favor of more general tools; code built tightly around one name can break for reasons that have nothing to do with the documents themselves.
- Treating OCR output as a guaranteed transcription rather than a model's best guess from pixels, which means an unknown error rate rides along silently into everything built on top of it.
- Building structure detection (headings, tables, sections) as an afterthought instead of deciding up front whether the loader or a later stage owns that job. Skipping that decision tends to produce code where neither place actually does it.
- Loading a large corpus by reading every document into memory before anything downstream runs. At scale that needs a streaming or lazy loader that yields one document at a time instead of one call that materializes the whole collection up front.
- Reparsing every source in full on every run. Without deduplication or a changed-since check, incremental re-ingestion is impossible: a loader that cannot skip unchanged sources ends up redoing full extraction work it already did the last time nothing changed.

## Check yourself

1. What two things does a document loader's output always contain, whatever the input format was?
2. What is the core difference between text-layer extraction and OCR?
3. Why can a multi-column page come out scrambled even though every individual character was extracted correctly?
4. Why does a PDF lose information when it contains a mathematical formula?
5. Why is it misleading to report one overall accuracy number for a document parser?
6. Give one reason loader tooling in this area should be treated as changeable rather than fixed.
7. Why might a real pipeline run OCR on a document that already has a usable text layer somewhere in it?
8. Why is metadata worth keeping even when only the extracted text will be searched later?

<details>
<summary>Answers</summary>

1. The extracted text and metadata describing where it came from, such as source, page or section.
2. Text-layer extraction reads characters the file already stores as text. OCR recognizes characters visually from an image because no text layer exists to read.
3. The file does not record reading order. Reading left to right across the full page width interleaves both columns' sentences instead of finishing one column before starting the next.
4. The format stores individually positioned glyphs and lines, not a concept such as "this is a fraction." Flattening that to plain characters drops the structure that made it a formula.
5. Accuracy varies a great deal by document type, so a single blended number can hide strong results on some kinds of documents and weak results on others.
6. Specific, narrow loaders have already been deprecated in favor of more general parsing tools as the surrounding ecosystem consolidated; code built around one narrow loader name can break when that tool is retired.
7. Real documents are often mixed: some pages are born digital, others are scanned or laid out in a way plain text extraction cannot read correctly, so routing by page rather than committing to one strategy for the whole file catches cases a single approach would miss.
8. It is what lets a result be traced back to where it came from, such as a specific page of a specific file. Dropping it at load time cannot be recovered later.

</details>

## Sources

1. Ouyang, Qu, Zhou, Zhu, Zhang, Lin, Wang, Zhao, Jiang, Zhao, Shi, Wu, Chu, Liu, Li, Xu, Zhang, Shi, Tu, He. "OmniDocBench: Benchmarking Diverse PDF Document Parsing with Comprehensive Annotations." arXiv:2412.07626, submitted 10 Dec 2024, accepted CVPR 2025. https://arxiv.org/abs/2412.07626. Taken: the benchmark's coverage of nine document types and its case for scoring parsers per category instead of with one blended number. Licence: arXiv preprint, publicly readable; abstract paraphrased, no text reproduced.
2. Blecher, Cucurull, Scialom, Stojnic (Meta AI). "Nougat: Neural Optical Understanding for Academic Documents." arXiv:2308.13418, submitted 25 Aug 2023, published ICLR 2024. https://arxiv.org/abs/2308.13418. Taken: the fact that PDF's format loses the semantic structure of mathematical notation, and the existence of a vision-based model built to recover it directly from page images. Licence: arXiv preprint, publicly readable; abstract paraphrased, no text reproduced.
3. Unstructured.io official documentation, "Partitioning (strategies, OCR, elements)." https://docs.unstructured.io/open-source/core-functionality/partitioning. Taken: the idea of naming separate partitioning strategies per page or region instead of one fixed strategy per file. Licence: official vendor documentation, publicly readable; paraphrased, no text reproduced.
4. Docling project (Linux Foundation AI & Data, originated at IBM Research) official documentation. https://docling-project.github.io/docling/. Taken: the DoclingDocument intermediate representation and recovering PDF heading level from bookmarks or font styling rather than from text position alone. Licence: official documentation of an MIT-licensed project, publicly readable; paraphrased, no text reproduced.
5. LangChain official documentation, "Document Loader Integrations Overview." https://docs.langchain.com/oss/python/integrations/document_loaders. Taken: the fact that LangChain has deprecated specific named PDF loaders in favor of more general, partner-maintained ones. Licence: official vendor documentation, publicly readable; paraphrased, no text reproduced.
