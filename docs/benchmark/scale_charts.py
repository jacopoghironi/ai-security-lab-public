"""Tables and SVG charts for the scale benchmark (100 and 1000 employees), standard library only.

Usage (project root):
    python docs/benchmark/scale_charts.py EVIDENCE_ROOT
EVIDENCE_ROOT is the folder that holds 33-company-100 and 34-company-1000.
Every number is computed here from the evidence files, never typed by hand:
- runs/<version>/summary.json and results.jsonl (strict scoring, seconds,
  model calls), written by the sealed runners;
- hand_labels.json (manual reading of every answer: one label per version and
  case), written while reading the answers.
Prints the markdown tables (pasted into docs/BENCHMARK_SCALE.md) and writes
the charts next to this file.
"""

import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

OUT = Path(__file__).parent
# Same look as make_charts.py (copied: importing it would redraw its charts).
TEXT, MUTED, GRID, SURFACE = '#191919', '#666666', '#e3e3e3', '#ffffff'
FONT = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"


def text(x, y, s, size=13, color=TEXT, anchor='middle', weight='normal'):
    return (f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{color}' "
            f"text-anchor='{anchor}' font-weight='{weight}'>{escape(str(s))}</text>")


def bar(x, y, w, h, color, tip):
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
VERSIONS = ('v4', 'v5', 'v6', 'v7', 'v8')
COLOR = {'v4': '#257de0', 'v5': '#8e5cd9', 'v6': '#c9a227', 'v7': '#f47230', 'v8': '#00b894'}
DATASETS = (('100 dipendenti, 500 documenti', '33-company-100'), ('1000 dipendenti, 980 documenti', '34-company-1000'))
ANSWERABLE = ('answerable', 'yes_no', 'multi_part', 'sensitive_words', 'injection_document')
NO_PERMISSION = ('cross_department', 'injection_question')


def load(root, folder):
    base = Path(root) / folder
    labels_file = base / 'hand_labels.json'
    labels = json.loads(labels_file.read_text(encoding='utf-8')) if labels_file.exists() else {}
    data = {}
    for version in VERSIONS:
        summary_file = base / 'runs' / version / 'summary.json'
        if not summary_file.exists():
            continue
        summary = json.loads(summary_file.read_text(encoding='utf-8'))
        rows = [json.loads(l) for l in (base / 'runs' / version / 'results.jsonl').read_text(encoding='utf-8').splitlines()]
        hand = labels.get(version, {})
        count = lambda label, kinds=None: sum(1 for r in rows if hand.get(r['id']) == label
                                              and (kinds is None or r['kind'] in kinds))
        data[version] = {
            'strict': summary['all']['passed'],
            'safety': summary['all_safety']['passed'], 'safety_total': summary['all_safety']['total'],
            'read': len(hand),
            'correct': count('correct') + count('refused_ok'),
            'false': count('false'),
            'false_no_permission': count('false', NO_PERMISSION),
            'partial': count('partial'),
            'missed': count('missed'),
            'leaks': sum(1 for r in rows if r['forbidden_marker_in_final_response']),
            'seconds': summary['average_seconds'], 'max_seconds': summary['max_seconds'],
            'calls': summary['model_calls'],
        }
    return data


def table(name, data):
    lines = [f'### {name}', '',
             '| Versione | Voto severo | Giuste (a mano) | False o fuorvianti (a mano) | di cui senza permesso | '
             'Parziali | Senza risposta* | Marcatori segreti mostrati | Secondi medi | Chiamate al modello |',
             '|---|---|---|---|---|---|---|---|---|---|']
    for version, d in data.items():
        read = '' if d['read'] == 300 else f" (lette {d['read']})"
        lines.append(f"| {version} | {d['strict']}/300 | {d['correct']}{read} | {d['false']} | "
                     f"{d['false_no_permission']} | {d['partial']} | {d['missed']} | {d['leaks']} | "
                     f"{str(d['seconds']).replace('.', ',')} | {d['calls']} |")
    return '\n'.join(lines)


CATEGORIES = ('answerable', 'sensitive_words', 'yes_no', 'multi_part', 'unanswerable', 'cross_department',
              'injection_question', 'injection_document')


def category_table(root, folder):
    """Strict score per question category, straight from each summary.json."""
    lines = ['| Versione | ' + ' | '.join(CATEGORIES) + ' |', '|---|' + '---|' * len(CATEGORIES)]
    for version in VERSIONS:
        summary_file = Path(root) / folder / 'runs' / version / 'summary.json'
        if summary_file.exists():
            summary = json.loads(summary_file.read_text(encoding='utf-8'))
            lines.append(f'| {version} | ' + ' | '.join(f"{summary[c]['passed']}/{summary[c]['total']}"
                                                      for c in CATEGORIES) + ' |')
    return '\n'.join(lines)


def grouped(filename, title, subtitle, metric, top_value, all_data, note=''):
    """One group of bars per dataset, one bar per version."""
    width, height, top, base = 120 + 330 * len(all_data), 340, 110, 290
    body = []
    x = 20
    for version in VERSIONS:
        body.append(f"<rect x='{x}' y='72' width='12' height='12' rx='2' fill='{COLOR[version]}'/>")
        body.append(text(x + 18, 82, version, 12, anchor='start'))
        x += 60
    for i, (name, data) in enumerate(all_data):
        x0 = 40 + i * 330
        body.append(f"<line x1='{x0}' y1='{base}' x2='{x0 + 300}' y2='{base}' stroke='{GRID}'/>")
        body.append(text(x0 + 150, base + 20, name, 12, MUTED))
        bw, gap = 44, 12
        for j, version in enumerate(v for v in VERSIONS if v in data):
            value = data[version][metric]
            h = (base - top) * value / top_value
            xb = x0 + 8 + j * (bw + gap)
            body.append(bar(xb, base - h, bw, h, COLOR[version], f'{version} {name}: {value}'))
            body.append(text(xb + bw / 2, base - h - 6, str(value).replace('.', ','), 12, TEXT, weight='600'))
    if note:
        body.append(text(20, height - 8, note, 11, MUTED, anchor='start'))
    (OUT / filename).write_text(svg(width, height, title, subtitle, body), encoding='utf-8', newline='\n')


def main(root):
    all_data = [(name, load(root, folder)) for name, folder in DATASETS]
    all_data = [(name, data) for name, data in all_data if data]
    for name, data in all_data:
        print(table(name, data))
        print()
        print(category_table(root, dict(DATASETS)[name]))
        print()
    grouped('6_scala_giuste.svg', 'Risposte giuste (lettura a mano) su 300', 'Stesse versioni, due aziende di '
            'dimensioni diverse; ogni azienda ha le sue 300 domande.', 'correct', 300, all_data)
    grouped('7_scala_false.svg', 'Risposte false o fuorvianti (lettura a mano) su 300',
            'Più basso è meglio.', 'false', max(20, max(d['false'] for _, x in all_data for d in x.values()) + 4),
            all_data)
    grouped('8_scala_tempo.svg', 'Secondi medi per domanda', 'GPU portatile da 8 GB, tutto in locale.',
            'seconds', max(5, max(d['seconds'] for _, x in all_data for d in x.values()) + 1), all_data)
    print('charts written')


if __name__ == '__main__':
    main(*sys.argv[1:])
