import heapq
import html
import os
import sys

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy
import pandas

from collections import defaultdict, Counter
from matplotlib.ticker import FuncFormatter

from crawlplot import CrawlPlot
from crawlstats import CST, MonthlyCrawl, MultiCount


class TabularStats(CrawlPlot):

    def __init__(self):
        super().__init__()

        self.crawls = set()
        self.types = defaultdict(dict)
        self.type_stats = defaultdict(dict)
        self.types_total = Counter()
        self.size = defaultdict(dict)
        self.MAX_TYPE_VALUES = 100  # usually overridden by implementing classes
        self.N = 0

    def norm_value(self, typeval):
        return typeval

    def add_check_type(self, key, val, requ_type_cst):
        cst = CST[key[0]]
        if cst != requ_type_cst and cst != CST.size:
            return
        typeval = key[1]
        crawl = key[2]
        self.crawls.add(crawl)
        typeval = self.norm_value(typeval)
        if cst == CST.size:
            self.size[crawl][typeval] = int(val)
            return
        if crawl in self.types[typeval]:
            self.types[typeval][crawl] = \
                MultiCount.sum_values([val, self.types[typeval][crawl]])
        else:
            self.types[typeval][crawl] = val
        npages = MultiCount.get_count(0, val)
        self.types_total[typeval] += npages
        if 'known_values' not in self.size[crawl]:
            self.size[crawl]['known_values'] = 0
        self.size[crawl]['known_values'] += npages

    def transform_data(self, top_n, min_avg_count, check_pattern=None):
        print("Number of different values after first normalization: {}"
              .format(len(self.types)))
        typevals_for_deletion = set()
        typevals_mostfrequent = []
        for typeval in self.types:
            total_count = self.types_total[typeval]
            average_count = int(total_count / len(self.crawls))
            if average_count >= min_avg_count:
                if not check_pattern or check_pattern.match(typeval):
                    print('{}\t{}\t{}'.format(typeval,
                                              average_count, total_count))
                    fval = (total_count, typeval)
                    if len(typevals_mostfrequent) < top_n:
                        heapq.heappush(typevals_mostfrequent, fval)
                    else:
                        heapq.heappushpop(typevals_mostfrequent, fval)
                    continue  # ok, keep this type value
                else:
                    print('Type value frequent but invalid: <{}> (avg. count = {})'
                          .format(typeval, average_count))
            elif average_count >= (min_avg_count/10):
                if not check_pattern or check_pattern.match(typeval):
                    print('Skipped type value because of low frequency: <{}> (avg. count = {}, min. = {})'
                          .format(typeval, average_count, (min_avg_count/10)))
            typevals_for_deletion.add(typeval)
        # map low frequency or invalid type values to empty type
        keep_typevals = set()
        for (_, typeval) in typevals_mostfrequent:
            keep_typevals.add(typeval)
        for typeval in self.types:
            if (typeval not in keep_typevals and
                    typeval not in typevals_for_deletion):
                print('Skipped type value because not in top {}: <{}> (avg. count = {})'
                      .format(top_n, typeval,
                              int(self.types_total[typeval]/len(self.crawls))))
                typevals_for_deletion.add(typeval)
        typevals_other = dict()
        for typeval in typevals_for_deletion:
            for crawl in self.types[typeval]:
                if crawl in typevals_other:
                    val = typevals_other[crawl]
                else:
                    val = 0
                typevals_other[crawl] = \
                    MultiCount.sum_values([val, self.types[typeval][crawl]])
            self.types.pop(typeval, None)
        self.types['<other>'] = typevals_other
        print('Number of different type values after cleaning and'
              ' removal of low frequency types: {}'
              .format(len(self.types)))
        # unknown values
        for crawl in self.crawls:
            known_values = 0
            if 'known_values' in self.size[crawl]:
                known_values = self.size[crawl]['known_values']
            unknown = (self.size[crawl]['page'] - known_values)
            if unknown > 0:
                print("{} unknown values in {}".format(unknown, crawl))
                self.types['<unknown>'][crawl] = unknown
        for typeval in self.types:
            for crawl in self.types[typeval]:
                self.type_stats['type'][self.N] = typeval
                self.type_stats['crawl'][self.N] = crawl
                value = self.types[typeval][crawl]
                n_pages = MultiCount.get_count(0, value)
                self.type_stats['pages'][self.N] = n_pages
                n_urls = MultiCount.get_count(1, value)
                self.type_stats['urls'][self.N] = n_urls
                self.N += 1
        self.type_stats = pandas.DataFrame(self.type_stats)

    def save_data(self, base_name, dir_name='data/'):
        self.type_stats.to_csv(dir_name + base_name + '.csv')

    def percentage_data(self):
        """Pages, URLs and share of pages (%pages/crawl) per crawl and type
        value (all type values of a crawl incl. <other> and <unknown> sum
        up to 100%)."""
        data = self.type_stats
        data = data[['crawl', 'type', 'pages', 'urls']]
        sum_data = data.groupby(['crawl']).aggregate({'pages':'sum'}).add_suffix('_sum').reset_index()
        data = data.groupby(['crawl', 'type']).aggregate(numpy.sum).reset_index()
        data = pandas.merge(data, sum_data)
        data['%pages/crawl'] = 100.0 * data['pages'] / data['pages_sum']
        data.drop(['pages_sum'], inplace=True, axis=1)
        return data

    def save_data_percentage(self, base_name, dir_name='data/', type_name='type'):
        if dir_name[-1] != '/':
            dir_name += '/'
        data = self.percentage_data()
        data = data.rename(columns={'type': type_name})
        data.to_csv(dir_name + base_name + '.csv', float_format='%.4f', index=None)

    def plot_evolution(self, spec, outdir, years=2):
        """Evolution of the share of pages of selected type values (see
        Evolution) over the last years, written to outdir:
        - <prefix>-share.csv: share per crawl and type value (wide table)
        - <prefix>-grid.png: one panel per type value, showing the relative
          change of the share from one crawl to the next, f(t)/f(t-1) - 1
          (bars), and since the first crawl, f(t)/f(0) - 1 (line), on the
          same y-axis for all type values
        - <prefix>-log.png: all type values in a single plot on a log scale
        - <prefix>-panels/<value>.png: the panels of the grid as one image
          per type value, and <prefix>-panels.html, an HTML fragment showing
          them with a search box, to be included by a web page
        - <prefix>-counts.html (only if spec.counts): an HTML table with the
          number of pages and URLs per type value in the latest crawl"""
        data = self.percentage_data()
        shares, values = evolution_shares(data, spec, years)
        print('Selected {} crawls: {}'.format(len(shares), ', '.join(shares.index)))

        os.makedirs(outdir, exist_ok=True)
        csv_out = os.path.join(outdir, spec.prefix + '-share.csv')
        # 6 significant digits, also for small shares
        shares.to_csv(csv_out, float_format='%.6g', date_format='%Y-%m-%d')
        print('Wrote', csv_out)
        # these figures set their own fonts and layout: don't inherit the
        # theme of the other plots (CrawlPlot sets a base font size of 20)
        with plt.style.context('default'):
            for name, func in [('-grid.png', plot_evolution_grid),
                               ('-log.png', plot_evolution_log)]:
                path = os.path.join(outdir, spec.prefix + name)
                func(shares, values, spec, path)
                print('Wrote', path)
            paths = plot_evolution_panels(shares, values, spec, outdir)
        print('Wrote {} images to {}'.format(
            len(paths), os.path.join(outdir, spec.panel_dir)))
        html_out = os.path.join(outdir, spec.prefix + '-panels.html')
        write_evolution_html(shares, values, spec, paths, html_out)
        print('Wrote', html_out)
        if spec.counts:
            counts_out = os.path.join(outdir, spec.prefix + '-counts.html')
            write_evolution_counts(data, shares, values, spec, counts_out)
            print('Wrote', counts_out)

    def plot(self, crawls, name, column_header, xtra_css_classes=[]):
        # stats comparison for selected crawls
        field_percentage_formatter = '{0:,.4f}'.format
        data = self.type_stats
        data = data[data['crawl'].isin(crawls)]
        if data.size == 0:
            print("No data points in table for selected crawls ({})"
                  .format(crawls))
            return
        data[column_header] = data['type']
        data = data[['crawl', column_header, 'pages']]
        data = data.groupby(['crawl', column_header]).agg({'pages': 'sum'})
        data = data.groupby(level=0, as_index=False).apply(lambda x: 100.0*x/x.sum())
        data = data.reset_index().pivot(index=column_header,
                                        columns='crawl', values='pages')
        print("\n-----\n")
        formatters = {c: field_percentage_formatter for c in crawls}
        print(data.to_string(formatters=formatters))
        css_classes = ['tablesorter', 'tablepercentage']
        css_classes.extend(xtra_css_classes)
        data.to_html('{}/{}-top-{}.html'.format(
                     self.PLOTDIR, name, self.MAX_TYPE_VALUES),
                     formatters=formatters,
                     classes=css_classes)



class Evolution:
    """Type values (eg. languages) shown by TabularStats.plot_evolution, and
    how to name and describe them in the plots and on the web page.

    main: {value: name} of the type values to show (required in the data)
    secondary: {value: name} of further type values, shown in grey (skipped
        if not in the data). Bars of secondary values may exceed the y-axis
        of the grid, which is scaled to the main values.
    aliases: {value: codes} further codes to search a type value by
    prefix: prefix of the output file names
    title: what the share is given for, used in the plot titles: "Share of
        HTML pages per <title>"
    source: how the type value is determined, shown in the subtitle
    singular, plural: name of a type value, eg. "language", "languages"
    main_kind, secondary_kind: description of main and secondary values
    secondary_note: explanation of the grey secondary values
    search_example: example of a search, eg. "en pt"
    counts: also write a table with the page counts of the latest crawl
    """

    def __init__(self, main, prefix, title, source, singular, plural,
                 secondary=None, aliases=None, main_kind='',
                 secondary_kind='', secondary_note='', search_example='',
                 counts=False):
        self.main = main
        self.secondary = secondary or {}
        self.names = {**self.main, **self.secondary}
        self.aliases = aliases or {}
        self.prefix = prefix
        self.panel_dir = prefix + '-panels'
        self.title = title
        self.source = source
        self.singular = singular
        self.plural = plural
        self.main_kind = main_kind
        self.secondary_kind = secondary_kind
        self.secondary_note = secondary_note
        self.search_example = search_example
        self.counts = counts


# categorical palette (fixed order), combined with line styles for the
# single plot showing all main type values: 8 hues x 3 line styles
SERIES_COLORS = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100',
                 '#e87ba4', '#008300', '#6250d6', '#e34948']
LINE_STYLES = ['-', '--', ':']

TEXT_PRIMARY = '#1f1f1e'
TEXT_SECONDARY = '#5f5e5a'
GRID_COLOR = CrawlPlot.grid_major_color
SECONDARY_COLOR = '#8a8984'
EVOLUTION_DPI = 150  # figures are 12-14 inches wide: ~2000 px


def evolution_shares(data, spec, years):
    """Share of pages (%) per crawl of the type values of spec in the crawls
    of the last years, from TabularStats.percentage_data. Returns the shares
    (one row per crawl, column 'date' and one column per type value) and the
    type values, ordered by their share in the latest crawl (largest
    first)."""
    available = set(data['type'])
    missing = sorted(set(spec.main) - available)
    if missing:
        sys.exit('{} missing: {}'.format(spec.plural.capitalize(),
                                         ', '.join(missing)))
    values = [value for value in spec.names if value in available]
    missing = sorted(set(spec.secondary) - available)
    if missing:
        print('Warning: {} missing, skipped: {}'
              .format(spec.plural, ', '.join(missing)), file=sys.stderr)

    crawls = pandas.DataFrame({'crawl': data['crawl'].unique()})
    crawls['date'] = crawls['crawl'].map(MonthlyCrawl.date_of)
    crawls = crawls.sort_values('date')
    latest = crawls['date'].iloc[-1]
    try:
        start = latest.replace(year=latest.year - years)
    except ValueError:  # 29 February
        start = latest.replace(year=latest.year - years, day=28)
    crawls = crawls[crawls['date'] >= start]

    data = data[data['crawl'].isin(crawls['crawl'])
                & data['type'].isin(values)]
    shares = data.pivot(index='crawl', columns='type', values='%pages/crawl')
    shares = shares.reindex(index=crawls['crawl'])
    if shares.isna().any().any():
        print('Warning: missing values for some crawls/{}:\n{}'
              .format(spec.plural, shares[shares.isna().any(axis=1)]),
              file=sys.stderr)
    shares.insert(0, 'date', pandas.to_datetime(crawls.set_index('crawl')['date']))

    order = shares[values].iloc[-1].sort_values(ascending=False).index
    return shares[['date'] + list(order)], list(order)


def percent_formatter(value, _pos):
    if value == 0:
        return '0%'
    if abs(value) >= 1:
        return '{:g}%'.format(round(value, 1))
    return '{:.2g}%'.format(value)


def share_label(value):
    """Share as label, with a fixed number of decimals for shares of 1% and
    more (42.6%, 43.0%) and 2 significant digits for smaller ones (0.0034%)."""
    if abs(value) >= 1:
        return '{:.1f}%'.format(value)
    return '{:.2g}%'.format(value)


def change_formatter(value, _pos):
    if round(value) == 0:
        return '0%'
    return '{:+g}%'.format(round(value))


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


def first_last_share(shares, value):
    """Share in the first and in the latest crawl, eg. "2.4% → 2.5%"."""
    return '{} → {}'.format(share_label(shares[value].iloc[0]),
                            share_label(shares[value].iloc[-1]))


def window_title(shares):
    return '{} – {}'.format(shares.index[0], shares.index[-1])


def relative_changes(shares, values, spec):
    """Relative change (in %) of the share f of every type value:
    - step: change from the previous crawl, f(t) / f(t-1) - 1
    - total: change since the first crawl of the window, f(t) / f(0) - 1
    and the limit of the y-axis shared by all type values."""
    step = shares[values].pct_change() * 100
    total = (shares[values] / shares[values].iloc[0] - 1) * 100
    main = [value for value in values if value in spec.main]
    # symmetric y-axis around 0, so that gains and losses look alike: large
    # enough for all lines and the bars of the main type values. Bars of
    # (small) secondary type values may exceed it, they are cut and labelled.
    limit = max(total.abs().max().max(), step[main].abs().max().max()) * 1.1
    return step, total, limit


def draw_panel(ax, shares, step, total, value, limit, spec):
    """Bars (change from the previous crawl) and line (overall trend) of
    one type value. Secondary type values have a grey italic title."""
    ax.axhline(0, color=TEXT_SECONDARY, linewidth=0.8, zorder=2)
    # bars: blue for an increase, orange for a decrease
    changes = step[value].iloc[1:]
    dates = shares['date'].iloc[1:]
    colors = [SERIES_COLORS[0] if v >= 0 else SERIES_COLORS[1]
              for v in changes]
    cut = 0.97 * limit
    ax.bar(dates, changes.clip(-cut, cut), width=18, color=colors,
           alpha=0.55, zorder=3)
    # labels of cut bars, staggered so that neighbouring ones don't overlap
    n_cut = 0
    for date, change in zip(dates, changes):
        if abs(change) > cut:
            y = (0.92 - 0.17 * (n_cut % 3)) * limit
            ax.text(date + pandas.Timedelta(days=12),
                    y if change > 0 else -y,
                    change_formatter(change, None), fontsize=8,
                    ha='left', va='top' if change > 0 else 'bottom',
                    color=TEXT_PRIMARY, zorder=5,
                    bbox=dict(boxstyle='square,pad=0.1', fc='white',
                              ec='none', alpha=0.8))
            n_cut += 1
    # line: overall trend since the first crawl
    ax.plot(shares['date'], total[value], '-o', color=TEXT_PRIMARY,
            linewidth=1.6, markersize=2.5, zorder=4)
    secondary = value not in spec.main
    ax.set_title('{} ({})'.format(spec.names[value], value),
                 loc='left', fontsize=12,
                 color=TEXT_SECONDARY if secondary else TEXT_PRIMARY,
                 fontstyle='italic' if secondary else 'normal')
    # absolute share in the first and the latest crawl, for context
    ax.set_title(first_last_share(shares, value),
                 loc='right', fontsize=10, color=TEXT_SECONDARY)
    set_date_axis(ax)
    style_axes(ax)
    ax.tick_params(labelsize=9)


def set_change_axis(ax, limit):
    ax.set_ylim(-limit, limit)
    ax.yaxis.set_major_locator(plt.MaxNLocator(5, symmetric=True))
    ax.yaxis.set_major_formatter(FuncFormatter(change_formatter))


def plot_evolution_grid(shares, values, spec, img_path):
    """One panel per type value, three per row, all on the same y-axis."""
    from matplotlib.legend_handler import HandlerTuple
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    step, total, limit = relative_changes(shares, values, spec)
    base_crawl = shares.index[0]

    ncols = 3
    nrows = -(-len(values) // ncols)
    height = 3.0 * nrows
    # header (title, subtitle, legend) has a fixed height in inches
    def y_from_top(inches):
        return 1 - inches / height

    fig, axes = plt.subplots(nrows, ncols, figsize=(14, height),
                             sharex=True, sharey=True, squeeze=False)
    for ax, value in zip(axes.flat, values):
        draw_panel(ax, shares, step, total, value, limit, spec)
    set_change_axis(axes.flat[0], limit)
    for i in range(len(values), nrows * ncols):
        axes.flat[i].set_visible(False)
        # shared x-axis: show the date labels on the panel above the gap
        if i >= ncols:
            axes.flat[i - ncols].xaxis.set_tick_params(labelbottom=True)
    fig.suptitle('Change in the share of HTML pages per {}, {}'
                 .format(spec.title, window_title(shares)),
                 x=0.01, y=y_from_top(0.09), ha='left', fontsize=16,
                 color=TEXT_PRIMARY)
    note = ''
    if spec.secondary:
        note = 'Grey italic titles: {}. '.format(spec.secondary_note)
    fig.text(0.01, y_from_top(0.32),
             'Relative change of the percentage of page captures ({}). '
             'Same y-axis in all panels; bars beyond it are cut and '
             'labelled.\n{}Top right: share of the {} in {} → {}.'
             .format(spec.source, note, spec.singular, shares.index[0],
                     shares.index[-1]),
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
    fig.savefig(img_path, dpi=EVOLUTION_DPI, facecolor='white')
    plt.close(fig)


def spread_labels(positions, min_gap):
    """Shift label positions (log10 space) apart by at least min_gap,
    keeping their order."""
    order = sorted(range(len(positions)), key=lambda i: positions[i])
    pos = list(positions)
    for k in range(1, len(order)):
        prev, cur = order[k - 1], order[k]
        if pos[cur] - pos[prev] < min_gap:
            pos[cur] = pos[prev] + min_gap
    # re-center the shifted block around the original mean
    shift = (sum(positions) - sum(pos)) / len(pos)
    return [p + shift for p in pos]


def plot_evolution_log(shares, values, spec, img_path):
    """All type values in a single plot, share on a log scale."""
    # main type values in color (8 hues x 3 line styles), secondary ones as
    # thin grey dashed lines
    fig, ax = plt.subplots(figsize=(12, 12))
    last = shares.iloc[-1]
    label_y = spread_labels([numpy.log10(last[value]) for value in values],
                            min_gap=0.075)
    x_end = shares['date'].iloc[-1]
    x_label = x_end + pandas.Timedelta(days=25)
    i_main = 0
    for i, value in enumerate(values):
        main = value in spec.main
        if main:
            color = SERIES_COLORS[i_main % len(SERIES_COLORS)]
            style = LINE_STYLES[(i_main // len(SERIES_COLORS)) % len(LINE_STYLES)]
            width, marker, text_color, text_style = 1.8, 'o', TEXT_PRIMARY, 'normal'
            i_main += 1
        else:
            color, style = SECONDARY_COLOR, '--'
            width, marker, text_color, text_style = 1.2, None, TEXT_SECONDARY, 'italic'
        ax.plot(shares['date'], shares[value], linestyle=style, color=color,
                linewidth=width, marker=marker, markersize=2.5,
                label='{} ({})'.format(spec.names[value], value),
                zorder=3 if main else 2)
        y = 10 ** label_y[i]
        ax.plot([x_end, x_label], [last[value], y], color=color,
                linewidth=0.6, linestyle=style, zorder=2)
        ax.text(x_label + pandas.Timedelta(days=5), y,
                '{} {}'.format(value, share_label(last[value])),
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
    ax.set_title('Share of HTML pages per {}, {}'
                 .format(spec.title, window_title(shares)),
                 loc='left', fontsize=15, color=TEXT_PRIMARY, pad=28)
    if spec.secondary:
        ax.text(0, 1.012, 'Grey dashed lines, italic labels: {}.'
                .format(spec.secondary_note),
                transform=ax.transAxes, ha='left', va='bottom',
                fontsize=10.5, color=TEXT_SECONDARY)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), ncol=4,
              frameon=False, fontsize=9, labelcolor=TEXT_PRIMARY,
              handlelength=3)
    fig.tight_layout()
    fig.savefig(img_path, dpi=EVOLUTION_DPI, facecolor='white')
    plt.close(fig)


def plot_evolution_panels(shares, values, spec, outdir):
    """One image per type value (same panel as in the grid, on the same
    y-axis for all type values, so that they stay comparable), written to
    outdir/<panel_dir>/<value>.png. Returns the image paths relative to
    outdir, in the order of the type values (by latest share)."""
    step, total, limit = relative_changes(shares, values, spec)
    os.makedirs(os.path.join(outdir, spec.panel_dir), exist_ok=True)
    paths = []
    for value in values:
        fig, ax = plt.subplots(figsize=(6.4, 3.4))
        draw_panel(ax, shares, step, total, value, limit, spec)
        set_change_axis(ax, limit)
        fig.tight_layout()
        path = '{}/{}.png'.format(spec.panel_dir, value)
        fig.savefig(os.path.join(outdir, path), dpi=EVOLUTION_DPI,
                    facecolor='white')
        plt.close(fig)
        paths.append(path)
    return paths


# filters the panels by the words typed into the search box: a panel is
# shown if a word is one of its codes (type value or alias), or the
# beginning (at least three letters) of a word of its name. Panels keep the
# order by the share in the latest crawl.
EVOLUTION_SEARCH_SCRIPT = """<script>
(function () {
  var input = document.getElementById('evolution-search');
  var panels = document.querySelectorAll('#evolution-panels .evolution-panel');
  var empty = document.getElementById('evolution-search-empty');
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


def write_evolution_html(shares, values, spec, paths, html_path):
    """HTML fragment to be included by a web page: a search box and the
    images of all type values, ordered by the share in the latest crawl."""
    example = ''
    if spec.search_example:
        example = ', e.g. ' + spec.search_example
    lines = ['<p><input type="search" id="evolution-search" '
             'placeholder="Search {}{}" '
             'aria-label="Search {} by code or name" '
             'style="width: 100%; box-sizing: border-box;"></p>'
             .format(spec.plural, example, spec.plural),
             '<p id="evolution-search-empty" hidden>'
             'No {} matches the search.</p>'.format(spec.singular),
             '<div id="evolution-panels">']
    for value, path in zip(values, paths):
        name = spec.names[value]
        kind = spec.main_kind if value in spec.main else spec.secondary_kind
        alt = ('{} ({}){}: change of the share of HTML pages from crawl '
               'to crawl and since {}; share in {}: {}, in {}: {}').format(
                   name, value, ', ' + kind if kind else '',
                   shares.index[0], shares.index[0],
                   share_label(shares[value].iloc[0]),
                   shares.index[-1], share_label(shares[value].iloc[-1]))
        codes = ' '.join([value] + spec.aliases.get(value, '').split())
        lines.append(
            '<div class="evolution-panel" data-codes="{}" data-name="{}">'
            '<img src="{}" alt="{}" loading="lazy" '
            'style="width: 100%; height: auto;"></div>'.format(
                html.escape(codes.lower()), html.escape(name.lower()),
                html.escape(path), html.escape(alt)))
    lines.append('</div>')
    with open(html_path, 'w') as f:
        f.write('\n'.join(lines) + '\n' + EVOLUTION_SEARCH_SCRIPT)


def write_evolution_counts(data, shares, values, spec, html_path):
    """HTML table to be included by a web page: pages, URLs and share of all
    type values in the latest crawl, and the relative change of the share
    since the first crawl. Secondary type values are in italics."""
    latest = data[data['crawl'] == shares.index[-1]].set_index('type')
    first, last = shares.iloc[0], shares.iloc[-1]
    lines = ['<table>',
             '<thead><tr><th>{}</th><th>Code</th><th>Pages</th>'
             '<th>URLs</th><th>Share</th><th>Change of share since {}</th>'
             '</tr></thead>'.format(html.escape(spec.singular.capitalize()),
                                    shares.index[0]),
             '<tbody>']
    for value in values:
        name = html.escape(spec.names[value])
        if value not in spec.main:
            name = '<em>{}</em>'.format(name)
        cells = ['{:,}'.format(latest.loc[value, 'pages']),
                 '{:,}'.format(latest.loc[value, 'urls']),
                 share_label(last[value]),
                 change_formatter((last[value] / first[value] - 1) * 100, None)]
        lines.append('<tr><td>{}</td><td>{}</td>{}</tr>'.format(
            name, html.escape(value),
            ''.join('<td style="text-align: right;">{}</td>'.format(cell)
                    for cell in cells)))
    lines.extend(['</tbody>', '</table>'])
    with open(html_path, 'w') as f:
        f.write('\n'.join(lines) + '\n')
