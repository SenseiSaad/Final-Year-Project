import type { Facts } from "@/lib/facts";

/* Shared by the FAQ section and the search bar. Answers quote the limits the workspace really enforces. */
export const FAQ: { q: string; a: (f: Facts) => string }[] = [
  {
    q: "Which AI answers my questions?",
    a: () =>
      "You can use a private AI that runs on your own server so your files never leave your office, or turn on a cloud AI like Gemini for faster answers. Cloud AI stays off unless an admin turns it on, and you are always asked before switching.",
  },
  {
    q: "What if the answer is not in our documents?",
    a: () =>
      "DocuTrust will tell you it could not find an answer in your files instead of guessing or making something up.",
  },
  {
    q: "What kinds of files can I upload?",
    a: (f) =>
      `You can upload PDFs, Word documents, PowerPoint slides, text files, and photos or scanned pages, up to ${f.maxFileMb} MB per file.`,
  },
  {
    q: "Who can see the files I upload?",
    a: () =>
      "Only the people you allow. You can share a file with everyone, limit it to one department like HR or Finance, or pick specific teammates. Nobody else can open or search it.",
  },
  {
    q: "How do we know the activity log has not been changed?",
    a: () =>
      "Every action is sealed and linked to the one before it, like numbered pages in a ledger. If anyone tries to alter or remove a past record, the system spots it right away.",
  },
  {
    q: "What gets shared if we turn on cloud AI?",
    a: () =>
      "Only the question you asked and the short matching lines needed to answer it. The rest of your files and your activity history stay inside your workspace, and a clear notice shows whenever cloud AI is on.",
  },
  {
    q: "Does it work with Urdu and Roman Urdu?",
    a: () =>
      "Yes. You can upload Urdu files and ask questions in English or Roman Urdu. Turning on Gemini gives the best results for Urdu.",
  },
  {
    q: "Can we use this for real company files?",
    a: () =>
      "Each company gets its own private workspace where every person signs in with their own account and only sees what they are allowed to open. While it is still being tested, we recommend trying it with sample files before moving sensitive records.",
  },
];

export const FAQ_UR: { q: string; a: (f: Facts) => string }[] = [
  {
    q: "Mere sawalon ka jawab kaun sa AI deta hai?",
    a: () =>
      "Aap apna private AI istemal kar sakte hain jo aapke apne server par chalta hai taake files office se bahar na jayein, ya tez jawab ke liye Gemini jaisa cloud AI on kar sakte hain. Cloud AI tab tak band rehta hai jab tak admin use on na kare.",
  },
  {
    q: "Agar jawab hamari files mein na ho to?",
    a: () =>
      "DocuTrust khud se andaaza lagane ke bajaye saaf bata deta hai ke aapki files mein iska jawab nahi mila.",
  },
  {
    q: "Main kaun si files upload kar sakta hoon?",
    a: (f) =>
      `Aap PDF, Word, PowerPoint, text files aur photos ya scanned pages upload kar sakte hain, har file ${f.maxFileMb} MB tak.`,
  },
  {
    q: "Meri upload ki hui file kaun dekh sakta hai?",
    a: () =>
      "Sirf woh log jinhein aap ijazat dein. Aap file sab ke sath share kar sakte hain, sirf ek department (jaise HR ya Finance) tak mehdood rakh sakte hain, ya khaas teammates chun sakte hain.",
  },
  {
    q: "Hamein kaise pata chalega ke activity log badla nahi gaya?",
    a: () =>
      "Har record apne se pehle wale record ke sath lock hota hai, bilkul numbered register ki tarah. Agar koi purana record badalne ya mitane ki koshish kare to system foran pakar leta hai.",
  },
  {
    q: "Cloud AI on karne par kya bahar bheja jata hai?",
    a: () =>
      "Sirf aapka sawal aur jawab ke liye zaroori chand lines. Aapki baqi files aur activity history workspace ke andar hi rehti hain, aur cloud AI on hone par upar notice dikhta hai.",
  },
  {
    q: "Kya yeh Urdu aur Roman Urdu mein kaam karta hai?",
    a: () =>
      "Haan. Aap Urdu files upload kar sakte hain aur English ya Roman Urdu mein sawal poochh sakte hain. Urdu ke liye Gemini sab se behtar nateeja deta hai.",
  },
  {
    q: "Kya hum ise asli company files ke liye istemal kar sakte hain?",
    a: () =>
      "Har company ka apna alag private workspace hota hai jahan har fard apne account se login karta hai aur sirf wahi dekhta hai jiski use ijazat hai. Abhi testing ke dauran sensitive files se pehle sample files par aazmana behtar hai.",
  },
];
