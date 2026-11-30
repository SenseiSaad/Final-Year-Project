import type { Facts } from "@/lib/facts";

/* Shared by the FAQ section and the search bar. Answers quote the limits the workspace really enforces. */
export const FAQ: { q: string; a: (f: Facts) => string }[] = [
  {
    q: "Which models answer my questions?",
    a: () =>
      "Local uses Ollama on the workspace server, so nothing goes to a cloud provider. Gemini and Hosted (any OpenAI-compatible service) are cloud providers: your question and the retrieved passages are sent to them. A provider that is not configured on the server says so instead of failing silently, and the workspace asks you to confirm before switching to a cloud model.",
  },
  {
    q: "What if the documents do not contain the answer?",
    a: () =>
      "You get a refusal that says no permitted source matched. The model is not asked to guess, and the attempt is still recorded in the audit log.",
  },
  {
    q: "Which files can I upload?",
    a: (f) =>
      `PDF, Word (.docx), PowerPoint (.pptx), Markdown, plain text and images, up to ${f.maxFileMb} MB each. Scanned PDFs and images are read with OCR when the server has it installed; otherwise the upload says so.`,
  },
  {
    q: "Who can read an uploaded file?",
    a: () =>
      "Either a role-based policy (the document's department and the managers assigned to it) or an admin-defined scope that names specific roles, departments and people. Finance and HR never see each other's files unless an admin explicitly grants it.",
  },
  {
    q: "How trustworthy is the audit log?",
    a: () =>
      "Each entry stores the SHA-256 of its contents and of the entry before it, and the server can recompute the whole chain on demand. That reveals edits made afterwards. It is not stored outside the database, so someone with full database access could rewrite it.",
  },
  {
    q: "What leaves the machine when Gemini is on?",
    a: () =>
      "Only the question and the passages retrieved for that question. The document index, the rest of the library and the audit log stay on the workspace machine. Gemini is off unless an administrator enables it, and the workspace shows a notice while it is active.",
  },
  {
    q: "Can I use Urdu documents?",
    a: () =>
      "Urdu text can be uploaded and searched. The small local demo model is weakest in Urdu, so check the cited passages; Gemini handles Urdu better when it is enabled.",
  },
  {
    q: "Is this safe for real company documents?",
    a: () =>
      "It is built for that: each workspace is separate, people sign in with their own account, and every question and answer is limited to what their role may open. It is still a prototype, so keep to test documents until it has been reviewed for your organisation.",
  },
];

export const FAQ_UR: { q: string; a: (f: Facts) => string }[] = [
  {
    q: "Mere sawalon ka jawab kaun se models dete hain?",
    a: () =>
      "Local workspace server par Ollama istemal karta hai, is liye kuch bhi cloud provider ko nahi jata. Gemini aur Hosted (koi bhi OpenAI-compatible service) cloud providers hain: aapka sawal aur retrieved passages unhein bheje jate hain. Jo provider server par configure nahi hai woh chup rehne ke bajaye bata deta hai, aur cloud model par switch karne se pehle workspace aap se confirmation maangta hai.",
  },
  {
    q: "Agar documents mein jawab na ho to?",
    a: () =>
      "Aapko refusal milta hai ke koi permitted source match nahi hua. Model se guess nahi karwaya jata, aur koshish audit log mein record rehti hai.",
  },
  {
    q: "Main kaun si files upload kar sakta hoon?",
    a: (f) =>
      `PDF, Word (.docx), Markdown aur plain text, har ek ${f.maxFileMb} MB tak. PDF mein text layer hona chahiye; scanned pages nahi parhe jate kyunke OCR shamil nahi hai.`,
  },
  {
    q: "Upload ki gayi file kaun parh sakta hai?",
    a: () =>
      "Ya role-based policy (document ka department aur uske assigned managers) ya admin-defined scope jo specific roles, departments aur logon ke naam leta hai. Finance aur HR ek doosre ki files nahi dekhte jab tak admin explicitly grant na kare.",
  },
  {
    q: "Audit log kitna trustworthy hai?",
    a: () =>
      "Har entry apne contents aur apne se pehle wali entry ka SHA-256 store karti hai, aur server poori chain demand par dobara compute kar sakta hai. Is se baad mein ki gayi edits pakri jati hain. Yeh database ke bahar store nahi hota, is liye poora database access rakhne wala shakhs ise dobara likh sakta hai.",
  },
  {
    q: "Gemini on hone par machine se kya bahar jata hai?",
    a: () =>
      "Sirf sawal aur us sawal ke liye retrieved passages. Document index, baqi library aur audit log workspace machine par rehte hain. Gemini tab tak off hai jab tak administrator on na kare, aur active hone par workspace notice dikhata hai.",
  },
  {
    q: "Kya main Urdu documents istemal kar sakta hoon?",
    a: () =>
      "Urdu text upload aur search ho sakta hai. Chhota local demo model Urdu mein sab se kamzor hai, is liye cited passages check karein; Gemini on ho to Urdu behtar handle karta hai.",
  },
  {
    q: "Kya yeh asli company documents ke liye safe hai?",
    a: () =>
      "Yeh isi liye banaya gaya hai: har workspace alag hai, log apne account se sign in karte hain, aur har sawal aur jawab unke role ki permitted cheezon tak mehdood hai. Yeh abhi prototype hai, is liye apni organisation ke liye review hone tak test documents hi rakhein.",
  },
];
