University of South Asia
Department of Computer Science
Minutes of Meeting
Final Year Project (FYP) - Student & Supervisor Meeting

| | | | |
|---|---|---|---|
| **Project ID** | FYP26F-CS__ | **Meeting No.** | 03 |
| **Project Title** | DocuTrust AI (Tentative) | **Date** | 19 Oct 2026 |
| **Supervisor** | Ma'am Iqra | **Time** | From: 11:00 AM To: 11:45 AM |
| **Venue / Mode** | [x] On-campus  [ ] Online | **Group No.** | TBD |

### Attendance

| S. No. | Name | Roll No. | Present / Absent | Signature |
|---|---|---|---|---|
| 1 | Saad Waseem | | Present | |
| 2 | M Akmal | | Present | |
| 3 | M Talha | | Present | |
| | **Supervisor:** | Ma'am Iqra | Present | |

### Agenda
1. Review findings on local LLM inference, document parsing, and RAG access control.
2. Formally select one FYP idea and establish a working title.
3. Outline the baseline system architecture.

### Progress Since Last Meeting
- Verified that Ollama (`127.0.0.1:11434`) can run lightweight chat models (`qwen2.5:0.5b`, `llama3.2:3b`) and embedding models (`nomic-embed-text`) locally without mandatory cloud APIs.
- Confirmed `pypdf` and `python-docx` handle text-layer PDFs and Word documents cleanly alongside Markdown and TXT files.

### Discussion & Decisions
- **Selected Project:** **DocuTrust AI**, a private document Q&A platform for small teams providing cited answers from internal files, role-scoped access, and a verifiable activity ledger.
- Decided on a **local-first architecture** using SQLite for persistence and Ollama for local inference by default, ensuring no internal documents leave the host machine implicitly.
- Defined baseline visibility scopes: company-wide (`everyone`), uploader-only (`owner_id`), department-scoped (`department`), and time-limited explicit shares.
- Ma'am Iqra asked the team to identify what differentiates DocuTrust AI from standard RAG wrappers, especially around hallucination control, ranking fairness, and log integrity.

### Action Items

| S. No. | Task | Assigned To | Deadline | Status |
|---|---|---|---|---|
| 1 | Design pre-ranking permission filtering and hybrid retrieval flow | Saad Waseem | 22 Oct 2026 | Pending |
| 2 | Design tamper-evident audit logging mechanism | M Akmal | 22 Oct 2026 | Pending |
| 3 | Draft initial UI/UX flow for workspace, chat, and document upload | M Talha | 22 Oct 2026 | Pending |

### Supervisor Remarks
Good selection. Now elevate the technical depth: think about why naive RAG fails when restricted documents exist, how to handle short policy updates, and how an admin can trust the activity logs.

**Next Meeting:** Date: 22 Oct 2026  Time: 11:00 AM  Venue: CS Department / On-campus

| | |
|---|---|
| **Minutes recorded by:** M Talha | **Supervisor Signature:** ______________________ |
