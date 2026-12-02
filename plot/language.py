"""
Language statistics (primary language of HTML pages detected by CLD2):

- plots/languages.csv: pages and URLs per crawl and language
- table for the latest 3 crawls (or the crawls given as arguments),
  shown on the page plots/languages.md
- evolution of the 24 official EU languages and of regional and minority
  languages of Europe (Catalan, Basque, etc.) over the last 2 years, written
  to $PLOTDIR/language (shown on the page plots/language/eu-languages.md):
  - eu-languages-share.csv: share of HTML pages per crawl and language
    (wide table)
  - eu-languages-grid.png: small multiples, one panel per language,
    showing the relative change of the share from one crawl to the next,
    f(t)/f(t-1) - 1 (bars), and since the first crawl of the window,
    f(t)/f(0) - 1 (line), on the same y-axis for all languages
  - eu-languages-log.png: all languages in a single plot on a log scale
  - eu-languages-panels/<code>.png: the panels of the grid as one image per
    language, and eu-languages-panels.html, the HTML fragment included by
    the page to show them with a search box (by language code or name)
  (see TabularStats.plot_evolution in plot/table.py)

Usage:
    zcat stats/excerpt/language.json.gz | python3 plot/language.py [crawl...]
"""

import os
import sys

from plot.table import Evolution, TabularStats
from crawlstats import CST, MonthlyCrawl


# official EU languages, ISO 639-3 codes as used by CLD2 in languages.csv
EU_LANGUAGES = {
    'bul': 'Bulgarian',
    'hrv': 'Croatian',
    'ces': 'Czech',
    'dan': 'Danish',
    'nld': 'Dutch',
    'eng': 'English',
    'est': 'Estonian',
    'fin': 'Finnish',
    'fra': 'French',
    'deu': 'German',
    'ell': 'Greek',
    'hun': 'Hungarian',
    'gle': 'Irish',
    'ita': 'Italian',
    'lav': 'Latvian',
    'lit': 'Lithuanian',
    'mlt': 'Maltese',
    'pol': 'Polish',
    'por': 'Portuguese',
    'ron': 'Romanian',
    'slk': 'Slovak',
    'slv': 'Slovenian',
    'spa': 'Spanish',
    'swe': 'Swedish',
}

# regional and minority languages of Europe which are detected by CLD2
# (others, eg. Asturian, Sardinian, Friulian, Sorbian or Low German, are not)
REGIONAL_LANGUAGES = {
    'cat': 'Catalan',
    'eus': 'Basque',
    'glg': 'Galician',
    'cym': 'Welsh',
    'ltz': 'Luxembourgish',
    'oci': 'Occitan',
    'cos': 'Corsican',
    'bre': 'Breton',
    'fry': 'Western Frisian',
    'gla': 'Scottish Gaelic',
    'roh': 'Romansh',
}

# ISO 639-1 codes, so that the languages can also be searched on the web
# page by their two-letter code (en, pt, ...)
ISO_639_1 = {
    'bul': 'bg', 'hrv': 'hr', 'ces': 'cs', 'dan': 'da', 'nld': 'nl',
    'eng': 'en', 'est': 'et', 'fin': 'fi', 'fra': 'fr', 'deu': 'de',
    'ell': 'el', 'hun': 'hu', 'gle': 'ga', 'ita': 'it', 'lav': 'lv',
    'lit': 'lt', 'mlt': 'mt', 'pol': 'pl', 'por': 'pt', 'ron': 'ro',
    'slk': 'sk', 'slv': 'sl', 'spa': 'es', 'swe': 'sv',
    'cat': 'ca', 'eus': 'eu', 'glg': 'gl', 'cym': 'cy', 'ltz': 'lb',
    'oci': 'oc', 'cos': 'co', 'bre': 'br', 'fry': 'fy', 'gla': 'gd',
    'roh': 'rm',
}


# evolution plots of the EU languages, cf. TabularStats.plot_evolution
EU_EVOLUTION = Evolution(
    main=EU_LANGUAGES,
    secondary=REGIONAL_LANGUAGES,
    aliases=ISO_639_1,
    prefix='eu-languages',
    title='EU and regional language',
    source='primary language detected by CLD2',
    singular='language',
    plural='languages',
    main_kind='official EU language',
    secondary_kind='regional or minority language',
    secondary_note='regional or minority languages, not official EU languages',
    search_example='en pt')


class LanguageStats(TabularStats):

    MIN_AVERAGE_COUNT = 1
    MAX_LANGUAGES = 200

    def __init__(self):
        super().__init__()
        self.MAX_TYPE_VALUES = LanguageStats.MAX_LANGUAGES

    def add(self, key, val):
        self.add_check_type(key, val, CST.primary_language)


if __name__ == '__main__':
    plot_crawls = sys.argv[1:]
    plot_name = 'languages'
    column_header = 'language'
    if len(plot_crawls) == 0:
        plot_crawls = MonthlyCrawl.get_latest(3)
        print(plot_crawls)
    else:
        plot_name += '-' + '-'.join(plot_crawls)
    plot = LanguageStats()
    plot.read_from_stdin_or_file()
    plot.transform_data(LanguageStats.MAX_LANGUAGES,
                        LanguageStats.MIN_AVERAGE_COUNT,
                        None)
    plot.save_data_percentage(plot_name, dir_name='plots', type_name='primary_language')
    plot.plot(plot_crawls, plot_name, column_header,
              ['iso639-3-language'])
    plot.plot_evolution(EU_EVOLUTION, os.path.join(plot.PLOTDIR, 'language'))
