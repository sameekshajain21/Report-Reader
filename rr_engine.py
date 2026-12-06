"""Shared document analysis: mentions, entities, time and revision flags."""
import re
from rr_ctx import contexts, find_years

ORG_SUFFIX = (r'(?:Kisan FPO|FPO|Krishak Sahakari Samiti|Farmers Producer Company|Agro Producer Cooperative|'
              r'Agro Cooperative|Kisan Samiti|Samiti|Cooperative|Producer Company|'
              r'Multispeciality Hospital|Hospital|Healthcare|Medical Centre|Institute of Medical Sciences|Clinic|'
              r'Corp|Corporation|Holdings|Industries|Enterprises|Limited|Ltd|Group|Technologies|Systems|Infra|Motors|Foods|Textiles|'
              r'Estates|Realty|Developers|Builders|Towers|Gardens|Residency|Heights|Enclave|Greens|Park|Homes|Villas|Square|Vista)')
STEM = re.compile(r'\b([A-Z][a-z]{3,}(?: [A-Z][a-z]+)?) ' + ORG_SUFFIX + r'\b')
CUE = re.compile(r'\b(sister|partner|rival|neighbou?r(?:ing)?|competitor|peer|other cooperative|previous project|earlier project|nearby project)\b', re.I)
PREV = re.compile(r'year earlier|previous year|the year before|year immediately before|immediately preceding|year prior|prior[- ]year|last year|preceding year|a year ago|'
                  r'year before|previous season|last season|prior season|season earlier|season before|comparison year|the previous|in the previous|'
                  r'base year|earlier year|before the period', re.I)
ORIG_PRE = re.compile(r'first (?:been )?(?:reported|recorded|noted|circulated|put|stated|given|published|announced|estimated|shown|presented|quoted|disclosed)|'
                      r'originally|initially|first published|first count|earlier tally|in the first count|provisional|earlier (?:figure|estimate)|'
                      r'(?:original|superseded)', re.I)
REV_POST = re.compile(r'^\W*(?:and |which |but |,)?\s*(?:was |were |has been |had been )?(?:later |subsequently |since |then )?(?:been )?(?:revised|corrected|restated|updated|amended)', re.I)
GENERIC_STEMS = {'Project', 'Projects', 'Company', 'Facility', 'Unit', 'Phase', 'Cooperative', 'Hospitals', 'Firm', 'Developer', 'The', 'This', 'Our', 'City', 'Shri', 'Sri', 'New', 'Partner', 'Sister', 'Neighbouring', 'Rival',
                 'Members', 'Average', 'Total', 'State', 'Government', 'District'}


KEYWORDS_LC = {'revised', 'corrected', 'restated', 'original', 'current', 'previous', 'total', 'inpatient', 'outpatient',
               'launch', 'booked', 'unsold', 'average', 'operating', 'expenses', 'revenue', 'profit', 'cost', 'price', 'yield', 'not', 'only'}


def norm_caps(text):
    """Lower-case words written in capitals for emphasis (e.g. 'REVISED'), keeping names: a capitalised word that
    also appears in title case elsewhere in the report becomes title case. Lengths are unchanged."""
    titled = set(re.findall(r'\b[A-Z][a-z]{2,}\b', text))
    lower = set(re.findall(r'\b[a-z]{4,}\b', text))
    def f(m):
        w = m.group(0)
        if w.lower() in lower or w.lower() in KEYWORDS_LC:
            return w.lower()
        if w.title() in titled:
            return w.title()
        if w in ('RERA', 'MSP', 'INR', 'FMCG', 'OPD', 'ICU', 'FY', 'PR', 'CEO', 'CFO', 'MD', 'IT', 'NGO', 'RS'):
            return w
        return w.lower()
    return re.sub(r'\b[A-Z]{4,}\b', f, text)


def stems(text):
    out = []
    for m in STEM.finditer(text):
        s = m.group(1).split()
        s = [w for w in s if w not in GENERIC_STEMS]
        if s:
            out.append((m.start(), s[-1] if s[-1] not in ('Kisan', 'Agro', 'Krishak', 'Farmers') else s[0]))
    return out


class Doc:
    def __init__(self, text, all_others=False):
        self.text = text
        self.ms, self.yrs = contexts(text)
        self.cur = max([y for _, _, y in self.yrs], default=None)
        st = stems(text)
        title = text.strip().split('\n')[0]
        tl = len(text) - len(text.lstrip()) + len(title)
        own = [s for p, s in st if p < tl]
        if not own and st:
            from collections import Counter
            cnt_ = Counter(s for p, s in st if not CUE.search(text[max(0, p - 60):p]))
            if cnt_:
                own = [cnt_.most_common(1)[0][0]]
        self.distract = set()
        DEV = re.compile(r'\s(?:Developers|Estates|Realty|Builders|Infra)\b')
        for cm in CUE.finditer(text):
            send = re.search(r'[.\n]', text[cm.end():])
            send = cm.end() + (send.start() if send else 200)
            after_st = [(p, s) for p, s in st if cm.end() <= p < max(cm.end() + 80, send) and s not in own]
            nondev = [(p, s) for p, s in after_st if not DEV.match(text[p + len(s):p + len(s) + 12])]
            if nondev:
                for p, s in nondev:
                    if p < send:
                        self.distract.add(s)
                self.distract.add(nondev[0][1])
            before_st = [(p, s) for p, s in st if cm.start() - 45 <= p < cm.start() and s not in own]
            if before_st and re.search(r'^[^.;]*,\s*(?:a|an|the|its|our)?\s*$', text[before_st[-1][0]:cm.start()]):
                self.distract.add(before_st[-1][1])
        for w in re.findall(r'\b(?:Sister|Partner|Rival)\s+([A-Z][a-z]+)', text):
            if not re.fullmatch(ORG_SUFFIX, w) and w not in own and w not in GENERIC_STEMS:
                self.distract.add(w)
        # neighbour names that appear with FPO etc. but never in title
        if own:
            for p, s in st:
                if s not in own and s not in self.distract:
                    # any non-own org mentioned inside a clause with a cue word
                    pass
        self.own = set(own)
        if all_others and own:
            for p, s_ in st:
                if s_ not in self.own:
                    self.distract.add(s_)
        self._annotate()

    def para_of(self, pos):
        a = self.text.rfind('\n', 0, pos)
        b = self.text.find('\n', pos)
        return a + 1, (b if b >= 0 else len(self.text))

    def _annotate(self):
        text = self.text
        last_orig = None
        _pm = None
        for m in self.ms:
            tb = m['table']
            ca, cb = m['clause_span']
            m['pre'] = text[ca:m['s']]
            m['desc'] = (tb['headers'][0] + ' || ' + tb['row'] + ' | ' + tb['hdr']) if tb else m['local']
            # distractor detection
            d = False
            names = set(re.findall(r'\b[A-Z][a-z]{3,}\b', m['clause']))
            if names & self.distract:
                # but if the clause also names own entity before the distractor name nearest to mention, check local
                pre_names = re.findall(r'\b[A-Z][a-z]{3,}\b', m['pre'])
                rel = [n for n in pre_names if n in self.distract or n in self.own]
                if rel and (rel[-1] in self.distract or rel[0] in self.distract):
                    d = True
                if not rel:
                    ptxt = m['clause'][m['e'] - ca:]
                    pn = [(mm.start(), mm.group(0)) for mm in re.finditer(r'\b[A-Z][a-z]{3,}\b', ptxt) if mm.group(0) in self.distract or mm.group(0) in self.own]
                    if pn and pn[0][1] in self.distract and pn[0][0] < 60 and not re.search(r'while|whereas|\bbut\b|against|compared|than|versus|,\s*and\b|;', ptxt[:pn[0][0]], re.I):
                        d = True
            if CUE.search(m['pre']) and not re.search(r'\bour\b|\bwe\b', m['pre'][CUE.search(m['pre']).end():], re.I):
                d = True
            if tb:
                rowtxt = tb['headers'][0] + ' ' + tb['row'] + ' ' + tb['hdr']
                d = bool(CUE.search(rowtxt) or (set(re.findall(r'\b[A-Z][a-z]{3,}\b', rowtxt)) & self.distract))
            if not tb and not d:
                pa, pb = self.para_of(m['s'])
                para_pre = text[pa:ca]
                last_ent = None
                for mm_ in re.finditer(r'\b[A-Z][a-z]{3,}\b|\b(?:sister|partner|rival|neighbou?r(?:ing)?)\b', para_pre, re.I):
                    w_ = mm_.group(0)
                    if re.search(r'(?:\bthan|\bversus|\bvs\.?|\bagainst|compared (?:with|to)|\bunlike|relative to)\s+(?:the\s+)?(?:[A-Z][a-z]+\s+){0,2}$', para_pre[max(0, mm_.start() - 40):mm_.start()]):
                        continue
                    if w_ in self.distract or CUE.match(w_):
                        last_ent = 'd'
                    elif w_ in self.own:
                        last_ent = 'o'
                if last_ent == 'd' and \
                        re.search(r'\b(it|its|their|they|the (?:sister|partner|rival|neighbou?r)|that (?:hospital|company|cooperative|project|tower|development)|the (?:tower|development) (?:holds|has|comprises))\b', m['pre'], re.I) and \
                        not re.search(r'\b(our|we)\b', m['pre'], re.I) and not re.search(r"\bthe (?:fpo|cooperative|samiti|society|company|group)(?:'s|’s)", m['pre'], re.I) and not (set(re.findall(r'(?<!than )(?<!with )\b[A-Z][a-z]{3,}\b', m['pre'])) & self.own):
                    d = True
            if not tb or True:
                ls = text.rfind('\n', 0, m['s']) + 1
                line = text[ls:m['s']]
                heading = ''
                for hl in re.finditer(r'(?m)^(?:\*\*[^\n]+\*\*|#+ [^\n]+|[^\n|]{3,80}:)[ \t]*$', text[:ls]):
                    heading = hl.group(0)
                    hend = hl.end()
                if heading and line.lstrip()[:2] in ('- ', '* ', '• '):
                    # only if no blank-line-separated prose paragraph in between
                    between = text[hend:ls]
                    if not re.search(r'\n\s*\n[^-*|\s]', between):
                        hn = set(re.findall(r'\b[A-Z][a-z]{3,}\b', heading))
                        if CUE.search(heading) or (hn & self.distract):
                            d = True
                        elif hn & self.own:
                            d = d and bool(set(re.findall(r'\b[A-Z][a-z]{3,}\b', line)) & self.distract)
            m['distract'] = d
            # year of mention
            post_y = find_years(m['post'][:70])
            loc_y = find_years(m['local'][-90:])
            y = None
            if tb:
                cells_ = [c for j, c in enumerate(tb.get('cells', [])) if j != tb['col']]
                for t in [tb['row'], tb['hdr']] + cells_:
                    yy = find_years(t)
                    if yy:
                        y = yy[-1][2]
                        break
            elif post_y and (post_y[0][0] < 25 or re.search(r'\b(?:in|during|for) (?:the )?(?:\w+ )?$', m['post'][:post_y[0][0]])) and post_y[0][0] < 50 and not re.search(r'[,;]|\bthan\b|\bagainst\b|\bbelow\b|\babove\b|\bwhen\b', m['post'][:post_y[0][0]]):
                y = post_y[0][2]
            elif loc_y:
                lo_ = m['local'][-90:]
                off_ = len(m['local']) - len(lo_)
                cand_ = [yy for yy in find_years(lo_) if not re.search(r'(?:registered|founded|established|incorporated|since|set up|formed)\s+(?:in\s+)?$', lo_[max(0, yy[0] - 20):yy[0]], re.I) and not (m['local'] is not None and off_ + yy[0] < 25 and m['local'][:off_ + yy[0]].strip() and any(k_['e'] == m['s'] - len(m['local']) for k_ in []))]
                # skip a year that directly follows the previous mention (it belongs to that mention)
                prev_ms = [k_ for k_ in self.ms if k_['e'] <= m['s'] - len(m['local']) + 1 and k_['e'] >= m['s'] - len(m['local']) - 1]
                if prev_ms:
                    cand_ = [yy for yy in cand_ if off_ + yy[0] > 25 or not re.match(r'^[^,;]{0,22}$', m['local'][:off_ + yy[0]])]
                if cand_:
                    y = cand_[-1][2]
            wm = re.search(r'((?:19|20)\d\d)\b[^.;\d]{0,12},?\s*when\b[^.;\d]{0,60}$', m['local'])
            if wm and not tb:
                y = int(wm.group(1))
            if y is None and not tb:
                sy_ = [yy for yy in find_years(m['pre'][:40]) if yy[0] < 25]
                if sy_ and re.match(r'^\W*(?:in|for|during|by|over)?\s*(?:the\s*)?(?:year ended (?:31 )?march,?\s*)?(?:fy|fiscal|kharif|rabi|season)?\s*', m['pre'][:sy_[0][0]].lower()) and len(m['pre'][:sy_[0][0]].strip()) < 22:
                    y = sy_[0][2]
            if y is None and not tb:
                py_ = find_years(m['pre'])
                if py_ and re.search(r'that year|the same year|that period|in that|then', m['post'][:60] + m['local'][-40:], re.I):
                    y = py_[-1][2]
            if y is not None and not tb:
                _occ = [z for z in find_years(m['clause']) if z[2] == y]
                if _occ and all(re.search(r'(?:registered|founded|established|incorporated|formed|set up|began operations|started operations)\s+(?:in\s+)?(?:the\s+)?(?:year\s+)?$', m['clause'][:z[0]], re.I) for z in _occ):
                    y = None
            m['yr'] = y
            ctxt = m['desc'].lower()
            post_nounit = re.sub(r'^\W*(?:quintals? per acre|quintals?|acres?|tonnes?|per quintal|per acre|admissions?|inpatient admissions|beds|apartments?|units)\b', '', m['post'].lower())
            ctxt_seg = re.split(r',\s*(?:and|while|but|whereas)\b|;', ctxt)[-1] if not tb else ctxt
            post_seg = re.split(r'[,;.]|\band\b|\bwhile\b|\bwhereas\b|\bbut\b|\bcompared\b|\bagainst\b|\bup from\b|\bdown from\b|\bthan\b', m['post'].lower())[0] if not tb else ''
            prev = bool(PREV.search(ctxt_seg)) or bool(re.search(r'(?:in total |in all |overall )?(?:the year before|a year earlier|the previous year|the prior year|last year|last season|the previous season)\s*$', post_seg)) or bool(re.match(r'^\W*(?:(?:recorded|reported|logged|handled|seen|registered|achieved|earned|was|were)\s+)?(?:in |for |during )?(?:the )?(?:previous|prior|preceding|last|a year earlier|year before|the year before)', post_nounit))
            if not tb and re.search(r'\bfrom\s*$', m['local'].lower()):
                py2 = find_years(m['post'])
                if PREV.search(m['post'].lower()) or (py2 and self.cur and py2[0][2] < self.cur):
                    prev = True
            if not prev and not tb:
                _cp = text_clause_pre = m['clause'][:max(0, m['s'] - m['clause_span'][0])].lower()
                if re.match(r'^\W*(?:compared (?:with|to) |as for |in |during |for )?(?:the |a |that )?(?:(?:previous|prior|preceding|last) (?:season|year)|(?:season|year) (?:earlier|before))\s*,', _cp) and not re.search(r'this season|this year|current|\bnow\b|\bto\s*$', _cp):
                    prev = True
            if not prev and not tb and y is None and self.cur is not None:
                _cpx = m['clause'][:max(0, m['s'] - m['clause_span'][0])]
                _cy = set(z[2] for z in find_years(_cpx) if not re.search(r'(?:registered|founded|established|incorporated|formed|set up|since|began|started|opened|launched|commissioned)\s+(?:in\s+)?(?:the\s+)?(?:year\s+)?$', _cpx[:z[0]].lower()))
                if len(_cy) == 1 and list(_cy)[0] < self.cur and not re.search(r'\b(?:to|from|versus|against|than)\s*$', m['local'].lower()):
                    prev = True
            prevm = PREV.search(ctxt)
            if not prevm and not tb:
                pm_ = re.match(r'^\W*(?:in |during |for |by )?(?:the |a |that )?(?:year earlier|previous year|year before|prior year|preceding year|last year|last season|previous season|prior season|a year ago|year prior)\b', m['pre'].lower())
                if pm_ and not re.search(r'this season|this year|current|\bnow\b|to\s*$', m['local'].lower()) and not re.match(r'^\W*\w*\s*(?:to|,? to)\b', m['pre'][pm_.end():].lower()):
                    prev = True
            if y is not None and self.cur is not None:
                if y < self.cur:
                    prev = True
                elif y == self.cur and re.search(r'(?:year|period|one)\s+(?:just\s+|immediately\s+)?(?:before|preceding|prior to)\s+(?:the\s+)?(?:fy|fiscal|financial year|year ended|\d)', (ctxt if tb else m['clause'][:max(0, m['s'] - m['clause_span'][0])].lower())) and len(find_years(ctxt if tb else m['clause'][:max(0, m['s'] - m['clause_span'][0])])) == 1:
                    prev = True
                elif y == self.cur and not tb:
                    ys_ = [yy for yy in find_years(m['local'])]
                    before_yr = bool(ys_) and re.search(r'before\s+(?:the\s+)?(?:\w+\s+)?$', m['local'][:ys_[-1][0]].lower())
                    if not (prevm and (not ys_ or prevm.start() > ys_[-1][0] or before_yr)) and not (prev and not ys_):
                        prev = False
                elif y == self.cur:
                    prev = False
            if not tb and re.match(r'^\W*(?:(?:inpatient |total )?(?:admissions?|patients|apartments|units|acres|quintals?(?: per acre)?)\s+)?(?:in |during )?(?:a year earlier|the year before|the previous year|the prior year|a year ago|last year|last season|the previous season|a season earlier|the season before|the prior season)\b', m['post'].lower()):
                prev = True
            if re.search(r'(?:(?:last|previous|prior|preceding) (?:season|year)|year before|year earlier|a year ago)[^.\d]{0,30}\bto\s*$', ctxt) or re.match(r'^\W*(?:quintals? per acre |acres |per quintal |per acre )?(?:this|the current) (?:season|year)', m['post'].lower()):
                prev = False if not (y is not None and self.cur is not None and y < self.cur) else prev
            if not prev and not tb and y is None and _pm is not None and _pm['prev'] and _pm['clause_span'] == m['clause_span']:
                _btw = text[_pm['e']:m['s']].lower()
                if re.search(r'\band\b', _btw) and len(_btw) < 70 and not re.search(r'[;,]|\bthat\b|\bwhile\b|\bwhereas\b|\bbut\b|\bcompared\b|\bagainst\b|\bthan\b|\bversus\b|\bthis (?:year|season)\b|\bcurrent\b|\bnow\b|\bitself\b|\btoday\b|\bto\b|\bfrom\b', _btw) and not find_years(_btw):
                    prev = True
            m['prev'] = prev
            _pm = m
            # revision
            om_ = None
            om_ = None
            for _o in ORIG_PRE.finditer(ctxt):
                if not re.search(r'(?:replac\w*|supersed\w*|in place of|instead of)\s+(?:the\s+|that\s+|its\s+)?$', ctxt[:_o.start()]) and not re.match(r'\s*by\b', ctxt[_o.end():]):
                    om_ = _o
            orig = bool(om_) and not re.search(r'revised|correct|restat|replac|true', ctxt[-50:]) and not re.search(r'revised|corrected|restated|replac|[:;]\s*(?:the\s+)?(?:current|present)|\bat present\b|\bnow\b|\btoday\b', ctxt[om_.end():] if om_ else '')
            if re.match(r'^\W*(?:per (?:quintal|acre|unit|square foot)\W*)?(?:and |,\s*)?(?:was |has been )?(?:revised|corrected) (?:upward|downward|up|down)', m['post'].lower()):
                pass
            elif REV_POST.search(m['post'][:60]) or REV_POST.search(post_nounit[:60]) or re.match(r'^\W*(?:per (?:square foot|sq\.? ?ft|unit|apartment|quintal|acre)\W*)?,?\s*but (?:that|it|this)(?: figure)? (?:has|had|was) (?:since |later |subsequently )?(?:been )?(?:revised|corrected|restated)', m['post'].lower()):
                orig = True
            if re.match(r'^[^.\d|]{0,80}\.\s*(?:[A-Z][^.\d|]{0,50},\s*)?(?:That|This|The|It|this|that|it)\s*(?:initial\s+|original\s+|earlier\s+|first\s+|launch\s+)?(?:figure|number|count|total|estimate|price|rate|filing)?\s*(?:has|had|was)\s*(?:since |later |subsequently |now )?(?:been )?(?:revised|corrected|restated|superseded|updated)(?!\s*(?:and|,)?\s*(?:it |now |which )?(?:replaces|supersedes|takes the place of|stands in place of))(?!\s*[:;,]?\s*(?:it|the figure|the number|the original)\s+(?:was|had been)\s+(?:first|originally|initially)\s+(?:reported|stated|given|published|recorded))', text[m['e']:m['e'] + 200]):
                orig = True
            if not tb and re.search(r'\b(?:was|were|had been)\s+(?:first|originally|initially)\s+(?:reported|stated|given|published|recorded)\s+(?:as|at)\s*$', ctxt):
                orig = True
            if re.search(r'earlier filing|earlier report|first filing|initial filing', ctxt[-60:]):
                orig = True
            if not tb and re.match(r'^\W*(?:(?:quintals?(?: per acre)?|acres?|tonnes?|per (?:quintal|acre|unit|square foot|sq\.? ?ft)|square feet|sq\.? ?ft|apartments?|units?|admissions?|inpatient admissions|beds|crore|cr|lakh|million|billion)\s+)?(?:of \w+\s+)?(?:\w+\s+){0,3}?(?:in the first (?:count|report|estimate|tally|filing|release|version)|at first\b|initially\b|originally\b|in the original (?:count|report|estimate|filing|release|version)|in the provisional (?:count|estimate|report)|as (?:first|initially|originally) (?:reported|recorded|stated|given))', m['post'].lower()) and not re.search(r'\b(?:revised|corrected|restated|now)\b', m['post'].lower()[:25]):
                orig = True
            if not tb and re.search(r'(?:replac\w*|supersed\w*|in place of|instead of)\s+(?:the\s+|its\s+|an?\s+|that\s+)?(?:first[- ]reported|originally reported|first published|original|earlier|initial|provisional|previously reported)\s+(?:[\w\']+\s+){0,3}(?:of|at|figure of|number of)\s*$', m['local'], re.I):
                orig = True
            if re.search(r'^\W*(?:and )?(?:the revised|this|which) (?:figure )?replaces|^\W*replaces', m['post'][:40].lower()):
                orig = False
            if tb and re.search(r'revised|corrected', ctxt):
                orig = False
            m['orig'] = orig
            m['revised'] = bool(re.search(r'revised|corrected|restated|replac|true count|reconcil|updated', ctxt[-80:]))
            m['inherit'] = last_orig
            if orig:
                last_orig = m
