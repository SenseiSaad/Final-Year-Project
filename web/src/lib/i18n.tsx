"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";

export type Lang = "en" | "ur";

type LanguageValue = {
  lang: Lang;
  t: (english: string) => string;
  toggle: (origin?: { x: number; y: number }) => void;
};

const LanguageContext = createContext<LanguageValue | null>(null);

/* Roman Urdu copy for the public landing page. Keys are the English strings. */
const UR: Record<string, string> = {
  "How it works": "Kaam kaise karta hai",
  Product: "Product",
  Workspace: "Workspace",
  Security: "Security",
  Founders: "Bunyad rakhne wale",
  FAQ: "Sawal jawab",
  Search: "Talash",
  "Sign in": "Sign in",
  "Request early access": "Jaldi access maangein",
  "Request access": "Access maangein",
  "Open workspace": "Workspace kholein",
  "See how it works": "Dekhein kaise kaam karta hai",
  "Ask your documents anything": "Apne documents se kuch bhi poochhein",
  "Answers come only from the files each person is allowed to open, with the passage they came from attached.":
    "Jawab sirf un files se aate hain jinka har shakhs ko access hai, aur har jawab ke saath source passage bhi hota hai.",
  "For HR, legal and finance teams that cannot afford a made-up answer. Answers come only from the files each person is allowed to open, with the passage they came from attached.":
    "HR, legal aur finance teams ke liye jo bana hua jawab afford nahi kar sakte. Jawab sirf un files se aate hain jinka har shakhs ko access hai, aur har jawab ke saath source passage bhi hota hai.",
  "Sample documents. Press a file name to see what was taken from it.": "Sample documents. File ka naam dabayein aur dekhein kya liya gaya.",
  "From files to answers you can verify": "Files se aise jawab tak jo aap verify kar sakein",
  Upload: "Upload",
  "Add PDF, Word, Markdown or text files. Text is extracted and indexed on the machine that runs the workspace, and you decide who may read each file.":
    "PDF, Word, Markdown ya text files add karein. Text workspace chalane wali machine par extract aur index hota hai, aur har file kaun parh sakta hai yeh aap tay karte hain.",
  Ask: "Poochhein",
  "Questions are answered only from passages the current role may open, by Gemini in the hosted beta or a model on your own server.":
    "Sawal sirf un passages se jawab diye jate hain jo current role khol sakta hai, aur jawab hosted beta mein Gemini ya aap ke apne server ka model deta hai.",
  Verify: "Verify karein",
  "Each answer lists the passages it came from. When no permitted source matches, you get a refusal instead of a guess.":
    "Har jawab batata hai ke woh kis passage se aya. Jab koi permitted source match nahi karta to guess ke bajaye refusal milta hai.",
  "How answers stay grounded": "Jawab zameen se kaise jude rehte hain",
  "Four short walk-throughs of retrieval, refusal, access and the audit chain. They run on sample data in your browser; the workspace itself uses the live backend.":
    "Retrieval, refusal, access aur audit chain ke char chhote walk-through. Yeh browser mein sample data par chalte hain; workspace live backend istemal karta hai.",
  "Built by three founders": "Teen founders ne banaya",
  "A small team that wants private document answers to be something a company can check, not just trust.":
    "Ek chhoti team jo chahti hai ke private document answers aisi cheez hon jise company check kar sake, sirf bharosa na kare.",
  "Founder and lead developer": "Founder aur lead developer",
  "Builds the product end to end: the Django backend, the retrieval and answer pipeline, the audit chain and this interface.":
    "Product ko end to end banate hain: Django backend, retrieval aur answer pipeline, audit chain aur yeh interface.",
  "Co-founder, product and design": "Co-founder, product aur design",
  "Decides what the workspace does and how it feels. Owns the screens, the wording and the walk-throughs people see first.":
    "Tay karte hain ke workspace kya karta hai aur kaisa lagta hai. Screens, wording aur logon ko sab se pehle dikhne wale walk-throughs inke paas hain.",
  "Co-founder, security and operations": "Co-founder, security aur operations",
  "Owns roles and access rules, the audit trail, deployment and the checks that keep the demo and later teams safe.":
    "Roles aur access rules, audit trail, deployment aur woh checks jo demo aur baad ki teams ko safe rakhte hain, inke paas hain.",
  "Access follows the role": "Access role ke mutabiq hota hai",
  "Every question is checked against role, department and explicit grants before a single passage is searched.":
    "Har sawal role, department aur explicit grants ke against check hota hai, is se pehle ke koi passage search ho.",
  Employees: "Employees",
  "See and cite documents from their own department, company-wide files and anything shared with them. Uploads can stay private.":
    "Apne department ke documents, company-wide files aur un se share ki gayi cheezein dekh aur cite kar sakte hain. Uploads private reh sakti hain.",
  "Own department only": "Sirf apna department",
  "Private uploads": "Private uploads",
  "Own chat history": "Apni chat history",
  Managers: "Managers",
  "Lead the departments explicitly assigned to them and the people who report to them. Being in a department never opens another one.":
    "Un departments ko lead karte hain jo unhein explicitly assign kiye gaye hon, aur un logon ko jo unhein report karte hain. Kisi department mein hona doosra department nahi kholta.",
  "Assigned departments and sub-departments": "Assigned departments aur sub-departments",
  "Direct and indirect reports": "Direct aur indirect reports",
  "Team rooms they create": "Unke banaye team rooms",
  "Admins and executives": "Admins aur executives",
  "Define departments, roles and document scopes. Audit access is a separate permission that can be delegated to any role.":
    "Departments, roles aur document scopes define karte hain. Audit access ek alag permission hai jo kisi bhi role ko di ja sakti hai.",
  "Role and permission editor": "Role aur permission editor",
  "Admin-defined document scopes": "Admin-defined document scopes",
  "Per-person audit timelines": "Har shakhs ki audit timeline",
  "What stays where": "Kya kahan rehta hai",
  "Plain statements about where your questions go and what the demo does and does not protect.":
    "Saaf baatein ke aapke sawal kahan jate hain aur demo kis cheez ki hifazat karta hai aur kis ki nahi.",
  "The right model for each job": "Har kaam ke liye sahi model",
  "Private mode keeps questions about your documents on your own server through Ollama. The hosted beta uses Google Gemini for every job, including document questions and team rooms with the AI assistant on. Every send to a cloud model is logged.":
    "Private mode mein aap ke documents ke sawal aap ke apne server par Ollama se chalte hain. Hosted beta har kaam ke liye Google Gemini istemal karta hai, jis mein document ke sawal aur AI assistant wale team rooms bhi shamil hain. Cloud model ko har send log hota hai.",
  "Permissions come first": "Permissions pehle aati hain",
  "Passages are filtered by role, department and explicit scopes before ranking, so a model only receives text the person could open anyway.":
    "Ranking se pehle passages role, department aur explicit scopes se filter hote hain, is liye model ko sirf woh text milta hai jo shakhs waise bhi khol sakta tha.",
  "Hash-chained audit": "Hash-chained audit",
  "Searches, uploads, shares and more are recorded with SHA-256 links and verified on the server. It exposes edits to the log; it is not externally anchored storage.":
    "Searches, uploads, shares aur zyada cheezein SHA-256 links ke saath record hoti hain aur server par verify hoti hain. Yeh log mein tabdeeliyaan pakadta hai; yeh externally anchored storage nahi hai.",
  "Keys stay on the server": "Keys server par rehti hain",
  "Provider credentials live in the Django environment. The browser never sees them, and an unconfigured provider says so instead of failing silently.":
    "Provider credentials Django environment mein rehti hain. Browser unhein kabhi nahi dekhta, aur unconfigured provider chup rehne ke bajaye bata deta hai.",
  "Supported files": "Supported files",
  "Separate workspaces": "Alag workspaces",
  "Every workspace is isolated from the others, and people join only by invitation or an account an administrator creates. This is a prototype: use test documents until it has been reviewed.":
    "Har workspace doosron se isolated hai, aur log sirf invitation ya administrator ke banaye account se shamil hote hain. Yeh prototype hai: review hone tak test documents istemal karein.",
  "Chat, files, teams and audit in one place": "Chat, files, teams aur audit ek jagah",
  "Try it with your own test files": "Apni test files ke saath ise aazmayein",
  "Upload a document, ask a question, and open the audit log to see every step recorded. Synthetic data only.":
    "Ek document upload karein, sawal poochhein, aur audit log khol kar dekhein ke har step record hua. Sirf synthetic data.",
  "Switch to Roman Urdu": "Roman Urdu mein badlein",
  "Switch to English": "English mein badlein",
  "Each person signs in with their own account and sees only what their role allows. Everything you add is stored by the Django service.":
    "Har shakhs apne account se sign in karta hai aur sirf woh dekhta hai jo uske role ko allowed hai. Aap jo bhi add karte hain woh Django service mein store hota hai.",
  "Search and notes": "Search aur notes",
  "One search bar finds documents, notes and announcements. Notes stay private to you, and announcements reach everyone.":
    "Ek search bar documents, notes aur announcements dhoondta hai. Notes sirf aapke paas rehte hain, aur announcements sab tak pohanchte hain.",
  "Press Ctrl K anywhere in the workspace to jump to a file, a note or a notice.":
    "Workspace mein kahin bhi Ctrl K dabayein aur file, note ya notice par jayein.",
  Notes: "Notes",
  "Saved as you type, pinned when they matter, visible only to their author.":
    "Typing ke saath save hote hain, zaroorat par pin hote hain, aur sirf unke author ko dikhte hain.",
  Announcements: "Announcements",
  "Pinned and important notices rise to the top of every home screen.":
    "Pinned aur ahem notices har home screen par sab se upar aate hain.",
  "Conversations are saved per person. Each answer cites the passages it used, and a question with no permitted source is refused.":
    "Conversations har shakhs ke liye alag save hoti hain. Har jawab apne istemal kiye gaye passages cite karta hai, aur jis sawal ka koi permitted source na ho woh refuse hota hai.",
  Models: "Models",
  "Auto picks the model for each job: Gemini in the hosted beta, your own server in private mode.":
    "Auto har kaam ke liye model chunta hai: hosted beta mein Gemini, private mode mein aap ka apna server.",
  Sources: "Sources",
  "Expand a citation to read the exact passage and page.":
    "Citation khol kar exact passage aur page parhein.",
  History: "History",
  "New chat, reopen or delete earlier conversations.":
    "Nayi chat banayein, purani kholen ya delete karein.",
  "A General room exists from the start. Add rooms for everyone, one department or a chosen set of members.":
    "Shuru se ek General room hota hai. Sab ke liye, kisi ek department ke liye ya chune hue members ke liye rooms add karein.",
  General: "General",
  "Open to the whole workspace.": "Pooray workspace ke liye open.",
  Department: "Department",
  "Visible to that department and the managers assigned to it.":
    "Us department aur uske assigned managers ko dikhta hai.",
  Members: "Members",
  "Only the people you select can see the room.": "Sirf aapke chune hue log room dekh sakte hain.",
  "Drop files in, watch them upload and index, then search the library or open the access settings for any file.":
    "Files drop karein, unhein upload aur index hote dekhein, phir library search karein ya kisi file ki access settings kholen.",
  "Role-based": "Role-based",
  "Department members and assigned managers can read it.":
    "Department members aur assigned managers ise parh sakte hain.",
  "Admin scope": "Admin scope",
  "Only the roles, departments and people an admin picks.":
    "Sirf woh roles, departments aur log jo admin chune.",
  "Filter by name or search inside the text of permitted files.":
    "Naam se filter karein ya permitted files ke text ke andar search karein.",
  "Admins, executives and anyone granted the audit permission can open a full timeline for each person.":
    "Admins, executives aur jise audit permission di gayi ho, woh har shakhs ki poori timeline khol sakte hain.",
  Timeline: "Timeline",
  "Questions, searches, uploads, shares and room activity.":
    "Sawal, searches, uploads, shares aur room activity.",
  "Recompute the SHA-256 chain on the server and see where it breaks.":
    "Server par SHA-256 chain dobara compute karein aur dekhein kahan tootti hai.",
  Access: "Access",
  "Hidden entirely from roles without the permission.":
    "Jin roles ke paas permission nahi, un se poori tarah chhupa rehta hai.",
  "Synthetic data only": "Sirf synthetic data",
  "Search walkthrough": "Search walkthrough",
  "How sample passages are ranked": "Sample passages kaise rank hote hain",
  "Sample refusal": "Sample refusal",
  "What happens when evidence is thin": "Jab evidence kam ho to kya hota hai",
  "Access preview": "Access preview",
  "Who could open which sample file": "Kaun kaun sa sample file khol sakta tha",
  "Audit chain demo": "Audit chain demo",
  "Edit an entry and watch the chain break": "Ek entry edit karein aur chain tootti dekhein",
  "sample data": "sample data",
  "Questions teams ask first": "Teams sab se pehle kaun se sawal poochti hain",
  "Straight answers about models, files and access.": "Models, files aur access ke bare mein seedhe jawab.",
  "Early access": "Jaldi access",
  "Early access is free. Choosing Team only tells us what to prepare for launch.":
    "Early access free hai. Team chunna sirf batata hai ke launch ke liye kya tayyar karna hai.",
  "Search pages and questions": "Pages aur sawal talash karein",
  "Privacy policy": "Privacy policy",
  "Terms of service": "Terms of service",
  "Data security": "Data security",
  "Roles and access": "Roles aur access",
  "Source on GitHub": "GitHub par source",
  "Every answer has a source": "Har jawab ka ek source hota hai",
  "Pre-release software in active development": "Pre-release software, active development mein",
  "Open menu": "Menu kholein",
  "Close menu": "Menu band karein",
  "Request received": "Request mil gayi",
  "Thank you. We will reply to the email address you gave us.": "Shukriya. Hum aapke diye email address par jawab denge.",
  Close: "Band karein",
  "Full name": "Poora naam",
  "Work email": "Kaam ka email",
  Organisation: "Organisation",
  "Team size": "Team ka size",
  "Choose a size": "Size chunein",
  "1 to 10 people": "1 se 10 log",
  "11 to 50 people": "11 se 50 log",
  "51 to 200 people": "51 se 200 log",
  "More than 200 people": "200 se zyada log",
  "Interested in": "Dilchaspi kis mein hai",
  Pilot: "Pilot",
  "Free during early access": "Early access ke dauran free",
  Team: "Team",
  "Pricing at launch": "Launch par pricing",
  "What would you use it for": "Aap ise kis liye istemal karenge",
  Optional: "Optional",
  "The documents you want to search, or the problem you want to solve": "Woh documents jo aap search karna chahte hain, ya woh masla jo aap hal karna chahte hain",
  "By sending this you agree to our": "Yeh bhej kar aap agree karte hain hamari",
  "privacy policy": "privacy policy",
  "Send request": "Request bhejein",
  Sending: "Bheja ja raha hai",
  "You can also email": "Aap email bhi kar sakte hain",
  "and we will add you to the list.": "aur hum aap ko list mein add kar denge.",
  "Tell us about your team. We keep the request in the DocuTrust database, read it ourselves, and reply by email. No payment details are asked for.":
    "Apni team ke bare mein batayein. Hum request DocuTrust database mein rakhte hain, khud parhte hain, aur email se jawab dete hain. Koi payment details nahi maangi jati.",
  "Searching documents you can open": "Aap ke khol sakne wale documents search ho rahe hain",
  "Used in the answer": "Jawab mein istemal hua",
  "Once the answer finishes, each file it used is listed here with what it contains and the passage taken from it.":
    "Jawab mukammal hone par har istemal ki gayi file yahan list hoti hai, uske contents aur us se liya gaya passage bhi.",
  "Ask in English or Roman Urdu": "English ya Roman Urdu mein poochhein",

  // Hero, facts and stack
  "Languages, English and Roman Urdu": "Zubanein, English aur Roman Urdu",
  "Cross-tenant breach rate in tests": "Tests mein cross-tenant breach rate",
  "File formats, scans read with OCR": "File formats, scans OCR se parhe jate hain",
  "System settings": "System settings",
  "Vector and BM25 keyword weighting": "Vector aur BM25 keyword ka wazan",
  "Passages sent to the model per question": "Har sawal par model ko bheje gaye passages",
  "Largest file accepted, scans included": "Sab se bari file jo qabool hoti hai, scans samait",
  "Built on open, well-understood technology": "Khuli aur jaani pehchani technology par bana",

  // Navigation and footer
  Capabilities: "Salahiyatein",
  Architecture: "Architecture",
  Research: "Research",
  Company: "Company",
  Trust: "Bharosa",
  Supervisor: "Supervisor",
  "A multi-tenant workplace assistant with bilingual retrieval, request automation, QR attendance and a tamper-evident audit log.":
    "Ek multi-tenant workplace assistant jis mein bilingual retrieval, requests ki automation, QR attendance aur tamper-evident audit log hai.",
  "Final Year Project, BS Computer Science": "Final Year Project, BS Computer Science",
  "Department of Computer Science, University of South Asia": "Department of Computer Science, University of South Asia",

  "Sample workspace": "Sample workspace",
  "Searching your documents": "Aap ke documents mein talash ho rahi hai",

  // Problems and question flow
  "The office work it takes over": "Office ka kaam jo yeh sambhal leta hai",
  "Six everyday problems in small companies, and what changes when the work happens in one place.":
    "Chhoti companies ke chhe rozana masle, aur jab kaam ek jagah hota hai to kya badalta hai.",
  Today: "Aaj",
  "With DocuTrust AI": "DocuTrust AI ke saath",
  "Rules sit in email, shared drives and paper binders. People ask HR or a colleague, and get different answers.":
    "Rules email, shared drives aur kaghazi files mein parhe hain. Log HR ya saathi se poochhte hain aur alag alag jawab milte hain.",
  "One library. Ask a question and get an answer from the current file, with the file and passage named.":
    "Ek library. Sawal poochhein aur maujooda file se jawab payein, file aur passage ke naam ke saath.",
  "Keyword search misses a Roman Urdu question about an English policy.":
    "Keyword search English policy ke bare mein Roman Urdu sawal ko miss kar deta hai.",
  "Search also matches meaning, so a question in Roman Urdu finds the right English passage and is answered in Roman Urdu.":
    "Search matlab bhi match karta hai, is liye Roman Urdu sawal ko sahi English passage milta hai aur jawab Roman Urdu mein aata hai.",
  "A leave application is typed, printed and signed by hand.": "Chhutti ki darkhwast type hoti hai, print hoti hai aur haath se sign hoti hai.",
  "Say you need leave in the chat. A Word application is filled from your profile, ready to download.":
    "Chat mein chhutti ka kahein. Aap ki profile se Word application bhar kar download ke liye tayyar milti hai.",
  "Meetings are arranged over chat and email, and nobody is sure who agreed.":
    "Meetings chat aur email par tay hoti hain, aur kisi ko pakka nahi hota ke kis ne haan kaha.",
  "Ask for a meeting. A Google Calendar event is created and each person gets an email.":
    "Meeting maangein. Google Calendar event ban jata hai aur har shakhs ko email milti hai.",
  "Attendance is a paper register or a biometric machine that knows nothing about staff accounts.":
    "Attendance kaghazi register ya biometric machine par hoti hai jo staff accounts se juri nahi.",
  "Staff scan the office QR code to check in. Absences are counted and strikes are applied automatically.":
    "Staff office ka QR code scan kar ke check in karta hai. Ghair hazriyan gini jati hain aur strikes khud lagti hain.",
  "Anyone with the folder can open it. Passwords get pasted into chat. Nobody can show who did what.":
    "Folder wala har shakhs file khol sakta hai. Passwords chat mein paste ho jate hain. Kisi ko pata nahi kis ne kya kiya.",
  "Each person sees only their files, risky messages are flagged, and every action is written to a log that shows any edit.":
    "Har shakhs sirf apni files dekhta hai, khatarnak messages flag hote hain, aur har action aise log mein likha jata hai jo tabdeeli pakad leta hai.",
  "What happens when you press send": "Send dabane par kya hota hai",
  "Five steps, usually in a second or two. Each one is checked and recorded, so you can see why you got an answer.":
    "Paanch qadam, aam taur par ek do second mein. Har ek check aur record hota hai, taake aap dekh sakein jawab kyun mila.",
  "You ask": "Aap poochhte hain",
  "Type a question in English or Roman Urdu. The answer appears word by word.": "English ya Roman Urdu mein sawal likhein. Jawab lafz ba lafz nazar aata hai.",
  "It checks who you are": "Yeh aap ko pehchanta hai",
  "Your company, role and department decide which files may be used.": "Aap ki company, role aur department tay karte hain ke kaun si files istemal ho sakti hain.",
  "It finds the passages": "Yeh passages dhoondta hai",
  "Only files you may open are searched. The 4 best passages are kept.": "Sirf woh files search hoti hain jo aap khol sakte hain. Behtareen 4 passages rakhe jate hain.",
  "The AI writes the answer": "AI jawab likhta hai",
  "It answers only from those passages, in your language, and names the files.": "Yeh sirf un passages se, aap ki zuban mein jawab deta hai aur files ke naam batata hai.",
  "It acts and records": "Yeh amal karta hai aur record rakhta hai",
  "A leave or meeting request is carried out. Every step goes into the audit log.": "Chhutti ya meeting ki request poori hoti hai. Har qadam audit log mein jata hai.",
  "Why it matters": "Yeh kyun zaroori hai",
  "How a question is answered": "Sawal ka jawab kaise banta hai",


  // Research
  "Measured against the proposal": "Proposal ke muqable mein napa gaya",
  "Five research questions, each with a reproducible evaluation. Results come from the project's own test suite on synthetic data, next to the targets set before the work began.":
    "Paanch research sawal, har ek ki dobara chalne wali evaluation. Nataij project ke apne test suite se synthetic data par hain, un targets ke saath jo kaam se pehle tay kiye gaye.",
  "The evaluation data was written by the project team from templates, so these numbers are an upper bound. A held-out set written by others is part of the remaining work.":
    "Evaluation data project team ne templates se likha, is liye yeh numbers upper bound hain. Doosron ka likha held-out set baqi kaam ka hissa hai.",
  "Roman Urdu questions against English documents": "English documents ke muqable mein Roman Urdu sawal",
  "Detecting leave and meeting requests": "Chhutti aur meeting requests pehchanna",
  "QR attendance and the strike rule": "QR attendance aur strike rule",
  "Company separation and document permissions": "Company ki alehdgi aur document permissions",
  "Local model against hosted model": "Local model banam hosted model",
  "Intent accuracy": "Intent ki durusti",
  "Normal questions with no false action": "Aam sawal jin par koi ghalat action nahi hua",
  "Attempts blocked": "Roki gayi koshishein",
};

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>("en");
  const { wave } = useTransitionRouter();
  const pathname = usePathname();
  const active: Lang = pathname === "/" ? lang : "en";

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem("docutrust.lang");
      // Hydration-safe: read the stored language after mount.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (stored === "ur" || stored === "en") setLang(stored);
    } catch {
      /* storage unavailable */
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = active === "ur" ? "ur-Latn" : "en";
    document.documentElement.dataset.lang = active;
    try {
      window.localStorage.setItem("docutrust.lang", lang);
    } catch {
      /* storage unavailable */
    }
  }, [active, lang]);

  const t = useCallback((english: string) => (active === "ur" ? (UR[english] ?? english) : english), [active]);

  const toggle = useCallback(
    (origin?: { x: number; y: number }) => {
      if (pathname !== "/") return;
      const next: Lang = lang === "en" ? "ur" : "en";
      wave(origin, () => setLang(next));
    },
    [lang, pathname, wave],
  );

  const value = useMemo(() => ({ lang: active, t, toggle }), [active, t, toggle]);

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const value = useContext(LanguageContext);
  if (!value) throw new Error("useLanguage must be used inside LanguageProvider");
  return value;
}
