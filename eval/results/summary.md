# Evaluation results

Synthetic data; see eval/README.md for how to read these.

| Evaluation | Result | Target |
|---|---|---|
| retrieval | keyword (BM25 only): top-3 92.6%, MRR 0.926 (en 100.0%, ru 85.2%); hybrid not run: set DOCUTRUST_EMBED_MODEL_EVAL (for example nomic-embed-text or bge-m3) and make Ollama reachable | Top-3 retrieval precision >= 85% |
| intent | accuracy 100.0%, no false action on normal questions 100.0% | Intent accuracy >= 88%, normal questions with no false action >= 95% |
| moderation | precision 100.0%, recall 100.0% | Labelled moderation set (no target stated) |
| attendance | 100.0% of 72 person-months correct | Strike rule applied correctly (RQ3) |
| isolation | 0 breaches in 45 attempts (0.0%) | Tenant isolation breach rate 0% |
