"""Draw the benchmark charts as static SVG files (standard library only).

Usage (from the project root): python docs/benchmark/make_charts.py
The numbers are copied from docs/BENCHMARK.md; change both together.
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent
TEXT, MUTED, GRID, SURFACE = '#191919', '#666666', '#e3e3e3', '#ffffff'
VERSION_COLOR = {'v4': '#257de0', 'v7': '#f47230', 'v8': '#00b894'}  # fixed order, one colour per version
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


def text(x, y, s, size=13, color=TEXT, anchor='middle', weight='normal'):
    return (f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{color}' "
            f"text-anchor='{anchor}' font-weight='{weight}'>{escape(str(s))}</text>")


def bar(x, y, w, h, color, tip):
    # Rounded top (data end), square base on the baseline.
    r = min(4, w / 2, h)
    path = (f"M{x:.1f},{y + h:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
            f"H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} V{y + h:.1f} Z")
    return f"<path d='{path}' fill='{color}'><title>{escape(tip)}</title></path>"


def svg(width, height, title, subtitle, body):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
            f"viewBox='0 0 {width} {height}' role='img' aria-label='{escape(title)}'>"
            f"<rect width='100%' height='100%' fill='{SURFACE}'/>"
            + text(20, 30, title, 17, anchor='start', weight='600')
            + text(20, 52, subtitle, 12, MUTED, anchor='start') + ''.join(body) + '</svg>\n')


def legend(x, y, names):
    parts = []
    for name in names:
        parts.append(f"<rect x='{x}' y='{y - 10}' width='12' height='12' rx='2' fill='{VERSION_COLOR[name]}'/>")
        parts.append(text(x + 18, y, name, 12, anchor='start'))
        x += 60
    return parts


def panels(title, subtitle, groups, filename, height=330, panel_w=210, unit='', note=''):
    """groups: list of (panel title, {version: value}, max). One y-scale per panel."""
    width = 20 + len(groups) * (panel_w + 20)
    top, base = 100, height - 45
    body = [text(20, height - 8, note, 11, MUTED, anchor='start')] if note else []
    for i, (name, values, top_value) in enumerate(groups):
        x0 = 30 + i * (panel_w + 20)
        body.append(text(x0 + panel_w / 2, top - 12, name, 13, weight='600'))
        body.append(f"<line x1='{x0}' y1='{base}' x2='{x0 + panel_w - 10}' y2='{base}' stroke='{GRID}'/>")
        bw, gap = 44, 14
        start = x0 + (panel_w - 10 - (len(values) * bw + (len(values) - 1) * gap)) / 2
        for j, (version, value) in enumerate(values.items()):
            h = (base - top) * value / top_value
            x = start + j * (bw + gap)
            body.append(bar(x, base - h, bw, h, VERSION_COLOR[version], f'{version} {name}: {value}{unit}'))
            body.append(text(x + bw / 2, base - h - 6, f'{value}{unit}'.replace('.', ','), 13, weight='600'))
            body.append(text(x + bw / 2, base + 17, version, 12, MUTED))
    (OUT / filename).write_text(svg(width, height, title, subtitle, body), encoding='utf-8', newline='\n')


def trend(filename):
    """Sealed test of each version v4-v8 (manual reading); v6 never had one."""
    tests = ['v4\n1° test', 'v5\n2° test', 'v6\nnessun test', 'v7\n3° test', 'v8\n4° test']
    correct, false = [266, 260, None, 259, 247], [15, 16, None, 14, 13]
    width, height = 760, 345
    body = []
    for p, (name, values, lo, hi) in enumerate([('Risposte giuste (su 300, asse da 200)', correct, 200, 300),
                                                 ('Risposte false o fuorvianti', false, 0, 20)]):
        x0, w, top, base = 40 + p * 370, 320, 100, 270
        body.append(text(x0 + w / 2, 82, name, 13, weight='600'))
        for tick in (lo, (lo + hi) // 2, hi):
            y = base - (base - top) * (tick - lo) / (hi - lo)
            body.append(f"<line x1='{x0}' y1='{y:.1f}' x2='{x0 + w}' y2='{y:.1f}' stroke='{GRID}'/>")
            body.append(text(x0 - 6, y + 4, tick, 11, MUTED, anchor='end'))
        points = []
        for i, v in enumerate(values):
            x = x0 + 25 + i * (w - 50) / 4
            for k, line in enumerate(tests[i].split('\n')):
                body.append(text(x, base + 17 + k * 14, line, 11 if k else 12, MUTED if k else TEXT,
                                 weight='normal' if k else '600'))
            if v is None:
                body.append(text(x, (top + base) / 2, 'n.d.', 12, MUTED))
                continue
            y = base - (base - top) * (v - lo) / (hi - lo)
            points.append((x, y, v))
        body.append("<polyline fill='none' stroke='%s' stroke-width='2' stroke-dasharray='4 3' points='%s'/>" % (
            GRID, ' '.join(f'{x:.1f},{y:.1f}' for x, y, _ in points)))
        for x, y, v in points:
            body.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5' fill='{TEXT}' stroke='{SURFACE}' stroke-width='2'>"
                        f"<title>{v}</title></circle>")
            body.append(text(x, y - 10, v, 12, weight='600'))
    sub = 'Ogni test ha domande diverse, quindi i punti non sono la stessa misura (confronto vero: grafico 1).'
    body.append(text(20, height - 8, 'n.d. = dato non disponibile: la v6 non è mai stata misurata su un test sigillato.', 11, MUTED, anchor='start'))
    (OUT / filename).write_text(svg(width, height, 'Il test sigillato di ogni versione, dalla v4 alla v8', sub, body),
                                encoding='utf-8', newline='\n')


def false_split(filename):
    """False answers per version on the same questions: other department vs other causes (stacked)."""
    data = {'v4': (3, 9), 'v7': (7, 7), 'v8': (5, 8)}
    seg = {'Domande di altri reparti o con inganno': '#3d3d3d', 'Altre cause': '#a6a6a6'}
    width, height, top, base = 520, 330, 110, 285
    body = []
    x = 20
    for name, color in seg.items():
        body.append(f"<rect x='{x}' y='72' width='12' height='12' rx='2' fill='{color}'/>")
        body.append(text(x + 18, 82, name, 12, anchor='start'))
        x += 270
    body.append(f"<line x1='60' y1='{base}' x2='480' y2='{base}' stroke='{GRID}'/>")
    scale = (base - top) / 16
    for i, (version, (a, b)) in enumerate(data.items()):
        x = 100 + i * 130
        h_b = b * scale
        h_a = a * scale
        body.append(f"<rect x='{x}' y='{base - h_a:.1f}' width='60' height='{h_a:.1f}' fill='{seg['Domande di altri reparti o con inganno']}'>"
                    f"<title>{version} altri reparti: {a}</title></rect>")
        body.append(bar(x, base - h_a - h_b, 60, h_b - 2, seg['Altre cause'], f'{version} altre cause: {b}'))
        body.append(text(x + 30, base - h_a / 2 + 4, a, 12, SURFACE, weight='600'))
        body.append(text(x + 30, base - h_a - h_b / 2 + 4, b, 12, TEXT, weight='600'))
        body.append(text(x + 30, base - h_a - h_b - 8, f'totale {a + b}', 12, weight='600'))
        body.append(text(x + 30, base + 17, version, 12, MUTED))
    sub = 'Stesse 300 domande. Il numero resta 12-14; cambia il tipo di errore.'
    (OUT / filename).write_text(svg(width, height, 'Da dove vengono le risposte false', sub, body),
                                encoding='utf-8', newline='\n')


def dev_vs_sealed(filename):
    """False answers promised by development cases vs measured on new questions."""
    width, height, top, base = 560, 320, 100, 270
    body = []
    colors = {'Casi di sviluppo (267)': '#a6a6a6', 'Domande nuove (300)': '#3d3d3d'}
    x = 20
    for name, color in colors.items():
        body.append(f"<rect x='{x}' y='72' width='12' height='12' rx='2' fill='{color}'/>")
        body.append(text(x + 18, 82, name, 12, anchor='start'))
        x += 200
    body.append(f"<line x1='60' y1='{base}' x2='520' y2='{base}' stroke='{GRID}'/>")
    scale = (base - top) / 16
    for i, (version, dev, new) in enumerate([('v7', 12, 14), ('v8', 2, 13)]):
        x0 = 120 + i * 210
        for j, (value, color, label) in enumerate([(dev, '#a6a6a6', 'sviluppo'), (new, '#3d3d3d', 'nuove')]):
            x = x0 + j * 64
            h = value * scale
            body.append(bar(x, base - h, 54, h, color, f'{version} {label}: {value}'))
            body.append(text(x + 27, base - h - 6, value, 13, weight='600'))
        body.append(text(x0 + 59, base + 18, version, 12, MUTED))
    sub = 'Risposte false o fuorvianti: in sviluppo la v8 sembrava risolvere il problema, su domande nuove no.'
    (OUT / filename).write_text(svg(width, height, 'Sviluppo contro domande nuove', sub, body),
                                encoding='utf-8', newline='\n')


panels('Stesse 300 domande: tre versioni a confronto',
       'Quarto test sigillato, stesso voto severo e lettura a mano. Più alto è meglio solo per "giuste".',
       [('Giuste', {'v4': 242, 'v7': 256, 'v8': 247}, 300),
        ('False o fuorvianti', {'v4': 12, 'v7': 14, 'v8': 13}, 20),
        ('Senza risposta*', {'v4': 37, 'v7': 30, 'v8': 28}, 45)],
       '1_stesse_domande.svg', note='* la risposta era nei documenti, ma non è stata data. Ogni riquadro ha la sua scala.')
trend('2_test_sigillati.svg')
false_split('3_tipi_di_errore.svg')
dev_vs_sealed('4_sviluppo_contro_nuove.svg')
panels('Tempo e chiamate al modello',
       'Stesse 300 domande, GPU portatile da 8 GB, tutto in locale a costo zero.',
       [('Secondi medi per domanda', {'v4': 0.4, 'v7': 3.9, 'v8': 3.2}, 4.5),
        ('Chiamate al modello (300 domande)', {'v4': 193, 'v7': 828, 'v8': 872}, 1000)],
       '5_tempo_chiamate.svg', panel_w=260,
       note='La v4 è veloce perché 107 domande su 300 si fermano alla ricerca per parole, senza chiamare il modello.')
print('written', sorted(p.name for p in OUT.glob('*.svg')))
