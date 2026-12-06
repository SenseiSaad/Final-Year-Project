# Evaluation results

Synthetic data; see eval/README.md for how to read these.

| Evaluation | Result | Target |
|---|---|---|
| retrieval | keyword (BM25 only): top-3 92.6%, MRR 0.926 (en 100.0%, ru 85.2%); hybrid 70/30 with gemini:: top-3 100.0%, MRR 1.0 (en 100.0%, ru 100.0%) | Top-3 retrieval precision >= 85% |
| intent | accuracy 100.0%, no false action on normal questions 100.0% | Intent accuracy >= 88%, normal questions with no false action >= 95% |
| moderation | precision 100.0%, recall 100.0% | Labelled moderation set (no target stated) |
| attendance | 100.0% of 72 person-months correct | Strike rule applied correctly (RQ3) |
| isolation | 0 breaches in 45 attempts (0.0%) | Tenant isolation breach rate 0% |
| models | local: 0.37 s to first token; gemini: 1.82 s to first token; hosted: not run: Set DOCUTRUST_HOSTED_BASE_URL, DOCUTRUST_HOSTED_API_KEY and DOCUTRUST_HOSTED_MODEL on the Django server. | Local versus hosted comparison (RQ5) |
