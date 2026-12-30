
Evolution of Southeast Asian Languages
======================================

The plots show how the share of the languages of Southeast Asia changed over the monthly crawls of the last two years.
The selection follows the languages of [SEA-LION](https://sea-lion.ai/) (Southeast Asian Languages In One Network), the open language models for the region developed by AI Singapore. It is meant to help estimate how much web text is available in the crawls for training such models.
Like on the [languages page](../languages.md), the language of a document is the primary language identified by [Compact Language Detector 2 (CLD2)](https://github.com/CLD2Owners/cld2), and the share is the percentage of HTML pages in a crawl.

### Pages per language in the latest crawl

{% include_relative sea-languages-counts.html %}

Languages in italics are other languages of Southeast Asia identified by CLD2. The counts are for a single crawl: crawls overlap, so the counts of several crawls cannot simply be added up (see [crawl overlaps](../crawloverlap.md)). The counts of all crawls are provided in [languages.csv](../languages.csv).

### Overall evolution

This plot shows the "position" of all languages on a logarithmic scale, to compare the share of languages with each other.
Each line is labelled with the language code and its share in the crawl.

![Share of HTML pages per Southeast Asian language, all languages on a log scale](./sea-languages-log.png)

### Per-language evolution

This plot shows for each language how its share f changed, as a relative change in percent:

* the bars show the **change compared to the previous crawl**, f(t) / f(t-1) - 1 (blue: increase, orange: decrease),
* the black line shows the **change since the first crawl of the period**, f(t) / f(0) - 1, that is, whether the language is trending up or down overall. For example, +10% means that the share of the language is 10% higher, not 10 percentage points.

The languages are ordered by their share in the latest crawl. Type language codes (ISO 639-1 or 639-3, for example `id vi` or `ind vie`) or names (for example `khmer`) to show only these languages. All languages are also available in a single image: [sea-languages-grid.png](./sea-languages-grid.png).

{% include_relative sea-languages-panels.html %}

### Getting the pages of a language

The languages of a page are also given in the column `content_languages` of the [columnar URL index](https://commoncrawl.org/columnar-index), so that the pages of a language can be located without processing entire crawls. The column holds up to three comma-separated codes, the primary language first. For example, to list the WARC records of all pages with Lao as primary language:

```sql
SELECT url, warc_filename, warc_record_offset, warc_record_length
FROM "ccindex"."ccindex"
WHERE crawl = '{{ site.latest_crawl }}'
  AND subset = 'warc'
  AND content_languages LIKE 'lao%'
```

Use `LIKE '%lao%'` to also include pages where Lao is only the second or third language.

#### Notes and caveats

**Selection of languages**: The plots include the 13 languages listed for [SEA-LION v3](https://huggingface.co/aisingapore/Llama-SEA-LION-v3-70B-IT), among them English and Chinese. Later versions list fewer languages: [v4](https://huggingface.co/aisingapore/Gemma-SEA-LION-v4-27B-IT) does not list Javanese and Sundanese, and [v5 (27B)](https://huggingface.co/aisingapore/Qwen-SEA-LION-v5-27B) does not list Khmer and Lao either. Cebuano, Waray and Hmong are added because they are spoken in the region and identified by CLD2; their panels have grey italic titles. Other languages of the region, for example Ilocano, Minangkabau, Balinese, Acehnese or Tetum, are not identified by CLD2.

**Language is not region**: The share is that of the language, not of Southeast Asia. This matters for English, Chinese and Tamil in particular, which are mostly used outside the region. Chinese (`zho`) includes both simplified and traditional script.

**Similar languages**: Malay and Indonesian are closely related and easily confused by language detectors, as are Javanese and Sundanese with Indonesian on pages mixing these languages. Filipino is identified as Tagalog (`tgl`). A different language detector (for example fastText, used to [select the Common Crawl data for SEA-LION](https://arxiv.org/abs/2504.05747)) will give different counts.

**Small languages**: The share of Javanese, Sundanese, Cebuano, Waray and Hmong is below 0.005% of the pages, so their changes from crawl to crawl are large and noisy. All panels use the same y-axis, so that the variation can be compared across languages regardless of their share. The top right of each panel shows the share in the first and in the latest crawl. Note that the line depends on the first crawl: if the share in that crawl was unusually high or low, the whole line is shifted.

#### Data source

The underlying data is provided in the CSV ([sea-languages-share.csv](./sea-languages-share.csv)).

