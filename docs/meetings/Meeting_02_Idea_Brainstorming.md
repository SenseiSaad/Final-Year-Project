University of South Asia
Department of Computer Science
Minutes of Meeting
Final Year Project (FYP) - Student & Supervisor Meeting

| | | | |
|---|---|---|---|
| **Project ID** | FYP26F-CS__ | **Meeting No.** | 02 |
| **Project Title** | TBD (Project Idea Brainstorming) | **Date** | 15 Oct 2026 |
| **Supervisor** | Ma'am Iqra | **Time** | From: 11:00 AM To: 11:50 AM |
| **Venue / Mode** | [x] On-campus  [ ] Online | **Group No.** | TBD |

### Attendance

| S. No. | Name | Roll No. | Present / Absent | Signature |
|---|---|---|---|---|
| 1 | Saad Waseem | | Present | |
| 2 | M Akmal | | Present | |
| 3 | M Talha | | Present | |
| | **Supervisor:** | Ma'am Iqra | Present | |

### Agenda
1. Present brainstormed FYP ideas to Ma'am Iqra.
2. Evaluate technical feasibility, novelty, and security/privacy implications of each idea.
3. Shortlist the most promising direction for further exploration.

### Progress Since Last Meeting
- All three team members prepared candidate FYP concepts and reviewed existing solutions.

### Discussion & Decisions
- The team presented three candidate ideas:
  1. **Automated Campus Timetable & Attendance System:** Useful, but Ma'am Iqra noted it is mostly standard CRUD scheduling and lacks sufficient research or algorithmic depth.
  2. **Cloud-Based PDF Q&A Chatbot:** Straightforward to build using public LLM APIs, but sends sensitive internal files to third-party servers and ignores user permissions.
  3. **Private Enterprise Document Q&A for Small Teams:** A local-first Retrieval-Augmented Generation (RAG) assistant that answers questions with citations from internal files while enforcing role-based access control and keeping an audit trail.
- Ma'am Iqra highlighted that Idea 3 addresses real organizational pain points around data exfiltration and unauthorized document access, making it strong for both Capstone 1 and Capstone 2.
- Decided to drop Ideas 1 and 2 and investigate the technical requirements for Idea 3 before finalizing the selection.

### Action Items

| S. No. | Task | Assigned To | Deadline | Status |
|---|---|---|---|---|
| 1 | Research local LLM execution (Ollama) on CPU-only hardware | Saad Waseem | 19 Oct 2026 | Pending |
| 2 | Investigate role-based access control (RBAC) in RAG pipelines | M Akmal | 19 Oct 2026 | Pending |
| 3 | Check document parsing libraries for PDF, DOCX, MD, and TXT | M Talha | 19 Oct 2026 | Pending |

### Supervisor Remarks
The private document Q&A concept has strong potential if you solve the access-control and privacy gaps properly. Investigate how permissions can be enforced before retrieval rather than as an afterthought.

**Next Meeting:** Date: 19 Oct 2026  Time: 11:00 AM  Venue: CS Department / On-campus

| | |
|---|---|
| **Minutes recorded by:** M Akmal | **Supervisor Signature:** ______________________ |
