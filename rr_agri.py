import re
from rr_engine import Doc, norm_caps


def unit_of(m):
    a = m['after'][:40].lower()
    if re.match(r'^\s*(?:quintals?|q)\s*(?:per|/|an|a)\s*acre', a): return 'q_per_acre'
    if re.match(r'^\s*(?:per|/|a|an|for each|every)\s*quintal', a): return 'per_q'
    if re.match(r'^\s*(?:per|/|a|an|for each|every)\s*acre', a): return 'per_acre'
    if re.match(r'^\s*(?:rupees\s+)?(?:per|/|a)\s*quintal', a): return 'per_q'
    if re.match(r'^\s*(?:rupees\s+)?(?:per|/|a)\s*acre', a): return 'per_acre'
    if re.match(r'^\s*acres?', a): return 'acres'
    if re.match(r'^\s*(?:metric )?tonnes?', a): return 'tonnes'
    if re.match(r'^\s*quintals?', a): return 'quintals'
    if re.match(r'^\s*(?:mm|millimet)', a): return 'mm'
    if re.match(r'^\s*(?:member )?(?:farmers|members|growers)', a): return 'members'
    return None


def role(m, desc_all):
    """desc_all: lowercase description text used for keywords."""
    u = unit_of(m)
    d = desc_all
    tail = d[-90:]
    if m['money']:
        realised_which = bool(re.search(r'reali[sz]ed,?\s*(?:which|and it|and)\s*(?:averaged|came to|was|stood at)\s*$', d[-60:]))
        dd = re.sub(r'\(?(?:covering|including|includes|which covers|on)\s+(?:seed|inputs)[^.]*?irrigation\)?', ' ', d)
        dd = re.sub(r'(?:a |which is a |is a )?(?:different|separate) (?:price|figure|rate)?\s*from (?:what|the price)[^,.]*?reali[sz]ed|(?:rather than|not) (?:the price )?what [^,.]*?reali[sz]ed|did not (?:itself )?reali[sz]e|not (?:a price )?reali[sz]ed by', ' ', dd)
        dd = re.sub(r'component of (?:the )?(?:total )?[^:,.]*?cost[^:,.]*', 'component ', dd)
        dd = re.sub(r'(?:a |which is a |is a )?(?:different|separate),?(?: [\w-]+)? (?:price|figure|rate)(?: altogether| again| entirely)?(?: from (?:what|the one|the price)[^,.;]*)?|not what [^,.;]*?(?:received|reali[sz]ed|obtained|got)', ' ', dd)
        dd = dd[-160:]
        kws = [('none', r'subsid|grant|loan|equipment|drip|capital|insurance|dividend|bonus|turnover|revenue|sales value|income|\bfees?\b|\bbank'),
               ('fert', r'component|of which|accounted for|fertili[sz]er (?:alone|cost|bill|spend|expense|outlay|purchases?)|(?:cost|spend|outlay|expenditure) on fertili[sz]er|seed cost|labour cost|fertili[sz]er (?:is|was|came|made)'),
               ('msp', r'minimum support price|support price|\bmsp\b|minimum support|policy price|support level|policy floor'),
               ('mandi', r'mandi modal price|mandi price|modal price|market price|\bmandi|\bmodal|market rate|open-market|open market'),
               ('cost', r'cost|spent|spend|expenditure|outlay'),
               ('price', r'realis|price|sold|fetched|obtained|earned')]
        best, bpos = None, -1
        for k, p in kws:
            for mm in re.finditer(p, dd):
                if mm.end() > bpos:
                    best, bpos = k, mm.end()
        pa = re.split(r'[,;.|\n]|\bwhile\b|\bwhereas\b|\bbut\b|\bagainst\b', m['after'][:70].lower())[0]
        if not m['raw'].rstrip().endswith(',') and not re.match(r'^\s*(?:per quintal)?\s*[,;.]', m['after']) and re.match(r'^\W*(?:per quintal\W*)?(?:(?:as\s+)?(?:the\s+)?(?:average\s+)?(?:price\s+)?(?:(?:that|which|what)\s+)?(?:we|it|they|members|(?:the|our|its) (?:cooperative|samiti|fpo|company|society|organisation))\s+(?:actually\s+)?(?:reali[sz]ed|obtained|received)|(?:actually\s+)?(?:reali[sz]ed|obtained|received) (?:on|by|from) (?:our|its|the)|actually (?:reali[sz]ed|obtained|received)|obtained on (?:its|our) sales|as (?:the |its |our )?(?:average )?reali[sz]ed)', pa) and not re.search(r'not what|not the|rather than|instead of', pa) and best in ('msp', 'mandi', 'cost', None):
            best = 'price'
        if u == 'per_q' and best in ('cost', 'fert', None):
            best = 'price' if best != 'fert' else best
        if u == 'per_acre' and best in ('price', None):
            best = 'cost'
        if best in (None, 'fert') and m['v'] > 2e5 and re.search(r'seed,? (?:and )?fertili[sz]er,? (?:and )?labour,? and irrigation', d[-220:]) and not re.search(r'subsid|grant|loan', dd[-80:]):
            return 'cost_total'
        if best == 'cost' and re.match(r'^\W*(?:per acre\W*)?(?:,\s*)?(?:which\s+)?(?:is|was|being|remains)?\s*(?:only|just|merely)?\s*(?:one|a|an)\s+(?:single\s+)?(?:component|part|element|item|piece)\b', m['after'].lower()):
            best = 'fert'
        if best == 'none':
            return None
        if realised_which:
            best = 'price'
        if best == 'cost' and (m['v'] > 2e6 or (re.search(r'all members|together|whole', dd[-120:]) and m['v'] > 2e5)) and u != 'per_acre':
            return 'cost_total'
        return best
    if m['pct']:
        return None
    if u == 'tonnes' and not re.search(r'warehouse|storage|capacity', tail[-50:] + re.split(r'[.|\n]', m['after'][:30].lower())[0]):
        return 'prod_t'
    if u == 'quintals' and not re.search(r'yield|per acre', tail[-25:]):
        return 'prod_q'
    if u == 'acres':
        return 'area'
    if u == 'q_per_acre' or (re.search(r'yield', tail[-50:]) and u in (None, 'quintals')):
        return 'yield'
    if u == 'mm' or re.search(r'rain', tail[-30:]):
        return None
    if re.search(r'warehouse|storage|capacity', tail[-50:] + ('' if m['table'] else re.split(r'[.|\n]', m['after'][:30].lower())[0])):
        return None
    rowl = m['table']['row'].lower() if m['table'] else ''
    if rowl and re.search(r'\barea\b|acres', rowl) and not re.search(r'per acre|yield', rowl):
        return 'p_area_' if False else 'area'
    if u == 'members' or re.search(r'member|farmers', rowl) or (not m['table'] and re.search(r'(members?|farmers)\W*(?:numbered|number|total|stood at|count|was|were|is|are|of)?\W*$', tail[-30:]) and u not in ('acres', 'tonnes', 'quintals', 'q_per_acre')):
        return None
    if u == 'acres' or re.search(r'\barea\b|acres', tail[-50:]):
        return 'area'
    if u == 'tonnes' or (m['table'] and 'tonne' in d):
        return 'prod_t'
    if u == 'quintals' or (m['table'] and 'quintal' in d) or re.search(r'production|harvest|output', tail[-50:]):
        return 'prod_q'
    return None


def extract(text):
    text = norm_caps(text)
    doc = Doc(text, all_others=True)
    R = {}
    roles = {}
    for m in doc.ms:
        desc = m['desc'].lower()
        if m['table']:
            desc_all = desc
        else:
            desc_all = m['pre'].lower() + ' ' + desc
        r = role(m, desc_all)
        if r is None and m['revised'] and m['inherit'] is not None:
            r = roles.get(id(m['inherit']))
        if r is None and not m['table'] and re.search(r'revised|replac|correct', desc_all[-60:]) and m['inherit'] is not None:
            r = roles.get(id(m['inherit']))
        roles[id(m)] = r
        if r is None or m['orig']:
            continue
        key = ('n_' if m['distract'] else '') + ('p_' if m['prev'] else '') + r
        R.setdefault(key, []).append(m['v'])
    return R, doc


def features(text):
    R, doc = extract(text)
    g = lambda k: R[k][0] if R.get(k) else None
    prod = g('prod_q') if g('prod_q') is not None else (g('prod_t') * 10 if g('prod_t') is not None else None)
    f = dict(price=g('price'), cost=g('cost'), yld=g('yield'), area=g('area'), prod=prod,
             msp=g('msp'), mandi=g('mandi'), fert=g('fert'), p_yld=g('p_yield'), p_area=g('p_area'))
    if f['cost'] is None and g('cost_total') and f['area']:
        f['cost'] = g('cost_total') / f['area']
    if f['yld'] is None and prod and f['area']:
        f['yld'] = prod / f['area']
    if f['yld'] is not None and prod and f['area'] and abs(f['yld'] - prod / f['area']) > 0.1 * (prod / f['area']):
        f['yld'] = prod / f['area']
    if len(set(R.get('cost', []))) > 1 and f['yld'] and f['price']:
        rev_ = f['yld'] * f['price']
        ok_ = [c for c in R['cost'] if 0.15 * rev_ <= c <= 2.0 * rev_]
        if ok_ and f['cost'] not in ok_:
            f['cost'] = ok_[0]
    if f['yld'] is None and prod and f['area']:
        f['yld'] = prod / f['area']
    # Stated figures in the training reports come on fixed grids (yield to 0.1 quintal per acre, cost per acre in
    # steps of Rs 50). A value derived from a rounded total is moved back onto that grid when the rounding of the
    # total explains the difference.
    if f['yld'] is not None and g('yield') is None and prod and f['area']:
        bound = (5.0 if g('prod_q') is None else 0.5) / f['area'] + 1e-9
        if abs(f['yld'] - round(f['yld'], 1)) <= bound:
            f['yld'] = round(f['yld'], 1)
    if f['cost'] is not None and g('cost') is None and g('cost_total') and f['area']:
        snapped = 50 * round(f['cost'] / 50)
        if abs(f['cost'] - snapped) <= 500.0 / f['area'] + 1e-9:
            f['cost'] = float(snapped)
    return f, R
