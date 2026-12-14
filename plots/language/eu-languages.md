
Evolution of EU Languages
=========================

The plots show how the share of the 24 official languages of the European Union changed over the monthly crawls of the last two years. 
Like on the [languages page](../languages.md), the language of a document is the primary language identified by [Compact Language Detector 2 (CLD2)](https://github.com/CLD2Owners/cld2), and the share is the percentage of HTML pages in a crawl.

### Overall evolution

This plot shows the "position" of all languages (24 EU languages, regional languages as grey dashed lines) on a logarithmic scale, to compare the share of languages with each other.
Each line is labelled with the language code and its share in the crawl.

![Share of HTML pages per EU and regional language, all languages on a log scale](./eu-languages-log.png)

### Per-language evolution

This plot shows for each language how its share f changed, as a relative change in percent:

* the bars show the **change compared to the previous crawl**, f(t) / f(t-1) - 1 (blue: increase, orange: decrease),
* the black line shows the **change since the first crawl of the period**, f(t) / f(0) - 1, that is, whether the language is trending up or down overall. For example, +10% means that the share of the language is 10% higher, not 10 percentage points.

The languages are ordered by their share in the latest crawl. Type language codes (ISO 639-1 or 639-3, for example `en pt` or `eng por`) or names (for example `basque`) to show only these languages. All languages are also available in a single image: [eu-languages-grid.png](./eu-languages-grid.png).

{% include_relative eu-languages-panels.html %}

#### Notes and caveats
The per-language plots also include regional and minority languages of Europe which are identified by CLD2: Catalan, Basque, Galician, Welsh, Luxembourgish, Occitan, Corsican, Breton, Western Frisian, Scottish Gaelic and Romansh. Their panels have grey italic titles. Other regional languages, for example Asturian, Sardinian, Friulian, Sorbian or Low German, are not identified by CLD2. Note that the share of most of these languages is very small (below 0.005% of the pages for Breton, Frisian, Scottish Gaelic and Romansh), so their changes from crawl to crawl are large and noisy.

All panels use the same y-axis, so that the variation can be compared across languages regardless of their share. A few bars of small regional languages exceed the axis: they are cut and labelled with their value. The top right of each panel shows the share in the first and in the latest crawl (for example, 2.4% → 2.5%). Note that the line depends on the first crawl: if the share in that crawl was unusually high or low (as for Maltese), the whole line is shifted.

#### Data source

The underlying data is provided in the CSV ([eu-languages-share.csv](./eu-languages-share.csv)).

