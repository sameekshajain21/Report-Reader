"""Feature extraction and prediction for the final model (v8).

The training notebook imports this file to build its features, and the inference notebook
imports the same file from the training notebook's output, so both run identical code.
"""
import numpy as np, pandas as pd
import rr_numx, rr_ctx, rr_engine, rr_agri, rr_hosp, rr_realestate, rr_corp


def corp_features(text):
    Y = rr_corp.per_year(text)
    yrs = [y for y in sorted(Y) if 'op' in Y[y]]          # years with an operating profit
    last3 = yrs[-3:]
    f = {'o1': np.nan, 'o2': np.nan, 'o3': np.nan}
    if len(last3) == 3:
        f.update(o1=Y[last3[0]]['op'], o2=Y[last3[1]]['op'], o3=Y[last3[2]]['op'])
    ops = [Y[y]['op'] for y in yrs]
    revs = [Y[y]['rev'] for y in sorted(Y) if 'rev' in Y[y]]
    f.update(op_last=ops[-1] if ops else np.nan, op_mean=np.mean(ops) if ops else np.nan,
             rev_last=revs[-1] if revs else np.nan, n_years=len(Y))
    return f


def hosp_features(text):
    return {k: v for k, v in rr_hosp.features(text)[0].items() if k != 'src'}


# Parser registry, keyed by the formula whose inputs each parser extracts.
#   extract : text -> dict of figures        req    : figures the formula needs
#   design  : figures -> design matrix G      log    : formula is fitted in log space
#   fwd/inv : target <-> fitting scale (log-space formulas only)
# Which cluster each parser serves is learned from the training targets (section 5.3).
PARSERS = {
    'F2':  dict(extract=lambda t: rr_agri.features(t)[0], req=['yld', 'price', 'cost'], log=False,
                design=lambda F: np.c_[F.yld * F.price / 1e3, -F.cost / 1e3]),
    'F7':  dict(extract=hosp_features, req=['ip', 'adm'], log=True,
                design=lambda F: np.c_[np.ones(len(F)), np.log(F.ip), -np.log(F.adm)],
                fwd=lambda y: np.log(y * 1e3), inv=lambda z: np.exp(z) / 1e3),
    'F10': dict(extract=lambda t: rr_realestate.features(t)[0], req=['total', 'booked', 'price'], log=False,
                design=lambda F: np.c_[F.total * F.price / 1e7, -F.booked * F.price / 1e7]),
    'F4':  dict(extract=corp_features, req=['o1', 'o2', 'o3'], log=False,
                design=lambda F: np.c_[F.o1, F.o2, F.o3] / 1e7),
}
EXTRACT = {k: P['extract'] for k, P in PARSERS.items()}
REQ = {k: P['req'] for k, P in PARSERS.items()}


def tol(y, tau=0.2):
    return np.maximum(0.01 * np.abs(y), tau)


def design(ty, F):
    return PARSERS[ty]['design'](F)


def predict_formula(ty, F, th):
    P = PARSERS[ty]
    z = design(ty, F).astype(float) @ th
    return P['inv'](z) if P['log'] else z


def usable(ty, F):
    ok = F[REQ[ty]].notna().all(axis=1)
    if PARSERS[ty]['log']:                       # logs need strictly positive inputs
        ok &= (F[REQ[ty]] > 0).all(axis=1)
    return ok


def plausible(p, y_train):
    # a formula value far outside the training range signals an extraction error -> use the fallback
    lo, hi = np.min(y_train), np.max(y_train)
    span = hi - lo
    lo_ok = 0.5 * lo if lo > 0 else lo - 0.25 * span     # strictly positive types stay positive
    return np.isfinite(p) & (p >= lo_ok) & (p <= hi + 0.25 * span)


def extract_features(ty, texts, index):
    '''Figures extracted by parser `ty` for each text, one row per report.'''
    F = pd.DataFrame([EXTRACT[ty](t) for t in texts], index=index).apply(pd.to_numeric, errors='coerce')
    for c in REQ[ty]:                     # a batch where no report has a figure still gets its column
        if c not in F:
            F[c] = np.nan
    return F


def predict_test(test, art):
    '''Predictions for a test DataFrame with columns id and text, from the saved artifacts.'''
    test = test.reset_index(drop=True)
    cluster = art['kmeans'].predict(art['vectorizer'].transform(test.text))
    types = pd.Series(cluster, index=test.index).map(art['cluster_parser']).fillna('unknown')
    pred = pd.Series(np.nan, index=test.index)
    for ty in REQ:
        idx = test.index[types == ty]
        if not len(idx):
            continue
        F = extract_features(ty, test.text[idx], idx)
        ok = usable(ty, F)
        pf = predict_formula(ty, F[ok], art['theta'][ty])
        good = plausible(pf, art['y_train'][ty])
        pred[F.index[ok][good]] = pf[good]
        fb = F.index[~ok].append(F.index[ok][~good])
        if len(fb):
            gb = art['fallback'][ty]
            pred[fb] = gb.predict(F.loc[fb].reindex(columns=gb.feature_names_in_))
    unk = types == 'unknown'                  # clusters that no parser explains
    if unk.any():
        Z = art['svd'].transform(art['vectorizer'].transform(test.text[unk])) if art['svd'] is not None else None
        for c in sorted(set(cluster[unk.values])):
            m = unk & (cluster == c)
            model = art['unknown_models'].get(c)
            pred[m] = model.predict(Z[(cluster[unk.values] == c)]) if model is not None else art['median_all']
    bad = ~np.isfinite(pred.astype(float))
    for ty in REQ:
        pred[bad & (types == ty)] = art['median'][ty]
    pred[~np.isfinite(pred.astype(float))] = art['median_all']
    return pd.DataFrame({'id': test.id.values, 'target': pred.astype(float).round(4).values})
