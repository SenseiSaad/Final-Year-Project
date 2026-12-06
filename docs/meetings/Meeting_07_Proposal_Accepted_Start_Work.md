University of South Asia
Department of Computer Science
Minutes of Meeting
Final Year Project (FYP) - Student & Supervisor Meeting

| | | | |
|---|---|---|---|
| **Project ID** | FYP26F-CS__ | **Meeting No.** | 07 |
| **Project Title** | DocuTrust AI | **Date** | 02 Nov 2026 |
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
1. Re-evaluate the revised DocuTrust AI FYP Proposal.
2. Confirm proposal acceptance and kick off Capstone 1 development.

### Progress Since Last Meeting
- Reformatted the entire proposal to match the Department of Computer Science template (consistent typography, numbered headings/diagrams, Table of Contents, and proper citations).
- Rewrote the Problem Statement around the four threat-model failures and added measurable goals with explicit Capstone 1 and Capstone 2 milestones.

### Discussion & Decisions
- **Proposal Status: Accepted.** Ma'am Iqra reviewed the revised proposal and formally accepted it for Capstone 1 & Capstone 2.
- **Development Kickoff:** The team officially began implementation for Capstone 1:
  - Initialized repository structure, Python 3.11+ virtual environment, `config.toml`, `texts.toml`, and prompt templates (`prompts/answer.txt`, `prompts/refuse.txt`).
  - Started implementing the SQLite persistence layer (`core/db.py`), pre-ranking hybrid retrieval engine (`core/retrieve.py`), and the initial Streamlit prototype (`app.py` and `pages/`).
  - Prepared synthetic company policy documents (e.g., information security, leave policy, remote work, and warehouse safety) so no real employee or customer data is used during development and testing.

### Action Items

| S. No. | Task | Assigned To | Deadline | Status |
|---|---|---|---|---|
| 1 | Build `core/db.py`, `core/retrieve.py`, and Ollama integration | Saad Waseem | 09 Nov 2026 | In Progress |
| 2 | Implement visibility scopes, share expiry, and audit logging | M Akmal | 09 Nov 2026 | In Progress |
| 3 | Build Streamlit prototype (`app.py`, `pages/`) and synthetic test docs | M Talha | 09 Nov 2026 | In Progress |

### Supervisor Remarks
Much better. The formatting is clean, the problem statement is focused, and the goals are clear and measurable. Proposal is accepted. Begin implementation and demonstrate the working retrieval prototype in upcoming reviews.

**Next Meeting:** Date: 09 Nov 2026  Time: 11:00 AM  Venue: CS Department / On-campus

| | |
|---|---|
| **Minutes recorded by:** Saad Waseem | **Supervisor Signature:** ______________________ |
