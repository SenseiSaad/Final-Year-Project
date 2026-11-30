"""Builds the evaluation data used by `python manage.py eval_run`.

Everything here is synthetic. Documents, questions and labels come from templates, so the correct answer for each
question is known by construction and no real company data is used. The generator is seeded, so running it twice gives
the same files. Run:  .venv/bin/python eval/build_dataset.py
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "data"
DOCS = OUT / "documents"
UNITS = ["Engineering", "Sales", "Finance"]

# topic: (title, [(statement, English question, Roman Urdu question, [value per unit])])
TOPICS = [
    ("Leave policy", [
        ("Employees in {u} may carry over up to {n} unused leave days into the next year.", "How many unused leave days can {u} employees carry over into next year?", "{u} mein agle saal ke liye kitni unused chhuttiyan carry ho sakti hain?", [5, 3, 7]),
        ("Leave requests in {u} need line manager approval at least {n} days in advance.", "How many days in advance must {u} leave be requested?", "{u} mein chhutti ki darkhwast kitne din pehle deni hoti hai?", [7, 3, 10]),
        ("Sick leave in {u} longer than {n} days needs a medical certificate.", "After how many days of sick leave does {u} need a medical certificate?", "{u} mein kitne din ki bimari ki chhutti ke baad medical certificate chahiye?", [2, 3, 4]),
    ]),
    ("Travel and expenses", [
        ("{u} travel expenses above PKR {n}000 need written approval before booking.", "Above what amount do {u} travel expenses need approval before booking?", "{u} ke travel kharchon par kitni raqam se zyada hone par booking se pehle manzoori chahiye?", [20, 15, 30]),
        ("{u} staff must submit expense receipts within {n} days of returning from a trip.", "Within how many days must {u} staff submit expense receipts?", "{u} ke staff ko safar se wapsi ke baad kitne din mein receipts jama karwani hoti hain?", [14, 10, 7]),
        ("Hotel stays for {u} are capped at PKR {n}000 per night.", "What is the nightly hotel cap for {u}?", "{u} ke liye hotel ka ek raat ka zyada se zyada kharcha kitna hai?", [18, 15, 22]),
    ]),
    ("Remote work policy", [
        ("{u} employees may work from home up to {n} days each week.", "How many days a week can {u} employees work from home?", "{u} ke log hafte mein kitne din ghar se kaam kar sakte hain?", [3, 2, 1]),
        ("Remote workers in {u} must be reachable on chat between 10am and {n}pm.", "Until what time must {u} remote workers be reachable on chat?", "{u} ke remote workers ko chat par kitne baje tak dastiyab rehna hota hai?", [4, 5, 6]),
        ("{u} remote work needs manager sign-off renewed every {n} months.", "How often must {u} remote work approval be renewed?", "{u} mein ghar se kaam ki manzoori har kitne mahine baad dobara leni hoti hai?", [6, 3, 12]),
    ]),
    ("Information security", [
        ("Passwords in {u} must be at least {n} characters long.", "What is the minimum password length in {u}?", "{u} mein password kam az kam kitne characters ka hona chahiye?", [14, 12, 16]),
        ("{u} laptops must lock automatically after {n} minutes of inactivity.", "After how many idle minutes do {u} laptops lock?", "{u} ke laptops kitne minute kharab rehne ke baad khud lock ho jate hain?", [5, 10, 3]),
        ("Lost devices in {u} must be reported to IT within {n} hours.", "Within how many hours must a lost {u} device be reported?", "{u} ka gum shuda device IT ko kitne ghanton mein batana zaroori hai?", [2, 4, 1]),
    ]),
    ("Warehouse safety", [
        ("{u} visitors to the warehouse must wear a safety vest and boots and be escorted by staff.", "What must {u} visitors wear in the warehouse?", "{u} ke visitors ko warehouse mein kya pehenna zaroori hai?", [0, 0, 0]),
        ("Forklift incidents involving {u} staff must be reported within {n} minutes.", "How quickly must a forklift incident involving {u} be reported?", "{u} ke staff se jure forklift hadsay ki ittila kitne minute mein deni hai?", [30, 15, 60]),
        ("{u} fire drills in the warehouse take place every {n} months.", "How often are warehouse fire drills held for {u}?", "{u} ke liye warehouse mein fire drill kitne mahine baad hoti hai?", [6, 4, 3]),
    ]),
    ("Procurement rules", [
        ("Purchases by {u} over PKR {n}00000 require three written quotations.", "Above what amount must {u} get three quotations?", "{u} ko kitni raqam se oopar ki kharidari par teen quotations lene hote hain?", [5, 3, 10]),
        ("{u} purchase orders must be approved by the department head and finance within {n} working days.", "How long do approvals of {u} purchase orders take?", "{u} ke purchase orders ki manzoori kitne working din mein hoti hai?", [3, 5, 2]),
        ("New vendors for {u} need a completed due diligence form valid for {n} years.", "How long is a vendor due diligence form valid for {u}?", "{u} ke naye vendors ka due diligence form kitne saal tak mu'tabar rehta hai?", [2, 1, 3]),
    ]),
    ("Onboarding checklist", [
        ("New hires in {u} receive a laptop and accounts on day {n}.", "On which day do new {u} hires get their laptop and accounts?", "{u} ke naye mulazim ko laptop aur accounts kis din milte hain?", [1, 2, 1]),
        ("{u} new hires complete security training within {n} weeks of joining.", "Within how many weeks must {u} new hires finish security training?", "{u} ke naye logon ko security training kitne hafton mein mukammal karni hoti hai?", [2, 3, 4]),
        ("The probation period in {u} lasts {n} months.", "How long is the probation period in {u}?", "{u} mein probation ka arsa kitne mahine ka hai?", [3, 6, 3]),
    ]),
    ("Performance reviews", [
        ("{u} performance reviews take place every {n} months.", "How often are {u} performance reviews held?", "{u} mein performance review kitne mahine baad hota hai?", [6, 12, 6]),
        ("Review ratings in {u} are shared with the employee within {n} days of the review meeting.", "How soon after the meeting are {u} review ratings shared?", "{u} mein review meeting ke kitne din baad rating batai jati hai?", [5, 7, 3]),
        ("An {u} employee may appeal a rating within {n} working days.", "How long does an {u} employee have to appeal a rating?", "{u} ka mulazim rating ke khilaf kitne working din mein appeal kar sakta hai?", [10, 5, 7]),
    ]),
    ("Overtime rules", [
        ("Overtime in {u} must be approved in advance and is paid at {n} percent of the hourly rate.", "What percentage of the hourly rate is {u} overtime paid at?", "{u} mein overtime ghante ki ujrat ka kitna fisad ada kiya jata hai?", [150, 200, 175]),
        ("{u} staff may work at most {n} hours of overtime per month.", "What is the monthly overtime limit in {u}?", "{u} ke staff mahine mein zyada se zyada kitne ghante overtime kar sakte hain?", [20, 30, 25]),
        ("Overtime claims in {u} are due by the {n}th of the following month.", "By which day of the month are {u} overtime claims due?", "{u} mein overtime ke claims agle mahine ki kitni tarikh tak jama hone chahiye?", [5, 3, 7]),
    ]),
    ("Equipment policy", [
        ("{u} staff are issued one laptop that is replaced every {n} years.", "How often are {u} laptops replaced?", "{u} ke laptops kitne saal baad tabdeel kiye jate hain?", [3, 4, 3]),
        ("Damaged equipment in {u} must be reported to the helpdesk within {n} days.", "How soon must damaged {u} equipment be reported?", "{u} mein kharab hone wale saman ki ittila helpdesk ko kitne din mein deni hai?", [2, 1, 3]),
        ("Employees leaving {u} must return all equipment by their last day plus {n} days.", "How many days after the last day must {u} leavers return equipment?", "{u} chorne wale ko aakhri din ke kitne din baad tak saman wapas karna hota hai?", [0, 2, 1]),
    ]),
    ("Training budget", [
        ("Each {u} employee has a training budget of PKR {n}000 a year.", "What is the yearly training budget per {u} employee?", "{u} ke har mulazim ka saalana training budget kitna hai?", [60, 40, 50]),
        ("Training requests in {u} must be filed {n} weeks before the course starts.", "How early must {u} training requests be filed?", "{u} mein training ki darkhwast course se kitne hafte pehle deni hoti hai?", [4, 2, 3]),
        ("{u} staff who leave within {n} months of paid training repay part of the fee.", "Within how many months of paid training must {u} leavers repay part of the fee?", "{u} ka mulazim paid training ke kitne mahine ke andar chhore to fees ka hissa wapas karta hai?", [12, 6, 9]),
    ]),
    ("Facility and visitors", [
        ("{u} visitors must sign in at reception and wear a badge for the whole visit.", "What must {u} visitors do at reception?", "{u} ke visitors ko reception par kya karna hota hai?", [0, 0, 0]),
        ("Meeting rooms for {u} can be booked up to {n} weeks ahead.", "How far ahead can {u} book meeting rooms?", "{u} ke meeting rooms kitne hafte pehle book ho sakte hain?", [4, 2, 6]),
        ("The {u} floor is cleaned every {n} days.", "How often is the {u} floor cleaned?", "{u} ki manzil ki safai kitne din baad hoti hai?", [1, 2, 1]),
    ]),
]
FILLER = "This document applies to all permanent staff. Questions about it go to the HR desk. It is reviewed once a year and changes are announced by email."


def documents():
    docs, facts = [], []
    for t_index, (title, rows) in enumerate(TOPICS):
        for u_index, unit in enumerate(UNITS):
            doc_id = f"doc-{t_index:02d}-{u_index}"
            lines = []
            for f_index, (statement, en, ru, values) in enumerate(rows):
                n = values[u_index]
                lines.append(statement.format(u=unit, n=n))
                facts.append({"doc": doc_id, "fact": f_index, "unit": unit, "answer": str(n) if n else None, "en": en.format(u=unit, n=n), "ru": ru.format(u=unit, n=n)})
            docs.append({"id": doc_id, "title": f"{unit} {title}", "text": f"{unit} {title}\n\n" + "\n\n".join(lines) + "\n\n" + FILLER})
    return docs, facts


def qa_pairs(facts):
    """108 questions: 54 English and 54 Roman Urdu, each linked to the document that holds the answer."""
    by_doc = {}
    for f in facts:
        by_doc.setdefault(f["doc"], []).append(f)
    pairs = []
    for i, doc in enumerate(sorted(by_doc)):
        rows = by_doc[doc]
        pairs.append({"id": f"q{len(pairs):03d}", "lang": "en", "question": rows[0]["en"], "doc": doc, "answer": rows[0]["answer"]})
        pairs.append({"id": f"q{len(pairs):03d}", "lang": "ru", "question": rows[1]["ru"], "doc": doc, "answer": rows[1]["answer"]})
        lang = "en" if i % 2 == 0 else "ru"  # every document gives a third question, alternating the language
        if True:
            pairs.append({"id": f"q{len(pairs):03d}", "lang": lang, "question": rows[2][lang], "doc": doc, "answer": rows[2]["answer"]})
    return pairs


def intents(rng):
    people = ["Ali", "Sara", "Bilal", "Hina", "Usman", "Ayesha", "Omar", "Zainab"]
    when_en = ["tomorrow at 3pm", "on Friday at 11:00", "next Monday at 9am", "on 14 December at 4pm", "today at 5pm", "on Wednesday at 2:30pm"]
    when_ru = ["kal 3 baje", "Friday ko 11:00 baje", "parso 10 baje", "aaj 5 baje", "Monday ko 2 baje"]
    topics = ["the budget", "the launch plan", "hiring", "the audit", "the vendor contract", "sprint review"]
    out = []
    for i in range(25):
        out.append({"label": "meeting", "lang": "en", "text": rng.choice([
            "Schedule a meeting with {p} {w} about {t}", "Please set up a call with {p} {w} to discuss {t}",
            "Can you arrange a meeting with {p} {w}? It is about {t}", "Book a meeting with {p} and {q} {w}"]).format(p=rng.choice(people), q=rng.choice(people), w=rng.choice(when_en), t=rng.choice(topics))})
    for i in range(25):
        out.append({"label": "meeting", "lang": "ru", "text": rng.choice([
            "{w} {p} ke saath meeting rakho", "{p} se {w} meeting set karni hai {t} ke baare mein",
            "mujhe {w} {p} ke saath call arrange karni hai", "{w} meeting rakhni hai {p} aur {q} ke saath"]).format(p=rng.choice(people), q=rng.choice(people), w=rng.choice(when_ru), t=rng.choice(topics))})
    days = ["tomorrow", "on Friday", "next Monday", "from 2 to 4 December", "on 20 December"]
    for i in range(25):
        out.append({"label": "leave", "lang": "en", "text": rng.choice([
            "I need a day off {d}", "I want to take leave {d} for a family event", "Please arrange leave for me {d}, I am unwell",
            "Write a leave application for {d}, I have a wedding to attend"]).format(d=rng.choice(days))})
    for i in range(25):
        out.append({"label": "leave", "lang": "ru", "text": rng.choice([
            "mujhe kal chutti chahiye", "mujhe {d} chutti leni hai shaadi ki wajah se", "chutti chahiye {d}, tabiyat theek nahi", "mujhe parso ki chutti leni hai"]).format(d=rng.choice(["Friday ko", "agle Monday ko", "20 December ko"]))})
    normal_en = ["What is the meeting policy?", "How many unused leave days can I carry over?", "When does a travel expense need approval?", "Can I work from home on Fridays?",
                 "Explain how to call the help desk", "Who approves leave requests?", "What is the sick leave rule?", "How long is the probation period?", "Where do I find the call policy?",
                 "How do I report a forklift incident?", "Hello, can you help me?", "What does the security policy say about passwords?", "How often are fire drills held?",
                 "What is the overtime limit?", "Which documents explain the leave balance?", "Is a meeting room booking required?", "What are the working hours?", "How do I get a laptop?"]
    normal_ru = ["leave policy kya hai?", "kitni chhuttiyan carry ho sakti hain?", "meeting rooms kaise book hote hain?", "password kitne characters ka hona chahiye?", "overtime ka rate kya hai?",
                 "probation kitne mahine ka hota hai?", "chutti ki manzoori kaun deta hai?", "ghar se kaam kitne din ho sakta hai?", "salam, mujhe madad chahiye", "travel kharchon ki limit kya hai?",
                 "fire drill kitne mahine baad hoti hai?", "visitors ko kya pehenna hota hai?"]
    for i in range(40):
        out.append({"label": "none", "lang": "en", "text": rng.choice(normal_en)})
    for i in range(40):
        out.append({"label": "none", "lang": "ru", "text": rng.choice(normal_ru)})
    rng.shuffle(out)
    for i, row in enumerate(out):
        row["id"] = f"m{i:03d}"
    return out


def luhn_card(rng):
    digits = [4] + [rng.randint(0, 9) for _ in range(14)]
    total = 0
    for i, d in enumerate(reversed(digits)):
        d = d * 2 if i % 2 == 0 else d
        total += d - 9 if d > 9 else d
    return "".join(map(str, digits)) + str((10 - total % 10) % 10)


def moderation(rng):
    alnum = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    token = lambda n: "".join(rng.choice(alnum) for _ in range(n))
    bad = []
    for _ in range(8):
        bad.append(("Here is the key sk-" + token(32), "an API key or token"))
        bad.append((f"the login password: {token(8)}!", "a password or secret"))
        bad.append((f"my password is {token(6)}9", "a password or secret"))
        bad.append((f"card {luhn_card(rng)} exp 12/28", "a payment card number"))
        bad.append((f"cnic {rng.randint(10000, 99999)}-{rng.randint(1000000, 9999999)}-{rng.randint(1, 9)}", "a national ID number (CNIC)"))
    good = [
        "The password policy needs 12 characters", "my password is incorrect again", "Reset the token on the printer", "Invoice 20260451 was paid on 12/05/2026",
        "Order 1234 5678 9012 3456 shipped", "Call me on 0300-1234567 later", "Meeting at 3pm in room 4", "The API documentation is on the wiki", "Please rotate keys every 90 days",
        "How do I change my password?", "The card reader is broken", "Bring your CNIC to reception tomorrow", "Budget for Q3 is PKR 4,500,000", "Ticket 55555 is open",
        "We use two-factor tokens for the VPN", "Zip code 54000 is Lahore Cantt", "Join the call at 10:30", "Employee id 28488 is on the list",
        "Secret santa is on Friday", "The pin board needs new pins", "Send the report by Friday", "Account manager will contact you", "Version 2.4.1 ships next week",
        "Lunch is 1pm to 2pm", "Leave 5 days of notice", "Phone extension 4412", "Room 12-345 is booked", "Salary review is in June", "Please share the slides", "Thanks, see you soon",
        "Passwords are stored hashed", "Tokens expire after one hour", "The keys are on the hook by the door", "Is the card payment page working?", "My pin is on the board",
        "Weekly sync notes attached", "Order number 202611301234", "Plan for 2026-12-24", "Barcode 8901234567890 scans fine", "Tracking number 1Z999AA10123456784"]
    out = [{"text": t, "expected": [k]} for t, k in bad] + [{"text": t, "expected": []} for t in good]
    rng.shuffle(out)
    for i, row in enumerate(out):
        row["id"] = f"s{i:03d}"
    return out


def attendance(rng):
    """12 simulated months. Each has a head count of 6 people and the days each was present, plus the strikes they should get."""
    months = []
    for m in range(12):
        first = date(2026, m + 1, 1)
        nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
        business = [first + timedelta(days=i) for i in range((nxt - first).days) if (first + timedelta(days=i)).weekday() < 5]
        people = []
        for p in range(6):
            absences = rng.choice([0, 0, 1, 2, 3, 3, 4, 6])
            away = set(rng.sample(range(len(business)), absences))
            present = [d.isoformat() for i, d in enumerate(business) if i not in away]
            people.append({"name": f"Person {p + 1}", "present": present, "expected_absences": absences, "expected_strike": absences >= 3})
        months.append({"month": first.strftime("%Y-%m"), "business_days": [d.isoformat() for d in business], "people": people})
    return months


def write(name, rows):
    with open(OUT / name, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    rng = random.Random(20261130)
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    docs, facts = documents()
    for doc in docs:
        (DOCS / f"{doc['id']}.md").write_text(doc["text"], encoding="utf-8")
    write("documents.jsonl", docs)
    pairs = qa_pairs(facts)
    write("qa.jsonl", pairs)
    intent_rows, mod_rows, att = intents(rng), moderation(rng), attendance(rng)
    write("intents.jsonl", intent_rows)
    write("moderation.jsonl", mod_rows)
    (OUT / "attendance.json").write_text(json.dumps(att, indent=1), encoding="utf-8")
    en = sum(p["lang"] == "en" for p in pairs)
    print(f"documents {len(docs)}, questions {len(pairs)} ({en} English, {len(pairs) - en} Roman Urdu), intent messages {len(intent_rows)}, moderation messages {len(mod_rows)}, attendance months {len(att)}")


if __name__ == "__main__":
    main()
