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
- the same for the languages of Southeast Asia covered by the SEA-LION
  models of AI Singapore, and for further languages of the region (Cebuano,
  Waray, Hmong): sea-languages-* (shown on the page
  plots/language/sea-languages.md), and in addition
  - sea-languages-counts.html: table with the number of pages and URLs per
    language in the latest crawl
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

# languages of the SEA-LION models (Southeast Asian Languages In One Network)
# of AI Singapore, including English and Chinese. These are the languages
# listed for v3, later versions list fewer: v4 without Javanese and
# Sundanese, v5 (27B) also without Khmer and Lao, see
# https://huggingface.co/aisingapore/Llama-SEA-LION-v3-70B-IT
# https://huggingface.co/aisingapore/Gemma-SEA-LION-v4-27B-IT
# https://huggingface.co/aisingapore/Qwen-SEA-LION-v5-27B
SEA_LION_LANGUAGES = {
    'mya': 'Burmese',
    'zho': 'Chinese',
    'eng': 'English',
    'tgl': 'Filipino',
    'ind': 'Indonesian',
    'jav': 'Javanese',
    'khm': 'Khmer',
    'lao': 'Lao',
    'msa': 'Malay',
    'sun': 'Sundanese',
    'tam': 'Tamil',
    'tha': 'Thai',
    'vie': 'Vietnamese',
}

# further languages of Southeast Asia which are detected by CLD2 (others,
# eg. Ilocano, Minangkabau, Balinese, Acehnese or Tetum, are not)
SEA_OTHER_LANGUAGES = {
    'ceb': 'Cebuano',
    'war': 'Waray',
    'hmn': 'Hmong',
}

# ISO 639-1 codes, ISO 639-3 codes of individual languages (where CLD2 uses
# the code of the macrolanguage) and alternative names
SEA_ALIASES = {
    'mya': 'my myanmar', 'zho': 'zh cmn mandarin', 'eng': 'en',
    'tgl': 'tl fil tagalog', 'ind': 'id bahasa', 'jav': 'jv',
    'khm': 'km cambodian', 'lao': 'lo', 'msa': 'ms zsm bahasa',
    'sun': 'su', 'tam': 'ta', 'tha': 'th', 'vie': 'vi',
    'ceb': 'bisaya', 'war': 'waray-waray',
}

# evolution plots of the Southeast Asian languages
SEA_EVOLUTION = Evolution(
    main=SEA_LION_LANGUAGES,
    secondary=SEA_OTHER_LANGUAGES,
    aliases=SEA_ALIASES,
    prefix='sea-languages',
    title='Southeast Asian language',
    source='primary language detected by CLD2',
    singular='language',
    plural='languages',
    main_kind='SEA-LION language',
    secondary_kind='other language of Southeast Asia',
    secondary_note='other languages of Southeast Asia detected by CLD2',
    search_example='id vi',
    counts=True)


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
    for evolution in [EU_EVOLUTION, SEA_EVOLUTION]:
        plot.plot_evolution(evolution, os.path.join(plot.PLOTDIR, 'language'))
