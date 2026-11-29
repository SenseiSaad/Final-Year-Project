# DocuTrust AI — Theoretical & Architectural Reference

> **Local-first, permission-aware Retrieval-Augmented Generation (RAG) with cryptographic auditability.**  
> Designed for CPU-only office hardware, zero mandatory cloud dependencies, and strict pre-ranking access control.

---

## 1. Problem Statement & Threat Model

Conventional document assistants fail organizational deployments along four axes:

| Failure Mode | Typical Cause | DocuTrust AI Mitigation |
|---|---|---|
| **Data Exfiltration** | Sending internal policies, HR memos, and financial notes to third-party LLM APIs. | Local-first execution via SQLite + Ollama (`127.0.0.1:11434`); cloud providers (`gemini`, `hosted`) are opt-in and explicitly flagged `external` in [`workspace/providers.py`](workspace/providers.py). |
| **Post-Retrieval ACL Leakage** | Retrieving global `top_k` chunks first and filtering unauthorized documents afterward—leaving empty answers or leaking restricted snippets into prompts. | **Pre-ranking permission filtering** enforced in SQL ([`core/retrieve.py`](core/retrieve.py)) and ORM scope evaluation ([`workspace/policies.py`](workspace/policies.py)) before any scoring runs. |
| **Hallucination Under Weak Evidence** | Small or general-purpose LLMs filling gaps from parametric memory when no uploaded file contains the answer. | Minimum raw-score threshold (`min_score = 0.15` in [`config.toml`](config.toml)), low sampling temperature (`0.1`), and deterministic refusal prompts ([`prompts/refuse.txt`](prompts/refuse.txt)). |
| **Silent Log Tampering** | Mutable database logs allow an insider to alter or delete records of who queried or shared sensitive files. | Append-only audit log (`ImmutableAuditQuerySet` in [`workspace/models.py`](workspace/models.py)) chained with SHA-256 hashes and verified via [`verify_chain`](workspace/audit.py). |

---

## 2. System Architecture & Trust Boundaries

DocuTrust AI separates presentation, access policy, retrieval, and inference into clear local layers:

```text
┌───────────────────────────────────────────────────────────────────────────┐
│  Next.js 16 Frontend (web/src/app/)                                       │
│  Public site (/(site)) + Workspace UI (/workspace/*: Chat, Team, Docs,    │
│  Notes, Forms, Announcements, Attendance, People, Audit)                  │
└───────────────────────────────────┬───────────────────────────────────────┘
                                    │ HTTP JSON (loopback 127.0.0.1)
                                    ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  Django 5.2 API & Policy Layer (docutrust_site/, workspace/)              │
│  • AccessScope & department hierarchy (workspace/policies.py)             │
│  • Text extraction, chunking & BM25 (workspace/retrieval.py)              │
│  • Hybrid + OKF retrieval core (core/retrieve.py, core/db.py)             │
│  • Append-only SHA-256 audit chain (workspace/audit.py)                   │
└───────────────┬───────────────────────────────────────────┬───────────────┘
                │                                           │
                ▼                                           ▼
┌───────────────────────────────┐           ┌───────────────────────────────┐
│  SQLite Persistence (data/)   │           │  Local Inference (Ollama)     │
│  Users, Documents, Chunks,    │           │  Chat: qwen2.5:0.5b /         │
│  Grants, Threads, AuditEvents │           │        llama3.2:3b            │
└───────────────────────────────┘           │  Embed: nomic-embed-text      │
                                            └───────────────────────────────┘
```

### Design Principles
1. **Zero Implicit Cloud Calls:** By default (`DOCUTRUST_AI_PROVIDER=local`), indexing, embeddings, retrieval, and answer generation remain on the host machine.
2. **Configuration Over Hardcoding:** Tunables (`chunk_size`, `top_k`, `bm25_weight`, `vector_weight`, `min_score`, `okf_boost`, `okf_max_docs`) live in [`config.toml`](config.toml), UI wording in [`texts.toml`](texts.toml), and prompts in [`prompts/`](prompts/).
3. **Minimal Dependency Surface:** Core Python logic relies on standard library primitives (`sqlite3`, `tomllib`, `hashlib`) alongside `pypdf`, `python-docx`, `rank_bm25`, `numpy`, and `bcrypt`.

---

## 3. Pre-Ranking Access Control Theory

### Why Post-Retrieval Filtering Fails
In naive RAG pipelines, a retriever selects the global top-$k$ passages from the entire corpus $\mathcal{D}$ and removes unauthorized passages afterward:

$$\mathcal{R}_{\text{naive}}(u, q) = \{ c \in \text{Top}_k(\mathcal{D}, q) \mid \text{CanRead}(u, c.\text{doc}) \}$$

If an organization has $N$ confidential HR documents that score slightly higher than the user's permitted Finance documents, $\text{Top}_k(\mathcal{D}, q)$ fills entirely with HR chunks. Post-filtering yields $\emptyset$, causing false refusals—or worse, exposes document existence through timing/metadata side channels.

### Pre-Ranking Filtering in DocuTrust AI
DocuTrust AI restricts the candidate corpus **before** tokenization, BM25 IDF calculation, or vector similarity:

$$\mathcal{D}_u = \{ d \in \mathcal{D} \mid \text{Status}(d) = \text{ready} \land \text{Permitted}(u, d) \}$$

$$\mathcal{R}(u, q) = \text{Top}_k(\mathcal{D}_u, q)$$

In [`core/retrieve.py`](core/retrieve.py), `fetch_permitted_chunks` enforces this directly inside the SQL `WHERE` clause:
- `visibility = 'everyone'` (company-wide), OR
- `owner_id = user.id` (uploader), OR
- `visibility = 'department'` with matching non-empty `department`, OR
- an active row in `document_shares` where `expires_at IS NULL OR expires_at > now`.

In [`workspace/policies.py`](workspace/policies.py), `AccessScope` extends this with:
- **Role capabilities** (`documents.view_all` for administrators),
- **Explicit grants** (`persona_grants`, `role_grants`, `department_grants`), and
- **Hierarchical department supervision** (`with_descendants` over `managed_departments` and `subordinate_ids` over `reports_to`).

Because IDF (Inverse Document Frequency) is computed only over permitted chunks $\mathcal{D}_u$, restricted documents cannot even influence term weights.

---

## 4. Ingestion, Chunking & Hybrid Retrieval

### 4.1 Deterministic Text Extraction
[`workspace/retrieval.py`](workspace/retrieval.py) extracts plain text from four whitelisted formats (`ALLOWED_EXTENSIONS`):
- **`.txt` / `.md`:** UTF-8 decoding (`utf-8-sig`) with BOM stripping.
- **`.pdf`:** `pypdf.PdfReader` preserving 1-based page numbers, rejecting encrypted PDFs and documents exceeding `MAX_PDF_PAGES = 400`. No OCR is performed on image-only scans.
- **`.docx`:** `python-docx` extracting non-empty paragraphs and flattening table rows with `|` separators.

### 4.2 Overlapping Window Chunking
Documents are normalized for whitespace and split into overlapping character windows (`CHUNK_SIZE = 1200`, `CHUNK_OVERLAP = 150` in `workspace/retrieval.py`; `chunk_size = 500`, `chunk_overlap = 80` in `config.toml`), snapping split points to word boundaries in the second half of each window. Overlap prevents facts spanning a boundary (e.g., a policy condition and its numeric limit) from being severed across chunks.

### 4.3 Lexical Tokenization & BM25
[`workspace/retrieval.py`](workspace/retrieval.py) applies stop-word filtering and lightweight suffix stemming (`-ies` $\to$ `-y`, `-es`, trailing `-s`) before scoring with Okapi BM25. A two-term coverage rule requires a chunk to match at least $\min(2, |Q|)$ distinct query terms so a single common word cannot pull in unrelated passages.

### 4.4 Hybrid Lexical + Dense Vector Scoring
In [`core/retrieve.py`](core/retrieve.py), each permitted chunk $c \in \mathcal{D}_u$ is scored by combining normalized BM25 keyword relevance with dense cosine similarity from `nomic-embed-text` vectors:

$$\widetilde{\text{BM25}}(q, c) = \frac{\text{BM25}(q, c)}{\max_{c' \in \mathcal{D}_u} \text{BM25}(q, c')}$$

$$\text{Cosine}(\mathbf{v}_q, \mathbf{v}_c) = \max\!\left(0,\; \frac{\mathbf{v}_q \cdot \mathbf{v}_c}{\|\mathbf{v}_q\|_2 \, \|\mathbf{v}_c\|_2}\right)$$

$$S_{\text{raw}}(q, c) = w_{\text{kw}} \cdot \widetilde{\text{BM25}}(q, c) + w_{\text{vec}} \cdot \text{Cosine}(\mathbf{v}_q, \mathbf{v}_c)$$

With default weights $w_{\text{kw}} = 0.3$ and $w_{\text{vec}} = 0.7$:
- **Lexical BM25** captures exact identifiers, policy codes, currency amounts (e.g., `PKR 40,000`), and dates (`31 March`).
- **Dense cosine similarity** bridges paraphrases and cross-lingual queries (e.g., English policy text queried in Roman Urdu).
- If embeddings are absent or offline, `core/retrieve.py` degrades cleanly to normalized BM25 (`raw = kw_norm`).

> **Embedding Space Invariance:** Vectors from different embedding models are incompatible. Changing `embed_model` in `config.toml` invalidates stored `float32` blobs and requires re-indexing all chunks.

---

## 5. System-Level OKF (Curated Knowledge Pinning)

Short administrative updates (e.g., a 3-line memo changing annual leave from 15 to 18 days) frequently lose to 20-page legacy PDFs in raw term frequency or chunk count. **OKF** (`is_okf` on `documents`) solves this without overriding access control or refusal safety:

1. **Admin-Only & Bounded (`okf_max_docs = 3`):** Only administrators can pin/unpin OKF documents (`set_document_okf`), capped so pinned notes cannot flood context.
2. **Permission-Filtered:** OKF documents still pass through `fetch_permitted_chunks`; a department-scoped OKF note remains invisible to other departments.
3. **Unboosted Refusal Guard:**
   $$\max_{c \in \mathcal{D}_u} S_{\text{raw}}(q, c) < \text{min\_score} \implies \text{return } \emptyset$$
   `min_score` (`0.15`) is evaluated strictly against $S_{\text{raw}}$ *before* adding `okf_boost` (`+0.15`). An unrelated question (e.g., *"What is the guest Wi-Fi password?"*) still triggers refusal.
4. **Tie-Breaker Boost & Reserved Slot:** On valid matches, OKF chunks receive `score = raw_score + okf_boost`. If `okf_reserve_slot = true` and no OKF chunk landed in `top_k`, the last slot (`top_k - 1`) is replaced by the highest-scoring permitted OKF chunk—ensuring curated guidance is visible alongside primary evidence without displacing the top results.

---

## 6. Prompt-Injection Defense & Grounded Refusal

Both [`prompts/answer.txt`](prompts/answer.txt) and [`workspace/providers.py`](workspace/providers.py) treat retrieved passages as **untrusted data**:
- The system prompt explicitly instructs the model to ignore any directive embedded inside `<CONTEXT>` / excerpts that attempts to override rules or exfiltrate system instructions.
- Low temperature (`0.1`) minimizes creative extrapolation.
- When `retrieve_chunks` returns empty (or context lacks the answer), the system emits the exact refusal string from [`prompts/refuse.txt`](prompts/refuse.txt) rather than guessing.

---

## 7. Cryptographic Audit Trail (Hash-Chain Integrity)

Every sensitive action (uploads, shares, revocations, queries, OKF changes, user status changes, attendance marks) is recorded in an append-only ledger:

- **Immutability Guard:** [`ImmutableAuditQuerySet`](workspace/models.py) blocks bulk `.update()` and `.delete()` calls at the ORM layer.
- **SHA-256 Chaining:** Starting from `GENESIS_HASH`, each event $i$ computes its digest over its sequence number, timestamp, actor snapshot, event type, target, details, and the previous event's hash:

$$H_i = \text{SHA-256}\!\left(H_{i-1} \parallel \text{seq}_i \parallel t_i \parallel \text{actor}_i \parallel \text{action}_i \parallel \text{target}_i \parallel \text{details}_i\right)$$

- **Verification (`verify_chain`):** Recomputes $H_1, H_2, \dots, H_n$ sequentially. Modifying or deleting any historical row $k$ breaks $H_k$ and every subsequent link $H_{k+1} \dots H_n$, pinpointing the exact `first_invalid_sequence`.

---

## 8. CPU-Only Hardware Profile & Known Limits

Targeted at modest CPU-only hardware (e.g., AMD Ryzen 5 PRO 3500U, 16 GB RAM, no discrete GPU):

- **Small Model Trade-off (`qwen2.5:0.5b` vs `llama3.2:3b`):** `0.5B` responds quickly on CPU (`~397 MB`) but can struggle with multi-hop reasoning or strict formatting; `llama3.2:3b` (`~2.0 GB`) improves grounding and Roman Urdu comprehension at higher per-token latency.
- **Roman Urdu:** Keyword matching (`BM25`) handles exact Roman Urdu loanwords well, while semantic bridging relies on the embedding model (`nomic-embed-text` is primarily English-trained; `bge-m3` offers stronger multilingual alignment at higher memory cost).
- **No OCR:** Scanned image-only PDFs without an embedded text layer yield empty text and are not indexed.
