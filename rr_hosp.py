import re
from rr_engine import Doc, norm_caps

MKW = [('none', r'\bnone\b|grant|pharmacy|ancillary|cardiac wing|capital|salar|running cost|expenses|expenditure|wage|staff cost|budget|donation|loan|investment|spent|equipment|insurance|reimburse'),
       ('tot', r'total patient revenue|(?<!in)(?<!out)(?<!in-)patient revenue|total revenue|revenue from patients|combined revenue|inpatient plus outpatient|both streams'),
       ('op', r'outpatient(?: services)?(?: revenue)?(?: stream)?'),
       ('ip', r'inpatient(?: services)?(?: revenue)?|\bwards?\b|admitted care|in-patient')]


def nearest(s, kws):
    best, bpos = None, -1
    for k, p in kws:
        for mm in re.finditer(p, s):
            if mm.end() > bpos:
                best, bpos = k, mm.end()
    return best


def role(m, d):
    a = re.split(r'\n|\||;|\.\s', m['after'][:50].lower())[0]
    _sm = re.search(r'\b(in|out)patient revenue,?\s*(?:which|that)\s+(?:stood at|was|came to|amounted to|totalled|reached|is|were)\s*$', d)
    if m['money'] and _sm:
        return 'ip' if _sm.group(1) == 'in' else 'op'
    d = re.sub(r'(?:not (?:part of|forming part of|included in|counted in)|unrelated to|outside|separate from) (?:the )?(?:admissions (?:or|and) )?inpatient revenue[^,.;]*', ' none ', d)
    d = re.sub(r'separately from (?:the |that )?(?:total )?patient revenue', ' none ', d)
    d = re.sub(r'(?:separate|distinct|apart|excluded|different)(?: stream| line| item| source)? from (?:the |that )?(?:total )?patient revenue(?!\s*(?:of|was|were|is|at|stood at|came to|totalled)?\s*$)', ' none ', d)
    if m['money'] and m['table'] and re.search(r'pharmacy|ancillary|grant|donation|surplus|net profit|operating expenses|running cost|capital', m['table']['row'].lower()):
        return None
    d = re.sub(r'not (?:counted as |treated as |part of |included in )?(?:the )?patient revenue|not (?:a )?part of (?:that |the )?patient revenue', ' none ', d)
    if m['money'] and re.search(r'inpatient revenue (?:of|was|stood at|came to|at)\s*$', d):
        return 'ip'
    d = re.sub(r'(?:separate|different|distinct)(?: stream)? from (?:the )?(?:inpatient|outpatient) revenue[^,.;]*', ' ', d)
    # "outpatient services, a different stream from inpatient care, brought in X": the aside names the other stream
    d = re.sub(r',\s*(?:a|which is a) (?:separate|different|distinct)(?: stream| line)? from (?:the )?(?:inpatient|outpatient) (?:care|services)\s*,(?!\s*(?:which|whose|where|in which))', ', ', d)
    d = re.sub(r'\(?\b(?:both )?inpatient (?:and|plus|&) outpatient(?: care| services| streams?)?(?: combined)?\)?', ' both streams ', d)
    d = re.sub(r'(?:covering|including|combining|spanning|from both|across|of) (?:both )?inpatient (?:and|plus|&) outpatient(?: care| services| streams?)?|\(?inpatient plus outpatient\)?|inpatient and outpatient (?:care|services) combined', ' both streams ', d)
    if m['money']:
        k = nearest(d[-160:], MKW)
        if re.match(r'^\W*(?:as a |as |for (?:a|the) )?(?:grant|pharmacy|towards|for the new|for a new|on the new|in grants?)', a):
            k = 'none'
        if re.match(r'^\W*(?:(?:crore|cr|lakh|million|billion)\s+)?(?:(?:it|we|the hospital|that it|that we)\s+)?(?:(?:earned|generated|came|coming|contributed|was|were|brought in|of revenue|of income|recorded|booked)\s+){0,2}(?:from|in|by|for) (?:its |the )?(?:inpatient|\bwards?\b)', a):
            k = 'ip'
        elif re.match(r'^\W*(?:(?:crore|cr|lakh|million|billion)\s+)?(?:(?:it|we|the hospital|that it|that we)\s+)?(?:(?:earned|generated|came|coming|contributed|was|were|brought in|of revenue|of income|recorded|booked)\s+){0,2}(?:from|in|by|for) (?:its |the )?outpatient', a):
            k = 'op'
        if re.match(r'^\W*(?:crore|cr|lakh|million|billion)?\W*(?:in|as|of|on) (?:operating |running )?(?:expenses|costs|expenditure)', a):
            k = 'none'
        if re.match(r'^\W*(?:crore|cr|lakh|million|billion)?\W*(?:from|in|as|of) (?:its |the )?(?:pharmacy|ancillary|grants?|donations?|research|investment|interest)', a):
            k = 'none'
        if k == 'none':
            return None
        return k
    if m['pct']:
        z = d[-120:] + ' ' + re.split(r'[.;]', a)[0]
        if re.search(r'occupan', z):
            return 'occ'
        k = nearest(d[-120:], [('op_share', r'outpatient'), ('ip_share', r'inpatient|\bwards?\b')]) or nearest(re.split(r'[.;,]', a)[0], [('op_share', r'outpatient'), ('ip_share', r'inpatient|\bwards?\b')])
        if k:
            return k
        return None
    lab = (m['table']['row'] if m['table'] else '').lower()
    z = (lab or d[-60:]) + ' ' + a[:40]
    if re.match(r'^\s*(?:inpatient )?admissions?\b|^\s*(?:patients )?admitted', a):
        per = 'year'
        zone = a[:45] + ' ' + d[-90:]
        if re.search(r'per day|a day|every day|daily|each day', zone): per = 'day'
        elif re.search(r'per month|a month|every month|monthly|each month', zone): per = 'month'
        return 'adm_' + per
    if re.match(r'^\s*beds?\b', a) or re.search(r'\bbeds?\b', lab) or re.search(r'\bbeds?\W*$', d[-20:]):
        return 'beds'
    if re.match(r'^\s*(?:doctors|physicians|consultants|specialists)', a) or re.search(r'doctor', lab) or re.search(r'doctors\W*$|medical staff', d[-40:]) and not re.search(r'admission', a[:30]):
        return 'doctors'
    if re.match(r'^\s*(?:surger|operations|procedures)', a) or re.search(r'surger', lab) or re.search(r'surger', d[-40:]):
        return 'surg'
    if re.match(r'^\s*(?:outpatient|opd|visits|consultations)', a) or re.search(r'outpatient|visits|consultation', lab) or re.search(r'outpatient (?:visits|volume|footfall)|visits|consultations', d[-50:]):
        return 'opd'
    if re.search(r'admission|admitted|inpatient', z + ' ' + d[-120:]):
        per = 'year'
        zone = (lab or d[-80:]) + ' ' + a[:45]
        if re.search(r'per day|a day|every day|daily|each day|per calendar day', zone):
            per = 'day'
        elif re.search(r'per month|a month|every month|monthly|each month', zone):
            per = 'month'
        return 'adm_' + per
    return None


def extract(text):
    text = norm_caps(text)
    doc = Doc(text)
    R = {}
    roles = {}
    for m in doc.ms:
        desc = m['desc'].lower()
        d = desc if m['table'] else (m['pre'].lower() + ' ' + desc)
        if m['table']:
            oc = ' '.join(c for j, c in enumerate(m['table'].get('cells', [])) if j != m['table']['col'] and j > 0).lower()
            d = desc + ' ' + oc
        r = None
        if m['table'] and m['money']:
            # the row label decides the stream; note cells after the value (e.g. "Patient revenue") only break ties
            r = role(m, desc)
        if r is None:
            r = role(m, d)
        if r is None and not m['table'] and re.match(r'^\W*(?:it|that figure|the figure|this figure|that number|the number|this number|the count|that count|this count|the total|that total)\b', m['pre'].strip().lower() or 'x'):
            ca_ = m['clause_span'][0]
            ps_ = text[max(0, text.rfind('.', 0, ca_ - 2) + 1):ca_].lower()
            r = role(m, ps_ + ' ' + d)
            if r is None and m['money']:
                k_ = nearest(ps_, MKW)
                r = k_ if k_ in ('ip', 'op', 'tot') else None
        if r is None and m['inherit'] is not None and (re.search(r'revised|replac|correct|true|restat|reconcil', d[-90:]) or re.match(r'^\W*(?:\w+\s+){0,2}(?:now )?replaces', m['after'][:40].lower())):
            r = roles.get(id(m['inherit']))
        roles[id(m)] = r
        if r is None or m['orig']:
            continue
        if m['table'] and not m['distract'] and re.search(r'\b(?:sister|partner|rival|neighbou?r|competitor|peer)\b', ' '.join(c for j, c in enumerate(m['table'].get('cells', [])) if j != m['table']['col']).lower()):
            m['distract'] = True
        key = ('n_' if m['distract'] else '') + ('p_' if m['prev'] else '') + r
        R.setdefault(key, []).append(m['v'])
    return R, doc


def features(text):
    R, doc = extract(text)
    g = lambda k: R[k][0] if R.get(k) else None
    ip, tot, op, sh, osh = g('ip'), g('tot'), g('op'), g('ip_share'), g('op_share')
    src = 'direct'
    if ip is None and tot is not None:
        if sh is not None:
            ip, src = tot * sh / 100, 'share'
        elif osh is not None:
            ip, src = tot * (1 - osh / 100), 'oshare'
        elif op is not None:
            ip, src = tot - op, 'minus'
    # plausibility: inpatient revenue should be a large positive share of total patient revenue
    if src != 'direct' and ip is not None and (ip <= 0 or (tot and ip < 0.2 * tot)):
        best = None
        for t_ in R.get('tot', []):
            for o_ in R.get('op', []):
                if 0.2 * t_ <= t_ - o_ <= 0.98 * t_:
                    best = t_ - o_
                    break
            if best is not None:
                break
        if best is None and sh is not None:
            for t_ in R.get('tot', []):
                if t_ * sh / 100 > 1e8:
                    best = t_ * sh / 100
                    break
        ip = best
    adm = None
    MINV = {'year': 500, 'month': 40, 'day': 3}
    for per, mult in (('year', 1), ('month', 12), ('day', 365)):
        vals = [v for v in R.get('adm_' + per, []) if v >= MINV[per]]
        if vals:
            adm = vals[0] * mult
            break
    p_adm = None
    for per, mult in (('year', 1), ('month', 12), ('day', 365)):
        if g('p_adm_' + per) is not None:
            p_adm = g('p_adm_' + per) * mult
            break
    f = dict(ip=ip, tot=tot, op=op, ip_share=sh, adm=adm, p_ip=g('p_ip'), p_adm=p_adm, beds=g('beds'), occ=g('occ'),
             doctors=g('doctors'), opd=g('opd'), surg=g('surg'), src=src)
    return f, R
