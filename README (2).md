# Report Reader

**Formula discovery and information extraction from unstructured business reports — public leaderboard score: 1.000**

---

## What this project does

Business reports — farm cooperative accounts, hospital financials, real estate disclosures, company results — each encode a numeric target through a hidden formula. This project reverse-engineers those formulas entirely from raw text, with no labelled formula types and no manual rules for which formula applies to which report.

Given an unseen report, the model:
1. identifies the report's domain by clustering (no labels)
2. reads the relevant figures from the text using domain-specific NLP
3. applies the learned formula with fitted constants to produce the prediction

The result is **fully interpretable**: every prediction traces back to a specific figure extracted from a specific sentence, through a specific formula. No black-box scoring.

---

## Why it's technically interesting

Most competition solutions for structured prediction throw a gradient boosting or transformer model at the problem. This project takes the opposite approach — it asks *why* a target has a certain value, rather than *what* it correlates with.

- **Unsupervised formula discovery.** Report types are discovered by k-means on TF-IDF embeddings (k chosen by silhouette score), then each cluster is matched to a candidate formula by optimising how many training targets it reproduces — Hungarian matching over (cluster, formula) pairs. No type labels are ever used.
- **Symbolic regression meets robust statistics.** For each formula, the unknown constants θ are estimated using RANSAC (robust to the ~1–2% multiplicative noise in training labels), followed by a least-squares refit on relative errors. A likelihood-ratio test confirms the constants are two-decimal values.
- **Precision NLP without a language model.** Rule-based parsers handle Indian number formats (lakh, crore, million, billion), numbers written in words, multi-column tables, revised vs. superseded figures, relative year references ("previous year", "FY23"), and distractor entities (rival companies, neighbouring cooperatives, other projects in the same report). Every extraction decision is auditable.
- **Principled fallback.** When a figure cannot be extracted or the formula result is implausible, a gradient-boosting regressor trained on the partial feature vector gives a fallback — with zero test reports falling back in the final model.

---

## Results

| Metric | Value |
|---|---|
| Public leaderboard score | **1.000** |
| Training reports reproduced within tolerance | 1,195 / 1,195 |
| Test reports sent to the fallback model | 0 |
| Inference time (1,194 reports) | ~3 seconds |

The score measures the fraction of predictions within max(1% · |y|, τ) of the true value. A score of 1.000 means every public test prediction is within that band.

---

## The four formula families discovered

| Domain | Formula structure | Inputs extracted |
|---|---|---|
| Farm cooperatives | (θ₁ · yield · price − θ₂ · cost) / 10³ | Yield (q/acre), realised price (Rs/q), production cost (Rs/acre) |
| Hospitals | θ₀ · revenue^θ₁ / (10³ · admissions^θ₂) | Inpatient revenue (Rs), annual admissions |
| Real estate | (θ₁ · total − θ₂ · booked) · price / 10⁷ | Total and booked apartments, current price (Rs/sq ft) |
| Company results | Σ θᵢ · (operating profit of year i) / 10⁷ | Operating profit for three consecutive years |

---

## Stack

`Python` · `scikit-learn` · `pandas` · `numpy` · `joblib`

No deep learning frameworks. No pre-trained models.

---

## Repository structure

```
├── report_reader_final.ipynb      # End-to-end: clustering, extraction, fitting, evaluation
├── report_reader_inference.ipynb  # Loads saved artifacts, predicts 1,194 reports in ~3 s
│
├── rr_numx.py                     # Number and unit parsing (Indian formats, words, tables)
├── rr_ctx.py                      # Contextual disambiguation (entities, years, revisions)
├── rr_engine.py                   # Fitting and prediction engine (RANSAC, refit, fallback)
├── rr_agri.py                     # Farm cooperative extractor
├── rr_hosp.py                     # Hospital extractor
├── rr_realestate.py               # Real estate extractor
├── rr_corp.py                     # Company results extractor
└── rr_infer.py                    # Shared feature extraction and prediction (train + inference)
```

---

## How to run

### Training
```bash
# In a Kaggle notebook with the competition data attached
# File → Import Notebook → report_reader_final.ipynb
# Save Version → Save & Run All (Commit)
# Output: artifacts/ + submission CSVs
```

### Inference
```bash
# In a second Kaggle notebook
# File → Import Notebook → report_reader_inference.ipynb
# Add Input → attach the training notebook's output
# Save Version → Save & Run All (Commit)
# Output: submission.csv
```

The inference notebook imports `rr_infer.py` from the training notebook's saved output — the feature extraction code is identical at training and inference time.

### Local
```python
import joblib
from rr_infer import predict_test

art = joblib.load('artifacts/artifacts.pkl')
predictions = predict_test(test_df[['id', 'text']], art)
```

---

## My contribution

I built the core pipeline: the baseline model (clustering, formula identification, initial parsers), the fitting engine (RANSAC + relative-error refit), the final training notebook that ties all three model versions together with cross-validation and error analysis, and the standalone inference notebook with the artifact save-and-reload system that ensures training and inference use identical code. I also led the extraction audit that brought the score from 0.994 to 1.000 — identifying and fixing the four rare phrasings that the parsers had not seen.
