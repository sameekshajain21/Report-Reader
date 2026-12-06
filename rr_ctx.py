"""Build per-mention context: clause, local text, table row label/headers, year, flags."""
import re
from rr_numx import mentions

YEAR_PATS = [
    (re.compile(r'\bFY\s?(\d{2,4})(?:\s?-\s?(\d{2,4}))?', re.I), 'fy'),
    (re.compile(r'\b(?:fiscal|financial year)\s+(\d{4})', re.I), 'fiscal'),
    (re.compile(r'\byear ended March,?\s+(\d{4})', re.I), 'ym'),
    (re.compile(r'\b((?:19|20)\d\d)\s?-\s?(\d{2,4})\b'), 'range'),
    (re.compile(r'(?<![₹\d,.])(?<!Rs )(?<!Rs\. )(?<!INR )\b((?:19|20)\d\d)\b(?![.,]\d)(?!\s*(?:crore|cr\b|lakh|million|billion|apartments|acres|quintals|tonnes|beds|admissions|doctors))'), 'plain'),
]


def year_val(m, kind):
    g1 = m.group(1)
    if kind in ('fy', 'range') and m.lastindex and m.lastindex >= 2 and m.group(2):
        g2 = m.group(2)
        y = int(g2)
        if y < 100:
            y += 2000
        return y
    y = int(g1)
    if y < 100:
        y += 2000
    return y


def find_years(text):
    """Return list of (start, end, year) spans, non-overlapping, earliest pattern wins."""
    taken = []
    out = []
    for pat, kind in YEAR_PATS:
        for m in pat.finditer(text):
            if any(not (m.end() <= a or m.start() >= b) for a, b in taken):
                continue
            y = year_val(m, kind)
            if 1990 <= y <= 2040:
                taken.append((m.start(), m.end()))
                out.append((m.start(), m.end(), y))
    return sorted(out)


CLAUSE_SPLIT = re.compile(r'(?<!\bRs)(?<!\bNo)(?<!\bSt)(?<!\bMr)(?<!\bDr)\.(?=\s+[A-Z"*(\-])|\n|;\s|\?\s|(?<=\b[QA]):\s')


def clauses(text):
    out, start = [], 0
    for m in CLAUSE_SPLIT.finditer(text):
        out.append((start, m.end()))
        start = m.end()
    out.append((start, len(text)))
    return [(a, b) for a, b in out if text[a:b].strip()]


def table_info(text):
    """Map each table cell span to (row_label, header) strings."""
    info = []
    lines = list(re.finditer(r'[^\n]+', text))
    SEP = re.compile(r'^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$')
    header = None
    for k, lm in enumerate(lines):
        line = lm.group(0)
        if not line.strip().startswith('|'):
            header = None
            continue
        if SEP.match(line):
            continue
        cells = list(re.finditer(r'\|([^|]*)', line))
        if line.rstrip().endswith('|'):
            cells = cells[:-1]
        texts = [c.group(1).strip() for c in cells]
        nxt = lines[k + 1].group(0) if k + 1 < len(lines) else ''
        if SEP.match(nxt) or header is None:
            header = texts
            if SEP.match(nxt):
                continue
            continue
        for i_, c in enumerate(cells):
            a = lm.start() + c.start(1)
            b = lm.start() + c.end(1)
            info.append((a, b, texts[0], header[i_] if i_ < len(header) else '', header, i_, texts))
    return info


def contexts(text):
    ms = mentions(text)
    yrs = find_years(text)
    cls = clauses(text)
    tinfo = table_info(text)
    # drop mentions that are actually years / inside year spans
    keep = []
    for m in ms:
        if any(a <= m['s'] < b for a, b, _ in yrs) and not m['money'] and not m['pct'] and not m['scaled']:
            continue
        if m['year']:
            continue
        keep.append(m)
    for i, m in enumerate(keep):
        ca, cb = next(((a, b) for a, b in cls if a <= m['s'] < b), (0, len(text)))
        m['clause'] = text[ca:cb]
        prev_end = max([k['e'] for k in keep if ca <= k['s'] < m['s']] + [ca])
        m['local'] = text[prev_end:m['s']]
        nxt = min([k['s'] for k in keep if m['e'] <= k['s'] < cb] + [cb])
        m['post'] = text[m['e']:nxt]
        m['table'] = None
        for a, b, row, hdr, headers, ci, cells in tinfo:
            if a <= m['s'] < b:
                m['table'] = dict(row=row, hdr=hdr, headers=headers, col=ci, cells=cells)
        # year: in clause, nearest year span (prefer within local/post)
        cy = [(abs((ya + yb) / 2 - m['s']), y, ya) for ya, yb, y in yrs if ca <= ya < cb]
        m['years_clause'] = [y for _, y, _ in sorted(cy)]
        m['near_year'] = sorted(cy)[0][1] if cy else None
        m['clause_span'] = (ca, cb)
    return keep, yrs
