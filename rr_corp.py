"""Corporate multi-period extraction: per-year revenue / operating expenses / operating profit."""
import re
from rr_numx import mentions

ABS_PATS = [
    re.compile(r'\bFY\s?((?:19|20)\d\d)\s?-\s?(\d{2,4})\b', re.I),
    re.compile(r'(?<![₹\d,.])\b((?:19|20)\d\d)\s?-\s?(\d{2})\b(?![.,]\d)'),
    re.compile(r'\b(?:FY|fiscal year|fiscal|financial year)\s?((?:19|20)?\d\d)\b', re.I),
    re.compile(r'\byear ended (?:31 )?March,?\s+((?:19|20)\d\d)\b', re.I),
    re.compile(r'\bMarch\s+((?:19|20)\d\d)\b', re.I),
]
REL_EXPL = re.compile(r'\b(?:the |that |in the )?(?:year|one|period)\s+(?:that\s+|which\s+)?(?:came\s+)?(?:just\s+)?'
                      r'(followed|following|after|before|preceding|prior to|ahead of)\s+(?:the\s+)?$', re.I)
REL_PATS = [
    (re.compile(r'\b(?:the )?(?:latest|most recent|last|final) (?:year|period),?\s*(?:which|that|one that)\s+(?:follows|followed|comes after|came after|is the year after)\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), +1, 'expl'),
    (re.compile(r'\b(?:the )?following (?:year|period),\s*(?:i\.e\.\s*)?(?:immediately |just |right |directly )?after\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), +1, 'expl'),
    (re.compile(r'\ba year (?:earlier|before) than\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), -1, 'expl'),
    (re.compile(r'\bthat same (?:preceding|previous|prior|following) (?:year|period)', re.I), 0, 'same'),
    (re.compile(r'\b(?:in )?the (?:year|one|period) (?:in )?between\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), +1, 'expl'),
    (re.compile(r'\b(?:in )?the (?:year|one|period) (?:in )?between\b(?!\s+(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), 0, 'between'),
    (re.compile(r'\b(?:the |that |in the |in that )?(?:year|period|one) (?:that |which )?(?:came )?(?:just |immediately |straight |directly |right )?(?:followed|following|after)\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), +1, 'expl'),
    (re.compile(r'\b(?:the |that |in the )?(?:year|period|one) (?:that |which )?(?:came |ended )?(?:just |immediately |right |directly )?(?:before|preceding|preceded|prior to|ahead of|came before)\s+(?=(?:the )?(?:FY|fiscal|year ended|March|(?:19|20)\d\d))', re.I), -1, 'expl'),
    (re.compile(r'\b(?:in )?that following (?:year|period)|\bthat (?:same )?year\b|\bthe same (?:year|period)\b', re.I), 0, 'same'),
    (re.compile(r'\bthe (?:year|period|one) (?:immediately |just |right )?(?:following|after) (?:it|that)\b|\b(?:in )?(?:the )?following (?:year|period)|\bthe next (?:year|period)|\bthe year (?:that )?followed\b|\bthe following one\b|\bthe (?:fiscal |financial )?(?:year|period) (?:immediately |just |directly )?following\b(?!\s+(?:the\s+)?(?:FY|fiscal|financial|year ended|March|\d|it\b|that\b))', re.I), +1, 'ctx'),
    (re.compile(r'\b(?:(?:the|that) )?(?:preceding|previous|prior)[ -](?:year|period)|\ba year (?:earlier|before)|\bthe year before(?: it| that)?\b|\bthe year that came (?:just )?before it|\bthe year preceding it', re.I), -1, 'ctx'),
    (re.compile(r'\b(?:the|that) (?:same )?(?:latest|most recent|last) (?:completed )?(?:year|period)', re.I), 0, 'latest'),
    (re.compile(r'\b(?:the )?earliest (?:year|period)', re.I), 0, 'earliest'),
    (re.compile(r'\bthe base (?:year|period)|before the (?:period under review|review period)|the year before the (?:period|review)', re.I), 0, 'base'),
]
COMPAR2 = re.compile(r'(?:\bagainst|compared with|compared to|\bthan|\bversus|\bover|\bfrom the level|\bup from|\bdown from)\s+(?:[^,;.\n|]|(?<=\d)[,.](?=\d)|(?<=\bRs)\.){0,55}\b(?:in|for|of)\s*(?:the\s*)?$', re.I)
COMPAR = re.compile(r'(?:\bover|\bthan|compared with|compared to|against|versus|vs\.?|\bfrom|relative to|\babove|\bbelow|up on|down on|improvement on|increase on|rise on|(?:%|cent)\s+on)\b[^,;.\n|]{0,12}$', re.I)

OWN_SUFFIX = r'(?:Technologies|Holdings|Industries|Enterprises|Limited|Ltd|Group|Corp|Corporation|Systems|Infra|Motors|Foods|Textiles|Pharma|Chemicals|Logistics|Industries)'


COMPAR3 = re.compile(r'\b(?:above|below|ahead of|short of|behind|beyond)\s+(?:the\s+)?(?:\w+\s+){0,2}$', re.I)

MOVEDFROM = re.compile(r'\b(?:moved|changed|shifted|rose|fell|grew|declined|increased|decreased|climbed|dropped|slipped|went)\s+(?:up\s+|down\s+|only\s+|slightly\s+)?from\s+[^,;.\n|\d]{0,55}\b(?:in|for|of)\s*(?:the\s*)?$', re.I)


def _iscomp(text, p):
    return bool(COMPAR.search(text[max(0, p - 60):p])) or bool(COMPAR2.search(text[max(0, p - 80):p])) or bool(COMPAR3.search(text[max(0, p - 40):p]))


def norm_year(g1, g2=None):
    y = int(g1)
    if g2:
        y2 = int(g2)
        if y2 < 100:
            y2 += (y // 100) * 100
            if y2 < y:
                y2 += 100
        return y2
    if y < 100:
        y += 2000
    return y


def abs_years(text):
    out, taken = [], []
    for p in ABS_PATS:
        for m in p.finditer(text):
            if any(not (m.end() <= a or m.start() >= b) for a, b in taken):
                continue
            g = m.groups()
            y = norm_year(g[0], g[1] if len(g) > 1 else None)
            if 1995 <= y <= 2035:
                taken.append((m.start(), m.end()))
                out.append([m.start(), m.end(), y, 'abs'])
    return sorted(out)


def entities(text):
    title = text.strip().split('\n')[0]
    names = re.findall(r'\b([A-Z][a-z]{3,})\s+' + OWN_SUFFIX + r'\b', text)
    own = None
    tn = re.findall(r'\b([A-Z][a-z]{3,})\s+' + OWN_SUFFIX + r'\b', title)
    if tn:
        own = tn[0]
    elif names:
        for mm in re.finditer(r'\b([A-Z][a-z]{3,})\s+' + OWN_SUFFIX + r'\b', text):
            if not re.search(r'rival|peer|competitor|against|compared|versus|vs\.?|comparison', text[max(0, mm.start() - 50):mm.start()], re.I):
                own = mm.group(1)
                break
        if own is None:
            from collections import Counter
            own = Counter(names).most_common(1)[0][0]
    others = set()
    for mm in re.finditer(r'\b([A-Z][a-z]{3,})\s+(' + OWN_SUFFIX + r')\b', text):
        n = mm.group(1)
        if n == own:
            continue
        if re.match(r'\s*(?:maker|firm|company|producer|player|group)\b', text[mm.end():mm.end() + 12], re.I):
            continue
        if mm.group(2) in ('Corp', 'Corporation') or re.search(r'rival|peer|competitor|comparison|versus|against|compared', text[max(0, mm.start() - 80):mm.start()], re.I):
            others.add(n)
    if not others:
        others = set(n for n in names if n != own and not re.search(r'\b' + n + r'[- ]based', text))
    return own, others


def anchors(text):
    """Time anchors with resolved years. Returns list of [s, e, year, kind, comparative]."""
    A = abs_years(text)
    rels = []
    for p, delta, kind in REL_PATS:
        for m in p.finditer(text):
            if any(not (m.end() <= a[0] or m.start() >= a[1]) for a in A + rels):
                continue
            rels.append([m.start(), m.end(), None, kind, delta])
    # explicit relative: attach to following abs year
    allx = sorted(A + rels, key=lambda x: x[0])
    for r in allx:
        if r[3] == 'expl':
            nxt = [a for a in A if a[0] >= r[1] - 1 and a[0] - r[1] < 30]
            if nxt:
                r[2] = nxt[0][2] + r[4]
                nxt[0][3] = 'consumed'
    # a report may name a year once and call it "the following year" from then on
    alias_fw = None
    for r in allx:
        if r[3] == 'expl' and r[4] == +1 and r[2] is not None:
            win = text[max(0, r[0] - 25):r[1] + 90]
            if re.search(r'\bfollowing (?:year|period)\s+after\b', text[max(0, r[0] - 25):r[1] + 5], re.I) or \
                    re.search(r'(?:call|calls|called|refer to as|referred to as|described as|known as)\s+(?:it\s+)?(?:as\s+)?["“]?the following (?:year|period)', win, re.I):
                alias_fw = (r[0], r[2])
                break
    result_years = sorted(set(a[2] for a in A if a[3] == 'abs' and not re.search(r'guidance|forecast|outlook|expect|target|projection|plan',
                                                                   text[max(0, a[0] - 120):a[1] + 60], re.I)))
    explicit_with_data = set(result_years)
    ctx = None
    seen_rel = {}
    last_following = None
    for r in allx:
        if r[3] == 'expl' and r[4] == +1 and r[2] is not None:
            last_following = r[2]
        if r[3] == 'abs':
            if not _iscomp(text, r[0]):
                ctx = r[2]
            continue
        if r[3] == 'consumed':
            continue
        if r[3] == 'expl':
            if r[2] is not None and not _iscomp(text, r[0]):
                ctx = r[2]
            continue
        if r[3] == 'same':
            r[2] = last_following if (re.search(r'following', text[r[0]:r[1]], re.I) and last_following) else ctx
            continue
        if r[3] == 'ctx':
            _pv = [x for x in allx if x[1] <= r[0] and x[2] is not None and x[3] != 'consumed']
            if _pv and _pv[-1][3] == 'ctx' and (_pv[-1][4] > 0) == (r[4] > 0) and re.match(r'^\s*[.:]?\s*\*\*\s*$', text[_pv[-1][1]:r[0]]):
                r[2] = _pv[-1][2]
                continue
        if r[3] == 'ctx' and r[4] > 0 and alias_fw is not None and r[0] > alias_fw[0] and re.search(r'following (?:year|period)', text[r[0]:r[1]], re.I):
            r[2] = alias_fw[1]
            if not _iscomp(text, r[0]):
                ctx = r[2]
            continue
        if r[3] == 'ctx' and r[4] < 0:
            prv = [x for x in allx if x[1] <= r[0] and x[2] is not None and x[3] != 'consumed']
            if prv and prv[-1][3] == 'ctx' and prv[-1][4] == -1 and re.match(r'that (?:preceding|previous|prior)', text[r[0]:r[1]], re.I):
                r[2] = prv[-1][2]
                if not _iscomp(text, r[0]):
                    ctx = r[2]
                continue
            if prv and prv[-1][3] == 'expl' and prv[-1][4] == -1 and (re.match(r'that (?:preceding|previous|prior)', text[r[0]:r[1]], re.I) or (r[0] - prv[-1][1] < 80 and '\n\n' not in text[prv[-1][1]:r[0]] and not _iscomp(text, r[0]))):
                r[2] = prv[-1][2]
                if not _iscomp(text, r[0]):
                    ctx = r[2]
                continue
        if r[3] == 'ctx':
            key_ = re.sub(r'^(?:in )?(?:the|that) ', '', text[r[0]:r[1]].lower()).strip()
            if key_ in seen_rel:
                r[2] = seen_rel[key_]
                if not _iscomp(text, r[0]):
                    ctx = r[2]
                continue
            base = ctx
            if r[4] > 0:
                mx = (max(explicit_with_data) + 1) if explicit_with_data else None
                gaps = [g for g in range(min(explicit_with_data), max(explicit_with_data)) if g not in explicit_with_data] if explicit_with_data else []
                cand = (base + 1) if base is not None else (gaps[0] if gaps else mx)
                if cand is not None and mx is not None and (cand in explicit_with_data or cand > mx):
                    cand = gaps[0] if gaps else mx
                elif gaps and cand not in gaps and not _iscomp(text, r[0]):
                    cand = gaps[0]
                r[2] = cand
                if cand is not None and not _iscomp(text, r[0]):
                    last_following = cand
            else:
                mn = (min(explicit_with_data) - 1) if explicit_with_data else None
                gaps = [g for g in range(min(explicit_with_data), max(explicit_with_data)) if g not in explicit_with_data] if explicit_with_data else []
                cand = (base - 1) if base is not None else mn
                _cmp = _iscomp(text, r[0]) or bool(COMPAR2.search(text[max(0, r[0] - 80):r[0]])) or bool(MOVEDFROM.search(text[max(0, r[0] - 80):r[0]]))
                if cand is not None and mn is not None and cand in explicit_with_data and not (_cmp and base is not None):
                    cand = gaps[-1] if gaps else mn
                r[2] = cand
                if cand is not None and not _cmp:
                    last_following = cand
            if r[2] is not None:
                seen_rel[key_] = r[2]
            if r[2] is not None and not _iscomp(text, r[0]) and not MOVEDFROM.search(text[max(0, r[0] - 80):r[0]]):
                ctx = r[2]
        elif r[3] == 'latest':
            r[2] = max(explicit_with_data | ({ctx} if ctx else set())) if (explicit_with_data or ctx) else None
            if r[2] is not None and [a for a in A if r[1] < a[0] < r[1] + 250 and a[2] == r[2] and a[3] == 'abs' and re.search(r'(?:over|than|against|compared (?:with|to)|from|versus)\s+(?:the\s+)?$', text[max(0, a[0] - 25):a[0]], re.I)] \
                    and not [a for a in A if r[1] < a[0] < r[1] + 250 and a[2] == r[2] and a[3] == 'abs' and not re.search(r'(?:over|than|against|compared (?:with|to)|from|versus)\s+(?:the\s+)?$', text[max(0, a[0] - 25):a[0]], re.I)]:
                if not [a for a in A if a[0] < r[0] and a[2] == r[2] + 1]:
                    r[2] = r[2] + 1
            back = [a for a in A if a[0] > r[1] and a[3] == 'abs' and re.search(r'back (?:one year |a year )?to\s*$|back to (?:the )?\s*$|year before(?: that)?,?\s*$|preceding (?:year|one),?\s*$', text[max(0, a[0] - 40):a[0]], re.I)]
            if back and r[2] is not None and max(b[2] for b in back) == r[2]:
                r[2] = r[2] + 1
            ctx = r[2] or ctx
        elif r[3] == 'between':
            gaps_ = [g for g in range(min(explicit_with_data), max(explicit_with_data)) if g not in explicit_with_data] if explicit_with_data else []
            r[2] = gaps_[0] if gaps_ else None
            if r[2] is not None and not _iscomp(text, r[0]):
                ctx = r[2]
        elif r[3] == 'earliest':
            r[2] = min(explicit_with_data) if explicit_with_data else None
            ctx = r[2] or ctx
        elif r[3] == 'base':
            r[2] = -1  # marker for base year
    out = []
    for r in allx:
        if r[2] is None or r[3] == 'consumed':
            if r[3] == 'consumed':
                continue
            continue
        comp = bool(_iscomp(text, r[0])) or bool(COMPAR2.search(text[max(0, r[0] - 80):r[0]])) or (r[3] == 'ctx' and bool(MOVEDFROM.search(text[max(0, r[0] - 80):r[0]])))
        out.append((r[0], r[1], r[2], r[3], comp))
    return out


from rr_ctx import contexts
from rr_engine import ORIG_PRE, REV_POST, norm_caps

KW = [('none', r'total expenses|total costs|total expenditure|net profit|profit after tax|\bpat\b|after interest|guidance|forecast|outlook|expects?|projected|target|market cap|capitali[sz]ation|capital expenditure|capex|new facility|set aside|earmarked|budget|investment|order book|dividend|borrowing|debt|loan|finance costs?|interest costs?|depreciation|ebitda margin|employee'),
      ('rev', r'revenue|top line|top-line|sales|turnover|income from operations'),
      ('opex', r'operating expenses|operating expense|operating costs|operating cost|opex|cost base|running costs|cost lines|cost bill|costs'),
      ('op', r'operating profit|operating income|operating surplus|ebit\b|profit from operations'),
      ('oploss', r'operating loss|loss at the operating level')]


DEFN = re.compile(r'\(?(?:being|meaning|i\.e\.?,?|that is,?|defined as|which is|calculated as|measured as|or)\s*revenue\s*(?:less|minus|after)\s*operating (?:expenses|costs)\)?|\(revenue (?:less|minus) operating (?:expenses|costs)\)|(?:after|by) (?:deducting|subtracting|taking away|netting off) operating (?:expenses|costs) from revenue|(?:that profit |the profit )?being revenue less operating (?:expenses|costs)', re.I)


def nearest_kw(s):
    s = DEFN.sub(' ', s)
    best, bpos = None, -1
    for k, p in KW:
        for mm in re.finditer(p, s):
            if mm.end() > bpos:
                best, bpos = k, mm.end()
    return best


def year_for(m, anch, text, ctxyear):
    ca, cb = m['clause_span']
    tb = m['table']
    if tb:
        for t in [tb['row'], tb['hdr']]:
            # find anchors located inside row label / header cell text
            pass
    before = [a for a in anch if ca <= a[0] < m['s'] and not a[4]]
    after = [a for a in anch if m['e'] <= a[0] < min(cb, m['e'] + 80) and (not a[4] or not re.search(r'against|compared|than|versus|\bover\b|from the level', text[m['e']:a[0]], re.I))
             and (re.match(r'^[^,;]{0,25}?\b(?:in|for|during|of)\s*(?:the\s*)?$', text[m['e']:a[0]])
                  or (re.match(r'(?:in|for|during) ', text[a[0]:a[0] + 7], re.I) and re.match(r'^[^,;\d]{0,25}$', text[m['e']:a[0]]))
                  or (re.match(r'^\s*(?:crore|cr|lakh|million|billion)?\s*$', text[m['e']:a[0]]) and re.match(r'the (?:following|next|preceding|previous) ', text[a[0]:a[0] + 14], re.I))
                  or (not [b for b in anch if ca <= b[0] < m['s'] and not b[4]] and re.match(r'^[^,;\d]{0,70}\b(?:in|for|during)\s*(?:the\s*)?$', text[m['e']:a[0]]))
                  or (not [b for b in anch if ca <= b[0] < m['s'] and not b[4]] and re.match(r'^\s*(?:crore|cr|lakh|million|billion)?\s*,?\s*(?:and|with|alongside) (?:its |the )?(?:operating expenses|operating costs|revenue|operating profit)\s+(?:were|was|stood at|came to|came in at|of|at|totalled)\s+[^,;]{0,30}?\b(?:in|for|during)\s*(?:the\s*)?$', text[m['e']:a[0]], re.I)))]
    if after:
        return after[0][2]
    if before and re.search(r'\bto\s*$', m['local']) and re.search(r'\bfrom\b', text[ca:m['s']]):
        loc_start = m['s'] - len(m['local'])
        b2 = [a for a in before if a[0] < loc_start]
        if b2:
            return b2[-1][2]
        return ctxyear if ctxyear is not None else before[-1][2]
    if before:
        return before[-1][2]
    return ctxyear


def _split_same_stem(text):
    own, _ = entities(text)
    if not own:
        return text
    sfx = re.findall(r'\b' + own + r'\s+(' + OWN_SUFFIX + r')\b', text)
    if not sfx or sfx[0] in ('Corp', 'Corporation') or not re.search(r'\b' + own + r'\s+Corp(?:oration)?\b', text):
        return text
    rep = 'Q' + 'z' * (len(own) - 1)
    return re.sub(r'\b' + own + r'(?=\s+Corp(?:oration)?\b)', rep, text)


def extract(text):
    text = norm_caps(text)
    text = _split_same_stem(text)
    ms, _ = contexts(text)
    anch = anchors(text)
    own, others = entities(text)
    # map table cells to anchors from row/header text
    recs = []
    last_orig = None
    roles = {}
    for m in ms:
        if m['year'] if 'year' in m else False:
            continue
        tb = m['table']
        ca, cb = m['clause_span']
        pre = text[ca:m['s']].lower()
        local = m['local'].lower()
        # context year: last non-comparative anchor before mention start (doc order)
        prior = [a for a in anch if a[1] <= m['s'] and not a[4]]
        ctxy = prior[-1][2] if prior else None
        if tb:
            yr = None
            row_lab, hdr = tb['row'], tb['hdr']
            other_cells = [c for j, c in enumerate(tb['cells']) if j != tb['col'] and j > 0 and not re.search(r'\d[\d,.]*\s*(?:lakh|crore|cr|million|billion|%)|₹|Rs|INR', c)]
            for lab in [row_lab, hdr] + other_cells + [tb['headers'][0]]:
                aa = [a for a in anchors(lab) if a[3] != 'base']
                nc = [a for a in aa if not a[4]]
                if nc:
                    yr = nc[0][2]
                    break
            if yr is None and hdr:
                tstart_ = text.rfind('\n\n', 0, m['s'])
                hpos_ = text.find(hdr, max(0, tstart_))
                if 0 <= hpos_ < m['s']:
                    inh_ = [a for a in anch if hpos_ <= a[0] < hpos_ + len(hdr)]
                    if inh_:
                        yr = inh_[0][2]
            if yr is None:
                hl_ = tb['headers'][0]
                hpos = text.rfind(hl_, 0, m['s'])
                inh = [a for a in anch if hpos >= 0 and hpos <= a[0] < hpos + len(hl_)]
                if inh:
                    yr = inh[0][2]
            if yr is None and not [a for a in anchors(' '.join(tb['cells'])) if a[3] != 'base' and not a[4]]:
                tstart = text.rfind('\n\n', 0, m['s'])
                pr = [a for a in anch if a[1] <= tstart and not a[4]]
                hd = text[max(0, tstart - 200):tstart]
                last_line = hd.rstrip().split('\n')[-1] if hd.strip() else ''
                if pr and (re.search(r'\*\*[^\n]*\*\*\s*$|:\s*$', hd.rstrip()) or last_line.startswith('**') or last_line.startswith('#') or re.search(r'table (?:below|that follows)|in the table', last_line, re.I)):
                    la = [a for a in anchors(last_line) if a[3] != 'base']
                    yr = la[-1][2] if la else pr[-1][2]
            if yr is None:
                # relative row label like "The following year" resolved via doc-level anchor at that position
                ls_ = text.rfind('\n', 0, m['s']) + 1
                le_ = text.find('\n', m['s']); le_ = len(text) if le_ < 0 else le_
                inrow = [a for a in anch if ls_ <= a[0] < le_ and not (m['s'] <= a[0] < m['e'] + 5)]
                if inrow:
                    yr = inrow[0][2]
            desc = (tb['headers'][0] + ' ' + row_lab + ' ' + hdr).lower()
            cell_start = text.rfind('|', 0, m['s']) + 1
            cell_pre = text[cell_start:m['s']].lower()
            oc_txt = ' '.join(c for j, c in enumerate(tb['cells']) if j != tb['col'] and not re.search(r'\d[\d,.]*\s*(?:lakh|crore|cr\b|million|billion|%|per ?cent)|₹|\bRs\b|\bINR\b|not shown|\bn/?a\b', c, re.I)).lower()
            kw = nearest_kw(cell_pre) or nearest_kw(row_lab.lower() + ' ' + hdr.lower()) or nearest_kw(oc_txt) or nearest_kw(desc)
            if re.search(r'guidance|forecast|outlook|projection', oc_txt + ' ' + hdr.lower()):
                kw = 'none'
            _lab = (oc_txt + ' ' + row_lab.lower() + ' ' + hdr.lower())
            if re.search(r'total expenses|total costs|net profit|profit after tax|different measure', _lab) and not re.search(r'^\W*operating', cell_pre):
                kw = 'none'
            desc = desc + ' ' + oc_txt + ' ' + cell_pre
            ent_txt = row_lab + ' ' + hdr + ' ' + tb['headers'][0] + ' ' + ' '.join(c for j, c in enumerate(tb['cells']) if j != tb['col'] and not re.search(r'\d', c))
        else:
            yr = year_for(m, anch, text, ctxy)
            ca_, cb_ = m['clause_span']
            if re.search(r'which itself|that itself|itself had|\bwhose\b', local) or re.search(r'(?:year|period|one|\d\d)(?: before that| before| earlier)?,?\s*(?:when|in which|during which)\b[^.;]*$', local):
                cmp_prev = [a for a in anch if ca_ <= a[0] < m['s'] and a[4]]
                if cmp_prev:
                    yr = cmp_prev[-1][2]
            explicit_after = [a for a in anch if m['e'] <= a[0] < min(cb_, m['e'] + 40) and (re.match(r'^[^,;]{0,25}?\b(?:in|for|during|of)\s*(?:the\s*)?$', text[m['e']:a[0]]) or (re.match(r'^\s*(?:crore|cr|lakh|million|billion)?\s*$', text[m['e']:a[0]]) and re.match(r'(?:in|for|during) ', text[a[0]:a[0] + 7], re.I)))]
            before_any = [a for a in anch if ca_ <= a[0] < m['s']]
            clause_txt = text[ca_:cb_]
            aft_pair = [a for a in anch if m['e'] <= a[0] < cb_ and not a[4]]
            if not before_any and aft_pair and yr is not None and not explicit_after:
                btw = text[m['e']:aft_pair[0][0]]
                if len(btw) < 140 and re.search(r'\bagainst\b|\band\b|\bwith\b', btw) and not re.search(r'while|whereas|\bbut\b|compared|than|versus|[.;]', btw):
                    yr = aft_pair[0][2]
                    explicit_after = aft_pair
            if not before_any and re.search(r'\bmoved\b', clause_txt) and re.search(r'\bfrom\b', clause_txt) and re.search(r'\bto\b', clause_txt):
                aft = [a for a in anch if m['e'] <= a[0] < cb_ and not a[4]]
                if aft:
                    yr = aft[0][2]
                    explicit_after = aft
            if yr is not None and re.search(r'\bfrom\s*$', local) and not explicit_after and re.search(r'\bto\b', text[m['e']:cb_]) and not re.search(r'same year|same period|one reporting period|single year|that year', text[m['e']:cb_]):
                yr = yr - 1
            desc = pre
            kw = nearest_kw(local) or nearest_kw(pre)
            if kw is None and recs and recs[-1]['kind'] in ('rev', 'opex', 'op') and recs[-1]['ent'] == ent \
                    and re.match(r'^\S*\s*(?:crore|cr|lakh|million|billion)?\.?\s*(?:in|for)\s+[^.;\n]{2,30};\s*$', re.sub(r'^\S+', '', text[recs[-1]['s']:m['s']])):
                kw = recs[-1]['kind']
            if re.match(r'^[^a-z]*(?:crore|cr|lakh|million|billion)?\W*to\s*$', local):
                _fr = [r_ for r_ in recs if ca_ <= r_['s'] < m['s'] and re.search(r'\bfrom\s*$', text[max(ca_, r_['s'] - 12):r_['s']]) and r_['kind'] in ('rev', 'opex', 'op')]
                if _fr:
                    kw = _fr[-1]['kind']
            heading = ''
            for hl in re.finditer(r'(?m)^(?:\*\*[^\n]+\*\*|#+ [^\n]+|[^\n|]{3,80}:)\s*$', text[:ca]):
                heading = hl.group(0)
            line_start = text.rfind('\n', 0, m['s']) + 1
            is_bullet = text[line_start:line_start + 2] in ('- ', '* ', '• ')
            if kw is None and last_orig is not None and re.search(r'revised|replac|correct|restat', local):
                kw = roles.get(id(last_orig))
            if kw is None:
                qm = list(re.finditer(r'(?m)^Q:[^\n]*', text[:ca]))
                if qm and not re.search(r'\n\s*\n\s*Q:', text[qm[-1].end():ca]):
                    qt = qm[-1].group(0).lower()
                    kw = nearest_kw(qt) or ('opex' if re.search(r'\bcosts?\b|expens', qt) else ('rev' if re.search(r'top line|sales', qt) else None))
                    if kw == 'none':
                        kw = None
            if kw is None and heading and is_bullet:
                kw = nearest_kw(heading.lower())
            if kw is None and re.match(r'^\W*(?:they|it|these|this)\b', text[ca:m['s']].strip().lower() or 'x'):
                ps_ = text[max(0, text.rfind('.', 0, ca - 2) + 1):ca].lower()
                k_ = nearest_kw(ps_)
                if k_ in ('rev', 'opex', 'op'):
                    kw = k_
            if kw is None and recs and (re.match(r'^\W*(?:it|this|that|these|the figure|the number)\b', text[ca:m['s']].strip().lower() or 'x') or re.search(r'\b(?:they|it|these|this figure|the figure)\b', pre)):
                pa = text.rfind('\n', 0, ca)
                if recs[-1]['s'] > pa and recs[-1]['kind'] in ('rev', 'opex', 'op', 'opex_pct'):
                    kw = 'opex' if recs[-1]['kind'] == 'opex_pct' else recs[-1]['kind']
            if kw is None and recs and not re.search(r'[a-z]{4,}', DEFN.sub('', local).replace('in fy', '')) and recs[-1]['s'] > ca and recs[-1]['kind'] in ('rev', 'opex', 'op'):
                kw = recs[-1]['kind']
            if kw is not None and recs and re.search(r'(?:,|;)\s*(?:while|whereas|and|but)\s+(?:in|for)\s+[^,;]{2,30}?\s+(?:they|it)\s+(?:were|was|stood at|came to|came in at|totalled|amounted to)\s*$', pre) and recs[-1]['kind'] in ('opex', 'opex_pct', 'op', 'rev'):
                kw = None
            if kw is None and recs and re.search(r'\b(?:they|it)\s+(?:were|was|stood at|came to|came in at|totalled|amounted to)\s*$', pre):
                _sst = max(text.rfind('. ', 0, m['s']), text.rfind('\n', 0, m['s']))
                if recs[-1]['s'] > _sst and recs[-1]['kind'] in ('rev', 'opex', 'op', 'opex_pct'):
                    kw = 'opex' if recs[-1]['kind'] == 'opex_pct' else recs[-1]['kind']
            if kw is None and recs and re.search(r'\b(?:company|group|firm|business|it)\s+(?:reported|posted|recorded|booked|logged|clocked)\s*$', pre) and recs[-1]['kind'] == 'rev' and m['s'] - recs[-1]['s'] < 200:
                kw = 'rev'
            if is_bullet and heading and re.search(r'\b(rival|peer|competitor)\b', heading.lower()):
                pre = pre + ' rival '
            post = m['post'].lower()
            pm_strong = re.match(r'^\s*(?:crore|cr|lakh|million|billion)?\s*(?:of|in|for) (?:its |their )?(revenue|operating expenses|operating costs|operating profit)\b', post)
            pm = None if (kw is not None and not re.search(r'\b(?:and|while|whereas)\b', local) and not pm_strong) else re.match(r'^\W*(?:\w+\s+){0,2}(?:on|in|towards|as|for|of)\s+(?:its\s+|their\s+)?(operating expenses|operating costs|operating cost|revenue|operating profit|operations|running the business)', post[:50])
            if pm and not re.search(r'\b(?:total|net)\b', post[:pm.start(1)]):
                kw = nearest_kw(pm.group(1)) or ('opex' if pm.group(1) in ('operations', 'running the business') else None)
            pk = nearest_kw(post[:30]) if re.match(r'^\W*(?:of|in|for|as|was|were)?\s*(?:total expenses|net profit|guidance|forecast|capital expenditure|market)', post[:40]) else None
            if pk == 'none':
                kw = 'none'
            if re.match(r'^[^.]{0,40}(?:a forecast|is a forecast|not a result|forecast,|guidance)', m['post'][:60].lower()):
                kw = 'none'
            if re.search(r'guidance|forecast|outlook|projection|expects? (?:revenue|to)|target', pre):
                kw = 'none'
            if re.search(r'wider total|that total|broader (?:total|measure)|total came|total expenses|all-in', local[-60:]):
                kw = 'none'
            if re.search(r'total expenses', pre) and re.search(r'different|not the same|separate|broader|wider|also include|additionally include|not to be confused', pre) and not re.search(r'operating expenses (?:were|stood|came|of|at)\W*$', local):
                kw = 'none'
            _ss = text[max(text.rfind('. ', 0, m['s']), text.rfind('\n', 0, m['s']), text.rfind('? ', 0, m['s'])) + 1:m['s']].lower()
            if not tb and re.search(r'total expenses|total costs', _ss) and re.search(r'(?:that|this|the)\s+(?:separate|broader|wider|different|larger|bigger|total|all-in)\s+(?:figure|number|measure|total|amount)[^.;]{0,25}$', _ss):
                kw = 'none'
            if not tb and kw in ('opex', None):
                _s2 = re.sub(r'(?:on top of|in addition to|over and above|beyond|besides|includ\w*|other than|rather than|as well as|than|from|exclud\w*|not)\s+(?:the\s+|its\s+|their\s+)?operating (?:expenses|costs)', ' ', _ss)
                _t = [mm.end() for mm in re.finditer(r'total (?:operating )?(?:expenses|costs|expenditure)', _s2)]
                _o = [mm.end() for mm in re.finditer(r'(?<!total )operating (?:expenses|costs)', _s2)]
                if _t and (not _o or _t[-1] > _o[-1]):
                    kw = 'none'
            ent_txt = text[ca:m['s']] if not (is_bullet and heading) else heading + ' ' + text[ca:m['s']]
        # entity
        names_before = [(mm.start(), mm.group(1)) for mm in re.finditer(r'\b([A-Z][a-z]{3,})\b', ent_txt)]
        ent = 'own'
        rel_names = [n for p, n in names_before if n in others or n == own]
        if rel_names and rel_names[-1] in others:
            ent = 'other'
        if re.search(r'\b(rival|peer|competitor)\b', (pre if not tb else desc)[-80:]):
            ent = 'other'
        if not tb and not rel_names:
            # pronoun carry-over within paragraph
            pa = text.rfind('\n', 0, ca)
            para_pre = text[pa + 1:ca]
            pn = [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', para_pre) if n in others or n == own]
            if pn and pn[-1] in others and re.search(r'\b(its|it|their)\b', pre):
                ent = 'other'
        if not tb and ent == 'own' and re.match(r'^\s*A:', text[text.rfind('\n', 0, m['s']) + 1:m['s']]) and re.search(r'\b(?:their|its|they|it)\b', pre):
            _ql = text[:text.rfind('\n', 0, m['s'])].rstrip().split('\n')[-1]
            if _ql.lstrip().startswith('Q:'):
                _qn = [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', _ql) if n in others or n == own]
                if _qn and _qn[-1] in others:
                    ent = 'other'
        if not tb and ent == 'own':
            _ls = text.rfind('\n', 0, m['s']) + 1
            _lt = text[_ls:m['s']]
            if re.match(r'^\s*[-*•]\s*(?:the\s+)?(?:rival|peer|competitor)\b', _lt, re.I):
                _ln = [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', _lt) if n in others or n == own]
                if not _ln or _ln[-1] in others:
                    ent = 'other'
            else:
                _ln = [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', _lt) if n in others or n == own]
                if _ln and _ln[-1] in others and not re.search(r'\b(?:while|whereas|but|against|compared|than)\b', _lt[_lt.rfind(_ln[-1]):], re.I):
                    ent = 'other'
        if tb and ent == 'own':
            _ts = text.rfind('\n\n', 0, m['s'])
            _hd = text[max(0, _ts - 200):_ts].strip().split('\n')[-1] if _ts > 0 else ''
            _hdr_line = text[text.rfind('\n', 0, text.find('|', _ts if _ts > 0 else 0)) + 1:text.find('\n', text.find('|', _ts if _ts > 0 else 0))] if _ts > 0 else ''
            if _hd and len(_hd) < 90 and re.match(r'^\s*(?:\*\*|#)', _hd) and (re.search(r'\b(?:rival|peer|competitor)\b', _hd, re.I) or [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', _hd) if n in others]) and not [n for n in re.findall(r'\b([A-Z][a-z]{3,})\b', _hd) if n == own]:
                if not re.search(r'\b' + re.escape(own or 'zzzz') + r'\b', ' '.join(tb['cells']) + ' ' + _hdr_line):
                    ent = 'other'
        # revision
        _src = (local if not tb else desc)
        _om = None
        for _om_ in ORIG_PRE.finditer(_src):
            if not re.search(r'(?:replac\w*|supersed\w*|in place of|instead of|over)\s+(?:the\s+|that\s+|its\s+)?$', _src[:_om_.start()], re.I) and not re.match(r'\s*by\b', _src[_om_.end():]):
                _om = _om_
        orig = bool(_om) and not re.search(r'revised|correct|restat|replac', _src[_om.end():] if _om else '')
        if not tb and REV_POST.search(m['post'][:60]):
            orig = True
        if re.match(r'^[^.\d|]{0,80}\.\s*(?:That|This|The|It)\s*(?:original\s*)?(?:figure|number|count|total|estimate)?\s*(?:has|had|was)\s*(?:since |later |subsequently |now )?(?:been )?(?:revised|corrected|restated|superseded|updated)(?!\s*(?:and|,)?\s*(?:it |now |which )?(?:replaces|supersedes|takes the place of|stands in place of))', text[m['e']:m['e'] + 200]):
            orig = True
        if tb and re.search(r'original|superseded|first report', desc) and not re.search(r'revised|replaces|corrected|restated', desc):
            orig = True
        if not tb and re.search(r'(?:replac\w*|supersed\w*|in place of|instead of)\s+(?:the\s+|its\s+|an?\s+|that\s+)?(?:first[- ]reported|originally reported|first published|original|earlier|initial|provisional|previously reported)\s+(?:[\w\']+\s+){0,3}(?:of|at|figure of|number of)\s*$', local, re.I):
            orig = True
        if kw is None and last_orig is not None and re.search(r'revised|replac|correct|restat', (local if not tb else desc)):
            kw = roles.get(id(last_orig))
            if yr is None:
                yr = last_orig.get('_yr')
        m['_yr'] = yr
        roles[id(m)] = kw
        if orig:
            last_orig = m
            continue
        if m['pct']:
            loc = (re.split(r',\s*(?:while|whereas|but)\b|;', local)[-1] if not tb else desc) + ' ' + re.split(r'[,;.|]|\band\b|\bwhile\b|\bbut\b', m['post'][:60].lower())[0]
            if re.search(r'of (?:[\w\'’]+\s){0,3}revenue|of revenue|of it\b|of that (?:revenue|figure|top line|sum|amount)\b|of the top line|of sales|of (?:that |its )?(?:year.s )?top line|of sales|(?:against|relative to|compared with|as a (?:share|percentage|proportion|fraction) of) (?:[\w\'’]+\s){0,3}revenue', loc) and not re.search(r'margin|profit', loc):
                kind = 'opex_pct'
            elif re.search(r'cost share|cost ratio|cost intensity|share of costs|costs? (?:took|absorbed|consumed|ran)|\b(?:the|that|this) (?:expense |cost )?ratio\b|\bratio (?:rose|climbed|fell|eased|went|moved|increased|reached)', loc):
                kind = 'opex_pct'
            elif re.search(r'operating expenses|operating costs', loc) and re.search(r'exceeded|equal(?:led)?|stood|ran|at\s*$', loc) and not re.search(r'grew|rose|fell|increase|decline|growth', loc):
                kind = 'opex_pct'
            elif re.search(r'margin', loc):
                kind = 'margin_pct'
            elif re.search(r'grew|grow|rose|rise|rising|risen|increas|up\b|growth|climb|jump|higher|expan|gain|advance|declin|fell|fall|drop|lower|shrank|down|slip|dip|eased|contract|decreas', loc):
                kind = 'growth'
                _G = r'\bgrew|\bgrow|\brose|\brise|\brising|\brisen|\bincreas|\bup\b|\bgrowth|\bclimb|\bjump|\bhigher|\bexpan|\bgain|\badvance'
                _D = r'\bdeclin|\bfell|\bfall|\bdrop|\blower|\bshrank|\bdown|\bslip|\bdip|\beased|\bcontract|\bdecreas'
                _lc = (local if not tb else desc).lower()
                _g = [mm.end() for mm in re.finditer(_G, _lc)]
                _d = [mm.end() for mm in re.finditer(_D, _lc)]
                if _g or _d:
                    if _d and (not _g or _d[-1] > _g[-1]):
                        kind = 'decline'
                elif re.search(_D, loc) and not re.search(_G, loc):
                    kind = 'decline'
            else:
                kind = None
            _seg = re.split(r',\s*(?:while|whereas|but)\b|;', local)[-1] if not tb else ''
            if not tb and recs and recs[-1]['kind'] in ('opex_pct', 'margin_pct') and recs[-1]['ent'] == ent and m['s'] - recs[-1]['s'] < 160 \
                    and re.search(r'\b(?:they|it|this|that|the ratio|the share)\b[^.;\d]{0,40}\b(?:rose|fell|climbed|increased|decreased|declined|dropped|eased|moved|went|jumped|slipped|improved|worsened)\s+(?:up\s+|down\s+)?to\s*$', _seg.lower()):
                kind = recs[-1]['kind']
            if kind is None and recs and recs[-1]['kind'] in ('opex_pct', 'margin_pct', 'growth', 'decline') and m['s'] - recs[-1]['s'] < 120 and recs[-1]['ent'] == ent \
                    and re.match(r'^\s*(?:%|per ?cent|percent)?\s*(?:of (?:that year.s |its )?revenue\s*)?(?:in|for|during)\s+[^.;]{2,25}?(?:,\s*|\s+)(?:and\s+)?(?:then\s+)?(?:to\s+)?$', text[recs[-1]['s']:m['s']].split(' ', 1)[-1] if False else re.sub(r'^\S+', '', text[recs[-1]['s']:m['s']]).lower()):
                kind = recs[-1]['kind']
            if kind is None and recs and recs[-1]['kind'] in ('growth', 'decline', 'opex_pct', 'margin_pct') and m['s'] - recs[-1]['s'] < 220 \
                    and re.search(r'and then|then by|\bthen\b|compares with|compared with|that compares|against|versus|in the following year|by fy|by fiscal|\bthey were|was|were', (local if not tb else desc)):
                kind = recs[-1]['kind']
            recs.append(dict(v=m['v'], kind=kind, yr=yr, ent=ent, s=m['s']))
            continue
        if not m['money']:
            continue
        recs.append(dict(v=m['v'], kind=kw, yr=yr, ent=ent, s=m['s']))
    return recs, own, others, anch


def per_year(text):
    recs, own, others, anch = extract(text)
    Y = {}
    for r in recs:
        if r['ent'] != 'own' or r['kind'] in (None, 'none') or r['yr'] is None:
            continue
        k, v = r['kind'], r['v']
        if k == 'oploss':
            k, v = 'op', -abs(v)
        Y.setdefault(r['yr'], {})
        Y[r['yr']].setdefault(k, v)
    if -1 in Y:
        others_ = [y for y in Y if y != -1]
        b = (min(others_) - 1) if others_ else None
        if b is not None:
            for k, v in Y.pop(-1).items():
                Y.setdefault(b, {}).setdefault(k, v)
        else:
            Y.pop(-1)
    # derive
    for _ in range(3):
        for y in sorted(Y):
            d = Y[y]
            if 'rev' not in d and ('growth' in d or 'decline' in d) and y - 1 in Y and 'rev' in Y[y - 1]:
                g = d.get('growth', -d.get('decline', 0))
                d['rev'] = Y[y - 1]['rev'] * (1 + g / 100)
            if 'rev' not in d and y + 1 in Y and 'rev' in Y[y + 1] and ('growth' in Y[y + 1] or 'decline' in Y[y + 1]):
                g = Y[y + 1].get('growth', -Y[y + 1].get('decline', 0))
                d['rev'] = Y[y + 1]['rev'] / (1 + g / 100)
            if 'opex' not in d and 'opex_pct' in d and 'rev' in d:
                d['opex'] = d['rev'] * d['opex_pct'] / 100
            if 'op' not in d and 'rev' in d and 'opex' in d:
                d['op'] = d['rev'] - d['opex']
            if 'op' not in d and 'rev' in d and 'margin_pct' in d:
                d['op'] = d['rev'] * d['margin_pct'] / 100
            if 'rev' not in d and 'op' in d and 'opex' in d:
                d['rev'] = d['op'] + d['opex']
    return Y
