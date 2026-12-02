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
  - eu-language-panels/<code>.png: the panels of the grid as one image per
    language, and eu-languages-panels.html, the HTML fragment included by
    the page to show them with a search box (by language code or name)

Usage:
    zcat stats/excerpt/language.json.gz | python3 plot/language.py [crawl...]
"""

import datetime
import html
import os
import sys

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas
from matplotlib.ticker import FuncFormatter

from plot.table import TabularStats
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

# share of pages per crawl, recomputed from the page counts: the column
# %pages/crawl in languages.csv is rounded to 4 decimals, which leaves only
# one or two significant digits for small languages (eg. Maltese: 0.0032)
# and hides small crawl-to-crawl changes
SHARE_COLUMN = 'share'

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

LANGUAGE_NAMES = {**EU_LANGUAGES, **REGIONAL_LANGUAGES}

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

# categorical palette (fixed order), combined with line styles for the
# single plot showing all 24 languages: 8 hues x 3 line styles
SERIES_COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100',
                 '#e87ba4', '#008300', '#6250d6', '#e34948']
LINE_STYLES = ['-', '--', ':']

TEXT_PRIMARY = '#1f1f1e'
TEXT_SECONDARY = '#5f5e5a'
GRID_COLOR = '#E6E6E6'
REGIONAL_COLOR = '#8a8984'
DPI = 150  # figures are 12-14 inches wide: ~2000 px, like the other plots


def crawl_date(crawl):
    """Monday of the ISO week of a crawl named CC-MAIN-YYYY-WW
    (same as MonthlyCrawl.date_of in crawlstats.py)."""
    parts = crawl.split('-')
    if len(parts) != 4 or len(parts[3]) != 2:
        # early crawls (CC-MAIN-2008-2009, CC-MAIN-2012, ...) are
        # far outside any recent window
        return None
    return datetime.date.fromisocalendar(int(parts[2]), int(parts[3]), 1)


def load_shares(csv_path, years):
    data = pandas.read_csv(csv_path, keep_default_na=False)
    # same as %pages/crawl, but not rounded (all rows of a crawl incl.
    # <other> and <unknown> sum up to 100%)
    data[SHARE_COLUMN] = (100.0 * data['pages']
                          / data.groupby('crawl')['pages'].transform('sum'))
    available = set(data['primary_language'])
    missing = sorted(set(EU_LANGUAGES) - available)
    if missing:
        sys.exit('Languages missing in {}: {}'.format(csv_path,
                                                      ', '.join(missing)))
    languages = [lang for lang in LANGUAGE_NAMES if lang in available]
    missing = sorted(set(REGIONAL_LANGUAGES) - available)
    if missing:
        print('Warning: regional languages missing in {}, skipped: {}'
              .format(csv_path, ', '.join(missing)), file=sys.stderr)

    crawls = pandas.DataFrame({'crawl': data['crawl'].unique()})
    crawls['date'] = crawls['crawl'].map(crawl_date)
    crawls = crawls.dropna().sort_values('date')
    latest = crawls['date'].iloc[-1]
    try:
        start = latest.replace(year=latest.year - years)
    except ValueError:  # 29 February
        start = latest.replace(year=latest.year - years, day=28)
    crawls = crawls[crawls['date'] >= start]

    data = data[data['crawl'].isin(crawls['crawl'])
                & data['primary_language'].isin(languages)]
    shares = data.pivot(index='crawl', columns='primary_language',
                        values=SHARE_COLUMN)
    shares = shares.reindex(index=crawls['crawl'])
    if shares.isna().any().any():
        print('Warning: missing values for some crawls/languages:\n{}'
              .format(shares[shares.isna().any(axis=1)]), file=sys.stderr)
    shares.insert(0, 'date', pandas.to_datetime(crawls.set_index('crawl')['date']))

    # order languages by average share in the window (largest first)
    order = shares[languages].mean().sort_values(ascending=False).index
    return shares[['date'] + list(order)], list(order)


def percent_formatter(value, _pos):
    if value == 0:
        return '0%'
    if abs(value) >= 1:
        return '{:g}%'.format(round(value, 1))
    return '{:.2g}%'.format(value)


def style_axes(ax):
    for spine in ['top', 'right', 'left', 'bottom']:
        ax.spines[spine].set_visible(False)
    ax.grid(True, which='major', linewidth=0.8, color=GRID_COLOR, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis='both', which='both', length=0,
                   labelcolor=TEXT_SECONDARY)


def set_date_axis(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b\n%Y'))


def window_title(shares):
    return '{} – {}'.format(shares.index[0], shares.index[-1])


def change_formatter(value, _pos):
    if round(value) == 0:
        return '0%'
    return '{:+g}%'.format(round(value))


def relative_changes(shares, languages):
    """Relative change (in %) of the share f of every language:
    - step: change from the previous crawl, f(t) / f(t-1) - 1
    - total: change since the first crawl of the window, f(t) / f(0) - 1
    and the limit of the y-axis shared by all languages."""
    step = shares[languages].pct_change() * 100
    total = (shares[languages] / shares[languages].iloc[0] - 1) * 100
    eu = [lang for lang in languages if lang in EU_LANGUAGES]
    # symmetric y-axis around 0, so that gains and losses look alike: large
    # enough for all lines and the bars of the EU languages. Bars of small
    # regional languages may exceed it, they are cut and labelled.
    limit = max(total.abs().max().max(), step[eu].abs().max().max()) * 1.1
    return step, total, limit


def draw_panel(ax, shares, step, total, lang, limit):
    """Bars (change from the previous crawl) and line (overall trend) of
    one language. Regional languages are marked by a grey italic title."""
    ax.axhline(0, color=TEXT_SECONDARY, linewidth=0.8, zorder=2)
    # bars: blue for an increase, orange for a decrease
    values = step[lang].iloc[1:]
    dates = shares['date'].iloc[1:]
    colors = [SERIES_COLORS[0] if v >= 0 else SERIES_COLORS[1]
              for v in values]
    cut = 0.97 * limit
    ax.bar(dates, values.clip(-cut, cut), width=18, color=colors,
           alpha=0.55, zorder=3)
    # labels of cut bars, staggered so that neighbouring ones don't
    # overlap
    n_cut = 0
    for date, value in zip(dates, values):
        if abs(value) > cut:
            y = (0.92 - 0.17 * (n_cut % 3)) * limit
            ax.text(date + pandas.Timedelta(days=12),
                    y if value > 0 else -y,
                    change_formatter(value, None), fontsize=8,
                    ha='left', va='top' if value > 0 else 'bottom',
                    color=TEXT_PRIMARY, zorder=5,
                    bbox=dict(boxstyle='square,pad=0.1', fc='white',
                              ec='none', alpha=0.8))
            n_cut += 1
    # line: overall trend since the first crawl
    ax.plot(shares['date'], total[lang], '-o', color=TEXT_PRIMARY,
            linewidth=1.6, markersize=2.5, zorder=4)
    regional = lang not in EU_LANGUAGES
    ax.set_title('{} ({})'.format(LANGUAGE_NAMES[lang], lang),
                 loc='left', fontsize=12,
                 color=TEXT_SECONDARY if regional else TEXT_PRIMARY,
                 fontstyle='italic' if regional else 'normal')
    # absolute share in the latest crawl, for context
    ax.set_title(percent_formatter(shares[lang].iloc[-1], None),
                 loc='right', fontsize=10, color=TEXT_SECONDARY)
    set_date_axis(ax)
    style_axes(ax)
    ax.tick_params(labelsize=9)


def set_change_axis(ax, limit):
    ax.set_ylim(-limit, limit)
    ax.yaxis.set_major_locator(plt.MaxNLocator(5, symmetric=True))
    ax.yaxis.set_major_formatter(FuncFormatter(change_formatter))


def plot_grid(shares, languages, img_path):
    """One panel per language, both in % relative change of the share f:
    - bars: change from the previous crawl, f(t) / f(t-1) - 1
    - line: change since the first crawl of the window, f(t) / f(0) - 1,
      i.e. whether the language is trending up or down overall
    All panels use the same y-axis, so that languages can be compared.
    Regional languages are marked by a grey italic title."""
    from matplotlib.legend_handler import HandlerTuple
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    step, total, limit = relative_changes(shares, languages)
    base_crawl = shares.index[0]

    ncols = 3
    nrows = -(-len(languages) // ncols)
    height = 3.0 * nrows
    # header (title, subtitle, legend) has a fixed height in inches
    def y_from_top(inches):
        return 1 - inches / height

    fig, axes = plt.subplots(nrows, ncols, figsize=(14, height),
                             sharex=True, sharey=True)
    for ax, lang in zip(axes.flat, languages):
        draw_panel(ax, shares, step, total, lang, limit)
    set_change_axis(axes.flat[0], limit)
    for i in range(len(languages), nrows * ncols):
        axes.flat[i].set_visible(False)
        # shared x-axis: show the date labels on the panel above the gap
        axes.flat[i - ncols].xaxis.set_tick_params(labelbottom=True)
    fig.suptitle('Change in the share of HTML pages per EU and regional '
                 'language, {}'.format(window_title(shares)),
                 x=0.01, y=y_from_top(0.09), ha='left', fontsize=16,
                 color=TEXT_PRIMARY)
    fig.text(0.01, y_from_top(0.32),
             'Relative change of the percentage of page captures (primary '
             'language detected by CLD2). Same y-axis in all panels; '
             'bars beyond it are cut and labelled.\n'
             'Grey italic titles: regional or minority languages, not '
             'official EU languages. Top right: share of the language in '
             '{}.'.format(shares.index[-1]),
             ha='left', va='top', fontsize=11, color=TEXT_SECONDARY,
             linespacing=1.5)
    # one legend entry for the bars (blue and orange patch), one for the line
    bars = (Patch(color=SERIES_COLORS[0], alpha=0.55),
            Patch(color=SERIES_COLORS[1], alpha=0.55))
    line = Line2D([], [], color=TEXT_PRIMARY, linewidth=1.6, marker='o',
                  markersize=2.5)
    fig.legend([bars, line],
               ['bars: change from the previous crawl, f(t) / f(t-1) - 1 '
                '(blue: increase, orange: decrease)',
                'line: overall trend, change since {}, f(t) / f(0) - 1'
                .format(base_crawl)],
               handler_map={tuple: HandlerTuple(ndivide=None, pad=0.3)},
               loc='upper left', bbox_to_anchor=(0.005, y_from_top(0.78)),
               ncol=1, frameon=False, fontsize=10.5, labelcolor=TEXT_PRIMARY,
               handlelength=2.6)
    fig.tight_layout(rect=(0, 0, 1, y_from_top(1.45)), h_pad=2.0)
    fig.savefig(img_path, dpi=DPI, facecolor='white')
    plt.close(fig)


def spread_labels(values, min_gap):
    """Shift label positions (log10 space) apart by at least min_gap,
    keeping their order."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    pos = list(values)
    for k in range(1, len(order)):
        prev, cur = order[k - 1], order[k]
        if pos[cur] - pos[prev] < min_gap:
            pos[cur] = pos[prev] + min_gap
    # re-center the shifted block around the original mean
    shift = (sum(values) - sum(pos)) / len(pos)
    return [p + shift for p in pos]


def plot_log(shares, languages, img_path):
    import numpy

    # EU languages in color (8 hues x 3 line styles), regional languages
    # as thin grey dashed lines
    fig, ax = plt.subplots(figsize=(12, 12))
    last = shares.iloc[-1]
    label_y = spread_labels([numpy.log10(last[lang]) for lang in languages],
                            min_gap=0.075)
    x_end = shares['date'].iloc[-1]
    x_label = x_end + pandas.Timedelta(days=25)
    i_eu = 0
    for i, lang in enumerate(languages):
        if lang in EU_LANGUAGES:
            color = SERIES_COLORS[i_eu % len(SERIES_COLORS)]
            style = LINE_STYLES[i_eu // len(SERIES_COLORS)]
            width, marker, text_color, text_style = 1.8, 'o', TEXT_PRIMARY, 'normal'
            i_eu += 1
        else:
            color, style = REGIONAL_COLOR, '--'
            width, marker, text_color, text_style = 1.2, None, TEXT_SECONDARY, 'italic'
        ax.plot(shares['date'], shares[lang], linestyle=style, color=color,
                linewidth=width, marker=marker, markersize=2.5,
                label='{} ({})'.format(LANGUAGE_NAMES[lang], lang),
                zorder=3 if lang in EU_LANGUAGES else 2)
        y = 10 ** label_y[i]
        ax.plot([x_end, x_label], [last[lang], y], color=color,
                linewidth=0.6, linestyle=style, zorder=2)
        ax.text(x_label + pandas.Timedelta(days=5), y,
                '{} {}'.format(lang, percent_formatter(last[lang], None)),
                va='center', ha='left', fontsize=9, color=text_color,
                fontstyle=text_style)
    ax.set_yscale('log')
    ax.yaxis.set_major_formatter(FuncFormatter(percent_formatter))
    ax.set_xlim(shares['date'].iloc[0] - pandas.Timedelta(days=15),
                x_end + pandas.Timedelta(days=150))
    set_date_axis(ax)
    # no date ticks in the label margin right of the latest crawl
    ticks = [t for t in mdates.MonthLocator(bymonth=[1, 7]).tick_values(
        shares['date'].iloc[0], x_end) if mdates.num2date(t).date() <= x_end.date()]
    ax.set_xticks(ticks)
    style_axes(ax)
    ax.grid(True, which='minor', axis='y', linewidth=0.4, color=GRID_COLOR)
    ax.set_ylabel('Share of HTML pages (log scale)', color=TEXT_SECONDARY)
    ax.set_title('Share of HTML pages per EU and regional language, {}'
                 .format(window_title(shares)),
                 loc='left', fontsize=15, color=TEXT_PRIMARY, pad=28)
    ax.text(0, 1.012, 'Grey dashed lines, italic labels: regional or '
            'minority languages, not official EU languages.',
            transform=ax.transAxes, ha='left', va='bottom', fontsize=10.5,
            color=TEXT_SECONDARY)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), ncol=4,
              frameon=False, fontsize=9, labelcolor=TEXT_PRIMARY,
              handlelength=3)
    fig.tight_layout()
    fig.savefig(img_path, dpi=DPI, facecolor='white')
    plt.close(fig)


PANEL_DIR = 'eu-language-panels'
PANEL_HTML = 'eu-languages-panels.html'


def plot_panels(shares, languages, outdir):
    """One image per language (same panel as in the grid, on the same
    y-axis for all languages, so that they stay comparable), written to
    outdir/PANEL_DIR/<code>.png. Returns the image paths relative to
    outdir, in the order of the languages (by share)."""
    step, total, limit = relative_changes(shares, languages)
    os.makedirs(os.path.join(outdir, PANEL_DIR), exist_ok=True)
    paths = []
    for lang in languages:
        fig, ax = plt.subplots(figsize=(6.4, 3.4))
        draw_panel(ax, shares, step, total, lang, limit)
        set_change_axis(ax, limit)
        fig.tight_layout()
        path = '{}/{}.png'.format(PANEL_DIR, lang)
        fig.savefig(os.path.join(outdir, path), dpi=DPI, facecolor='white')
        plt.close(fig)
        paths.append(path)
    return paths


# filters the panels by the words typed into the search box: a panel is
# shown if a word is its ISO 639-3 or 639-1 code, or the beginning (at least
# three letters) of a word of its name. Panels keep the order by share.
PANEL_SEARCH_SCRIPT = """<script>
(function () {
  var input = document.getElementById('language-search');
  var panels = document.querySelectorAll('#language-panels .language-panel');
  var empty = document.getElementById('language-search-empty');
  function matches(panel, word) {
    if (panel.dataset.codes.split(' ').indexOf(word) >= 0) return true;
    if (word.length < 3) return false;
    return panel.dataset.name.split(' ').some(function (part) {
      return part.indexOf(word) === 0;
    });
  }
  function filter() {
    var words = input.value.toLowerCase().split(/[\\s,;]+/).filter(Boolean);
    var shown = 0;
    panels.forEach(function (panel) {
      var show = words.length === 0 || words.some(function (word) {
        return matches(panel, word);
      });
      panel.hidden = !show;
      if (show) shown++;
    });
    empty.hidden = shown > 0;
  }
  input.addEventListener('input', filter);
  filter();
})();
</script>
"""


def write_panels_html(shares, languages, paths, html_path):
    """HTML fragment included by the page plots/language/eu-languages.md:
    a search box and the images of all languages, ordered by share."""
    lines = ['<p><input type="search" id="language-search" '
             'placeholder="Search languages, e.g. en pt" '
             'aria-label="Search languages by code or name" '
             'style="width: 100%; box-sizing: border-box;"></p>',
             '<p id="language-search-empty" hidden>'
             'No language matches the search.</p>',
             '<div id="language-panels">']
    for lang, path in zip(languages, paths):
        name = LANGUAGE_NAMES[lang]
        kind = ('official EU language' if lang in EU_LANGUAGES
                else 'regional or minority language')
        alt = ('{} ({}), {}: change of the share of HTML pages from crawl '
               'to crawl and since {}; share in {}: {}').format(
                   name, lang, kind, shares.index[0], shares.index[-1],
                   percent_formatter(shares[lang].iloc[-1], None))
        lines.append(
            '<div class="language-panel" data-codes="{} {}" data-name="{}">'
            '<img src="{}" alt="{}" loading="lazy" '
            'style="width: 100%; height: auto;"></div>'.format(
                lang, ISO_639_1[lang], html.escape(name.lower()),
                html.escape(path), html.escape(alt)))
    lines.append('</div>')
    with open(html_path, 'w') as f:
        f.write('\n'.join(lines) + '\n' + PANEL_SEARCH_SCRIPT)


def plot_eu_languages(csv_path, outdir, years=2):
    """Evolution of the EU and regional languages over the last years,
    read from the language table (csv_path) written by
    LanguageStats.save_data_percentage."""
    shares, languages = load_shares(csv_path, years)
    print('Selected {} crawls: {}'.format(len(shares), ', '.join(shares.index)))

    os.makedirs(outdir, exist_ok=True)
    csv_out = os.path.join(outdir, 'eu-languages-share.csv')
    # 6 significant digits, also for the small languages
    shares.to_csv(csv_out, float_format='%.6g', date_format='%Y-%m-%d')
    print('Wrote', csv_out)
    for name, func in [('eu-languages-grid.png', plot_grid),
                       ('eu-languages-log.png', plot_log)]:
        path = os.path.join(outdir, name)
        # these figures set their own fonts and layout: don't inherit the
        # theme of the other plots (CrawlPlot sets a base font size of 20)
        with plt.style.context('default'):
            func(shares, languages, path)
        print('Wrote', path)
    with plt.style.context('default'):
        paths = plot_panels(shares, languages, outdir)
    print('Wrote {} images to {}'.format(len(paths),
                                        os.path.join(outdir, PANEL_DIR)))
    html_out = os.path.join(outdir, PANEL_HTML)
    write_panels_html(shares, languages, paths, html_out)
    print('Wrote', html_out)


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
    plot_eu_languages(os.path.join('plots', plot_name + '.csv'),
                      os.path.join(plot.PLOTDIR, 'language'))
