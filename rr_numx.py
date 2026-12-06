"""Generic number-mention extraction for Report Reader texts."""
import re

UNITS = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
         'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
         'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
         'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60,
         'seventy': 70, 'eighty': 80, 'ninety': 90}
MULTS = {'hundred': 100, 'thousand': 1e3, 'lakh': 1e5, 'lakhs': 1e5, 'crore': 1e7, 'crores': 1e7,
         'million': 1e6, 'billion': 1e9}
SCALES = {'lakh': 1e5, 'lakhs': 1e5, 'crore': 1e7, 'crores': 1e7, 'cr': 1e7, 'million': 1e6,
          'mn': 1e6, 'billion': 1e9, 'bn': 1e9, 'thousand': 1e3}

WORD = r'(?:' + '|'.join(sorted(list(UNITS) + ['hundred', 'thousand'], key=len, reverse=True)) + r')'
WORDNUM = WORD + r'(?:(?:[\s-]+|\s+and\s+)' + WORD + r')*'
DIGNUM = r'\d[\d,]*(?:\.\d+)?|\.\d+'
SCALE = r'(?:lakhs?|crores?|cr|million|mn|billion|bn|thousand)\b'
CUR = r'(?:\bRs\.?|₹|\bINR|\bRupees)'

MENTION = re.compile(
    r'(?P<cur>' + CUR + r'\s*)?(?<![A-Za-z\d.])(?P<num>' + DIGNUM + r'|\b' + WORDNUM + r'\b)'
    r'(?P<scale>\s*' + SCALE + r')?(?P<rup>\s+rupees)?(?P<pct>\s*(?:%|per\s*cent|percent))?',
    re.I)


def words_to_num(s):
    toks = [t for t in re.split(r'[\s-]+', s.lower()) if t and t != 'and']
    total, cur = 0, 0
    for t in toks:
        if t in UNITS:
            cur += UNITS[t]
        elif t == 'hundred':
            cur = (cur or 1) * 100
        elif t == 'thousand':
            total += (cur or 1) * 1000
            cur = 0
    return total + cur


def parse_num(s):
    s = s.strip()
    if re.match(r'^[\d.,]+$', s):
        return float(s.replace(',', ''))
    return float(words_to_num(s))


YEARLIKE = re.compile(r'^(19|20)\d\d$')


def mentions(text):
    """Return list of dicts: value (scaled), money, pct, start, end, raw, after, before."""
    out = []
    for m in MENTION.finditer(text):
        raw = m.group(0)
        num = m.group('num')
        if not re.search(r'\d', num) and not re.search(WORD, num, re.I):
            continue
        try:
            v = parse_num(num)
        except ValueError:
            continue
        sc = m.group('scale')
        if sc:
            v *= SCALES[sc.strip().lower()]
        if not re.search(r'\d', num) and v == 1 and not sc and not re.match(r'\s*(?:-|\s)?(?:tower|floor|apartment|pool|hundred|thousand|lakh|crore|million|billion|per)', text[m.end():m.end() + 20], re.I):
            continue
        cur = bool(m.group('cur')) or bool(m.group('rup'))
        pct = bool(m.group('pct'))
        isyear = bool(YEARLIKE.match(num)) and not sc and not cur and not pct
        # years written like 2021-22 / FY22: skip the year part handled by caller
        before = text[max(0, m.start() - 160):m.start()]
        after = text[m.end():m.end() + 80]
        if re.match(r'^-\d', after) or re.search(r'(FY|fy|FY\s|March\s|fiscal\s)$', before[-7:]):
            isyear = True
        out.append(dict(v=v, money=cur, pct=pct, year=isyear, scaled=bool(sc), s=m.start(), e=m.end(),
                        raw=raw, after=after, before=before, word=not re.search(r'\d', num)))
    return out


def sentences(text):
    """Split into sentence-ish chunks with offsets (also split table rows and bullets)."""
    res = []
    for m in re.finditer(r'[^\n]+', text):
        line, off = m.group(0), m.start()
        if line.strip().startswith('|'):
            res.append((off, line))
            continue
        start = 0
        for sm in re.finditer(r'(?<!\bRs)(?<!\bNo)(?<!\bSt)\.(?=\s+[A-Z"*(])|[;:](?=\s)', line):
            res.append((off + start, line[start:sm.end()]))
            start = sm.end()
        res.append((off + start, line[start:]))
    return [(o, s) for o, s in res if s.strip()]
