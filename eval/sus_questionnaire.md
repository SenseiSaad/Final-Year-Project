# System Usability Scale (SUS)

Give each tester the tasks below, then ask them to rate the ten statements from 1 (strongly disagree) to 5 (strongly agree).

## Tasks (user acceptance test)
1. Sign in and upload a document.
2. Ask a question about it in English, then in Roman Urdu. Open the source shown with the answer.
3. Ask for a leave application and download it.
4. Ask for a meeting tomorrow at 3pm.
5. Check in on the Attendance page.

## Statements
1. I think that I would like to use this system frequently.
2. I found the system unnecessarily complex.
3. I thought the system was easy to use.
4. I think that I would need the support of a technical person to be able to use this system.
5. I found the various functions in this system were well integrated.
6. I thought there was too much inconsistency in this system.
7. I would imagine that most people would learn to use this system very quickly.
8. I found the system very cumbersome to use.
9. I felt very confident using the system.
10. I needed to learn a lot of things before I could get going with this system.

Record one row per tester in `eval/results/sus_responses.csv` with the columns `tester,q1,q2,q3,q4,q5,q6,q7,q8,q9,q10`, then run:

    .venv/bin/python eval/sus_score.py

A score above 68 is usually read as above average usability.
