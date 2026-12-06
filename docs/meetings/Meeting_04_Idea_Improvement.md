University of South Asia
Department of Computer Science
Minutes of Meeting
Final Year Project (FYP) - Student & Supervisor Meeting

| | | | |
|---|---|---|---|
| **Project ID** | FYP26F-CS__ | **Meeting No.** | 04 |
| **Project Title** | DocuTrust AI | **Date** | 22 Oct 2026 |
| **Supervisor** | Ma'am Iqra | **Time** | From: 11:00 AM To: 12:00 PM |
| **Venue / Mode** | [x] On-campus  [ ] Online | **Group No.** | TBD |

### Attendance

| S. No. | Name | Roll No. | Present / Absent | Signature |
|---|---|---|---|---|
| 1 | Saad Waseem | | Present | |
| 2 | M Akmal | | Present | |
| 3 | M Talha | | Present | |
| | **Supervisor:** | Ma'am Iqra | Present | |

### Agenda
1. Present technical improvements to the DocuTrust AI design.
2. Review pre-ranking access control, hybrid scoring, curated knowledge pinning, and auditability.
3. Prepare the project for formal FYP topic approval.

### Progress Since Last Meeting
- Analyzed failure modes of naive RAG pipelines (data exfiltration, post-retrieval ACL leakage, hallucinations under weak evidence, and mutable audit logs).

### Discussion & Decisions
- **Pre-Ranking Permission Filtering:** Permissions will be enforced directly inside the SQL `WHERE` clause before tokenization, BM25 IDF calculation, or vector similarity runs, so unauthorized documents never influence term weights or leak metadata.
- **Hybrid Lexical + Dense Vector Retrieval:** Combined normalized Okapi BM25 (`bm25_weight = 0.3`) for exact policy codes, dates, and currency amounts with dense cosine similarity (`vector_weight = 0.7`, `nomic-embed-text`) for paraphrases, with automatic fallback to BM25 if embeddings are unavailable.
- **Hallucination & Prompt-Injection Defense:** Added a strict `min_score` (`0.15`) refusal threshold, low sampling temperature (`0.1`), deterministic refusal messaging (`prompts/refuse.txt`), and explicit prompt-injection guards treating retrieved excerpts as untrusted data.
- **System-Level OKF (Curated Knowledge Pinning):** Added admin-only pinning (`okf_max_docs = 3`, `okf_boost = 0.15`) evaluated after the unboosted refusal check so short policy memos are not buried by long legacy PDFs.
- **Cryptographic Audit Trail:** Designed an append-only audit log chained with SHA-256 hashes over sequence number, timestamp, actor, action, target, details, and previous hash, plus a `verify_chain` check.
- **Opt-In Cloud Providers:** Added optional Gemini and OpenAI-compatible Hosted provider adapters with explicit UI confirmation before any data leaves the server.

### Action Items

| S. No. | Task | Assigned To | Deadline | Status |
|---|---|---|---|---|
| 1 | Consolidate architecture and configuration plan (`config.toml`) | Saad Waseem | 26 Oct 2026 | Pending |
| 2 | Finalize department hierarchy and grant policy specifications | M Akmal | 26 Oct 2026 | Pending |
| 3 | Prepare Capstone 1 vs. Capstone 2 feature split for approval | M Talha | 26 Oct 2026 | Pending |

### Supervisor Remarks
These improvements give the project solid engineering and security depth. The pre-ranking filtering and hash-chained audit log directly address real enterprise concerns. Bring the finalized scope next meeting for formal approval.

**Next Meeting:** Date: 26 Oct 2026  Time: 11:00 AM  Venue: CS Department / On-campus

| | |
|---|---|
| **Minutes recorded by:** Saad Waseem | **Supervisor Signature:** ______________________ |
