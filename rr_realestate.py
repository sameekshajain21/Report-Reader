import re
from rr_engine import Doc, norm_caps

CUE_RE = re.compile(r'\bsister\b|\bprevious project\b|\bother project\b|\bearlier project\b', re.I)
PH2 = re.compile(r'second phase|following phase(?!s)|phase two|phase ii\b|that phase|the new phase|next phase(?!s)|phase 2', re.I)
OTHERPROJ = re.compile(r'previous project|earlier project|other project|nearby project|sold out|its last project|track record|another (?:[A-Za-z]+ ){0,3}project|sister project|sister development', re.I)


def nearest(dd, kws):
    best, bpos = None, -1
    for k, p in kws:
        for mm in re.finditer(p, dd):
            if mm.end() > bpos:
                best, bpos = k, mm.end()
    return best


def role(m, d, after):
    a = after.lower()
    dd = d[-170:]
    if m['money']:
        if re.match(r'^\s*(?:per|/|a)\s*(?:square|sq)', a) or re.search(r'per (?:square|sq\.?) ?f(?:oo)?t\W*$|rate\W*$', dd[-60:]):
            kind = 'rate'
        else:
            kind = 'unit'
        if m['v'] < 1e5:
            kind = 'rate'
        dd = re.sub(r'not (?:the )?current|not today.s|rather than (?:the )?current', ' ', dd)
        k = nearest(dd, [('none', r'spent|into building|building (?:the|it)|construction|land cost|approval|marketing|budget|loan|capex|investment|revenue|collections|clubhouse|registration|deposit'),
                         ('launch', r'at launch|launch|earlier rate|introductory|originally offered|was offered|first offered|launched at|earlier and lower|old rate|older|initial'),
                         ('cur', r'current|at present|presently|today|\bnow\b|\bholds\b|prevailing|in force|currently|latest')])
        if m['table']:
            cs_ = re.split(r'[;|]', m['local'])[-1].lower() if m['local'] else ''
            _kk = nearest(cs_, [('launch', r'launch|earlier'), ('cur', r'current|\bnow\b|today|present')])
            if _kk == 'launch':
                return kind + '_launch'
            if _kk == 'cur':
                return kind + '_x'
        a2 = re.sub(r'^\s*(?:per|/|a|an)\s*(?:square foot|square feet|sq\.? ?ft|unit|apartment|flat|home)', '', a)
        if re.match(r'^[ ,]*(?:at (?:the )?launch|when (?:it was )?(?:first )?launched|in \d{4} at launch|at the time of launch|soon after launch|when (?:the )?(?:bookings?|sales|pre-sales|the project) (?:first )?(?:opened|began|started|launched|went live)|at (?:the )?(?:opening|start) of (?:bookings?|sales)|on launch day|on day one)', a2):
            k = 'launch'
        elif re.match(r'^[ ,]*(?:today|now(?! replaced| superseded| revised)|at present|currently|as (?:the )?current|which is (?:the )?current|that holds|at the current (?:selling |prevailing |market )?(?:rate|price|level))', a2):
            k = 'cur'
        if re.search(r'\bto\s*$', dd[-12:]) and re.search(r'from', m['pre'][-80:].lower() + ' ' + dd[-60:]) and not re.match(r'^\W*(?:at (?:the )?launch)', a2):
            k = 'cur'
        if k == 'none' or re.match(r'^\W*(?:\w+\W+){0,3}(?:into|on|for|towards?) (?:construction|land|approvals|the clubhouse|marketing)|^\W*(?:has been |was |were )?(?:spent|invested)', a):
            return None
        if k == 'launch':
            return kind + '_launch'
        if k == 'cur':
            return kind + '_x'
        return kind
    if m['pct']:
        if re.search(r'book|sold', dd[-80:] + a[:60]):
            return 'booked_pct'
        if re.search(r'unsold|unbooked|remain', dd[-80:] + a[:60]):
            return 'unsold_pct'
        return None
    if re.match(r'^\s*(?:towers?|blocks?|wings?)\b', a):
        return 'towers'
    if re.match(r'^\s*(?:residential |habitable )?(?:floors|storeys|stories|levels)\b', a):
        return 'floors'
    if re.match(r'^\s*(?:apartments?|units|flats|homes) (?:on|per|in) (?:every|each|a) floor', a):
        return 'per_floor'
    if re.match(r'^\s*(?:swimming )?pools?|^\s*lifts?|^\s*acres?', a):
        return None
    lab = m['table']['row'].lower() if m['table'] else ''
    if re.match(r'^\s*(?:apartments?|units|homes|flats)\b', a) and not re.search(r'floor', a[:40]):
        pass
    elif re.match(r'^\s*(?:square f|sq\.? ?ft|sq ft|sqft)', a) or (re.search(r'size|carpet|built-up|square feet\W*$', (lab or dd)[-50:]) and not (re.search(r'project size', (lab or dd)[-70:]) and not re.search(r'square|sq', (lab or dd)[-50:] + a[:20]))):
        if re.search(r'clubhouse|club house|amenit|land|parcel|commercial|retail|\bpark\b|garden', (lab if m['table'] else dd[-60:]) + re.split(r'[,.;\n|]', a)[0]):
            return None
        return 'size'
    if re.search(r'land parcel (?:of|is|spans|covers)\W*$|acres? (?:of|is)\W*$', dd[-30:]):
        return None
    lab = m['table']['row'].lower() if m['table'] else ''
    if lab:
        if re.search(r'tower', lab) and not re.search(r'floor|apartment', lab): return 'towers'
        if re.search(r'(?:on|per) (?:every|each|a) floor|each floor|every floor|per floor', lab): return 'per_floor'
        if re.search(r'floors|storeys', lab): return 'floors'
    if m['table']:
        dd = (m['table']['row'] + ' | ' + ' '.join(c for j, c in enumerate(m['table']['cells']) if j not in (0, m['table']['col']) and not re.search(r'\d', c))).lower() + ' | ' + (m['table']['hdr'].lower() if not re.search(r'tower|residency|heights|gardens|enclave|greens|park|homes|villas|vista|skyline', m['table']['hdr'].lower()) else '')
    lbl = re.search(r'([^:\n|]{3,60}):\s*$', m['local']) if not m['table'] else None
    if lbl:
        L = lbl.group(1).lower()
        if re.search(r'floor', L) and re.search(r'apartment|home|unit|flat|holds', L): return 'per_floor'
        if re.search(r'floor|storey', L): return 'floors'
        if re.search(r'tower', L): return 'towers'
    if re.match(r'^\s*towers?', a) or re.search(r'towers?\W*$', dd[-25:]):
        return 'towers'
    if re.match(r'^\s*(?:residential )?(?:floors|storeys|stories|levels)', a) or re.search(r'floors\W*$|storeys\W*$', dd[-30:]):
        return 'floors'
    if re.match(r'^\s*apartments? (?:on|per|in) (?:every|each|a) floor', a) or re.search(r'(?:on|per) (?:every|each) floor|each floor|every floor|per floor|on a floor', dd[-80:] + a[:40]):
        return 'per_floor'
    if re.search(r'pool|lift|elevator|parking|clubhouse|gym|court', re.split(r'\n|\||;|\.\s', a)[0][:25]):
        return None
    UNS = r'unsold|unbooked|not (?:yet )?(?:been )?(?:sold|booked)|remain(?:s|ing)? (?:unsold|available|for sale|in inventory)|still (?:available|for sale|unsold)|yet to be (?:sold|booked)|left to sell|unsold inventory|available for sale'
    BKD = r'booked|\bsold\b|bookings|booking|purchased|taken up|reserved|buyers'
    TOT = r'total|comprises|in all|consists|inventory of|apartments|units|homes|flats'
    if m['table']:
        lab_ = m['table']['row'].lower()
        if re.search(UNS, lab_): return 'unsold'
        if re.search(BKD, lab_): return 'booked'
        if re.search(TOT, lab_): return 'total'
        oc_ = ' '.join(c for j, c in enumerate(m['table']['cells']) if j not in (0, m['table']['col']) and not re.search(r'\d', c)).lower()
        if re.search(UNS, oc_): return 'unsold'
        if re.search(BKD, oc_): return 'booked'
        if re.search(r'total|apartments|units|homes|flats', oc_) and not re.search(r'price|rate|floor|tower|size|area|pool', oc_): return 'total'
        h_ = m['table']['hdr'].lower()
        if re.search(UNS, h_): return 'unsold'
        if re.search(BKD, h_): return 'booked'
        if re.search(TOT, h_): return 'total'
        return None
    loc = m['local'].lower()
    post = re.split(r',|;|\band\b|\bwhile\b|\bwhereas\b|of which|\.\s', m['post'].lower())[0]
    zone = loc[-90:] + ' # ' + post
    if (re.search(r'(?:\bout of|\bof) (?:a |the )?(?:total (?:of )?)?\s*$', loc[-25:]) and re.match(r'^\s*(?:apartments|units|homes|flats)\b', post) and not re.search(r'\d', loc[-25:])) or re.search(r'(?:out of|of) (?:a |the )?total of\s*$', loc[-25:]):
        return 'total'
    if re.search(UNS, post) or re.search(UNS, loc[-70:]) and not re.search(BKD, post):
        return 'unsold'
    if re.search(BKD, post) or (re.search(BKD, loc[-80:]) and not re.search(r'in total|in all', post)):
        return 'booked'
    if re.search(TOT, zone):
        return 'total'
    return None



def extract(text):
    text = norm_caps(text)
    doc = Doc(text)
    R = {}
    roles = {}
    for m in doc.ms:
        desc = m['desc'].lower()
        d = desc if m['table'] else (m['pre'].lower() + ' ' + desc)
        cell_after = re.split(r'\|', m['after'])[0] if m['table'] else m['after']
        r = role(m, d, cell_after if not m['table'] else (cell_after if m['money'] else ''))
        if r is None and not m['table'] and not m['money'] and not m['pct'] and re.match(r'^\W*(?:it|this|that|the figure|the number|the count)\b', m['pre'].strip().lower() or 'x'):
            ca_ = m['clause_span'][0]
            prev_clause = text[max(0, text.rfind('.', 0, ca_ - 2) + 1):ca_].lower()
            m2 = dict(m); m2['local'] = prev_clause + ' ' + m['local']; m2['post'] = m['post']
            r = role(m2, prev_clause + ' ' + d, m['after'])
        if m['inherit'] is not None and not m['table'] and re.search(r'revised|replac|correct', m['local'].lower()[-80:]) and roles.get(id(m['inherit'])) and r not in ('rate_x', 'unit_x') and not ((r or '').endswith('_launch') and re.search(r'launch|introductory', re.split(r'revised|replac\w*|correct\w*', m['local'].lower())[-1])):
            r = roles.get(id(m['inherit']))
            if r in ('unit_launch', 'rate_launch'):
                r = r.replace('launch', 'revlaunch')
                _ss2 = re.split(r'(?<=\.)\s', m['after'])
                if re.search(r'\bholds\b|at present|current|\bnow\b|today', _ss2[0].lower()) or (len(_ss2) > 1 and re.search(r'holds at present|one that holds|is (?:the )?current|applies (?:now|today|at present)', _ss2[1].lower())):
                    r = r.replace('_revlaunch', '_x')
        if r is None and m['inherit'] is not None and re.search(r'revised|replac|correct', d[-80:]):
            r = roles.get(id(m['inherit']))
        roles[id(m)] = r
        if r is None or m['orig']:
            continue
        ctxwin = (desc if m['table'] else m['pre'])
        other = bool(OTHERPROJ.search(ctxwin[-120:] + ' ' + ('' if m['table'] else re.split(r'[.\n]', m['after'])[0][:20]))) or m['distract']
        _clseg = m['clause'][:max(0, m['s'] - m['clause_span'][0])] + re.sub(r'(?:again |and )?(?:in|through|during|over|across) (?:the|each) (?:following|next) phase', ' ', re.split(r',\s*(?:and|while|but)\b|;', m['clause'][max(0, m['e'] - m['clause_span'][0]):])[0], flags=re.I) if not m['table'] else ''
        ph2 = bool(PH2.search(ctxwin)) or (not m['table'] and bool(PH2.search(_clseg)) and not re.search(r'first phase|phase one|phase 1\b', ctxwin))
        _sst = max(text.rfind('. ', 0, m['s']), text.rfind('\n', 0, m['s'])) + 1
        if not m['table'] and (re.match(r'^\W*(?:it|its)\b', m['clause'].strip().lower()) or re.match(r'^\W*(?:of\s+)?(?:it|its|these|them)\b', text[_sst:m['s']].lower())) and not re.search(r'\b(?:our|we)\b', m['pre'].lower()):
            ca_ = min(m['clause_span'][0], _sst)
            prev_s = text[max(0, text.rfind('. ', 0, ca_ - 2) + 1, text.rfind('\n', 0, ca_ - 2) + 1):ca_]
            if PH2.search(prev_s):
                ph2 = True
            elif OTHERPROJ.search(prev_s) or CUE_RE.search(prev_s):
                other = True
        if not m['table'] and re.search(r'(?:unit|apartment|project|phase|homes|units|price|rate) there\b', m['pre'].lower()[-45:]) and not other:
            other = True
        key = ('o_' if other else '') + ('p2_' if ph2 else '') + r
        if m.get('revised') and not m['table']:
            R.setdefault(key, []).insert(0, m['v'])
        else:
            R.setdefault(key, []).append(m['v'])
    return R, doc


def features(text):
    R, doc = extract(text)
    for base in ('unit', 'rate', 'p2_unit', 'p2_rate', 'o_unit', 'o_rate', 'o_p2_unit', 'o_p2_rate'):
        if R.get(base + '_x'):
            R[base] = R[base + '_x'] + [v for v in R.get(base, []) if v not in R[base + '_x']]
    launch_vals = set(R.get('unit_launch', []))
    if R.get('unit'):
        R['unit'] = [v for v in R['unit'] if v not in launch_vals] or None
        if R['unit'] is None:
            R.pop('unit')
    g = lambda k: R[k][0] if R.get(k) else None
    f = {}
    unit = g('unit_x')
    if unit is None and g('rate_x') and g('size'):
        unit = g('rate_x') * g('size')
    if unit is None:
        unit = g('unit')
    if unit is None and g('rate') and g('size'):
        unit = g('rate') * g('size')
    if unit is None and g('unit_revlaunch'):
        unit = g('unit_revlaunch')
    if unit is None and g('rate_revlaunch') and g('size'):
        unit = g('rate_revlaunch') * g('size')
    total = g('total')
    if total is None and g('towers') and g('floors') and g('per_floor'):
        total = g('towers') * g('floors') * g('per_floor')
    elif total is None and g('floors') and g('per_floor'):
        total = g('floors') * g('per_floor') * (g('towers') or 1)
    booked = g('booked')
    if booked is not None and total and booked > total:
        cands = [b for b in R.get('booked', []) if b <= total]
        booked = cands[0] if cands else None
    if booked is None and total and g('booked_pct') is not None:
        booked = total * g('booked_pct') / 100
    if booked is None and total and g('unsold') is not None:
        booked = total - g('unsold')
    if booked is None and total and g('unsold_pct') is not None:
        booked = total * (1 - g('unsold_pct') / 100)
    unsold = g('unsold')
    if unsold is None and total is not None and booked is not None:
        unsold = total - booked
    f.update(price=unit, total=total, booked=booked, unsold=unsold, rate=g('rate'), size=g('size'),
             price_launch=g('unit_launch') or ((g('rate_launch') or 0) * (g('size') or 0) or None),
             p2_price=g('p2_unit'), p2_total=g('p2_total'), p2_booked=g('p2_booked'), o_sold=g('o_booked') or g('o_total'))
    return f, R
