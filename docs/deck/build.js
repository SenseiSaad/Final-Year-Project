/*
  Builds DocuTrust_AI_Prototype.pptx: a pitch deck with a click-through prototype.

    cd deck && npm install && node build.js

  Slides 4 to 8 are the prototype. In slideshow mode the sidebar items jump between screens and clicks play the
  animations (a question, a streamed answer, a source guide, an upload, an audit check). Everything is native shapes
  and text, so it stays editable in PowerPoint. Animations are written into the slide XML after pptxgenjs saves.
*/
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const JSZip = require("jszip");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const lu = require("react-icons/lu");

const OUT = path.join(__dirname, "DocuTrust_AI_Prototype.pptx");

/* ------------------------------------------------------------------ design tokens (the product's black and white) */
const W = 13.333;
const H = 7.5;
const X0 = 0.9; // content left edge
const CW = 11.53; // content width
const P = {
  ink: "111111", paper: "FFFFFF", soft: "F5F5F5", line: "E3E3E3", line2: "C9C9C9", mute: "666666",
  dark: "0B0B0B", dsurf: "171717", dline: "2E2E2E", dmute: "A8A8A8", ok: "2E7D32", mark: "FFE58F",
};
const DISPLAY = "Cambria";
const BODY = "Calibri";
const MONO = "Courier New";

/* ------------------------------------------------------------------ icons */
const iconCache = {};
async function icon(name, color) {
  const key = name + color;
  if (!iconCache[key]) {
    const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(lu[name], { color: "#" + color, size: 256, strokeWidth: 1.6 }));
    const png = await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer();
    iconCache[key] = "image/png;base64," + png.toString("base64");
  }
  return iconCache[key];
}

/* ------------------------------------------------------------------ animation + link registry */
const slidesInfo = {}; // slide number -> { groups, links, notes }
let slideNo = 0;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "DocuTrust AI: private document assistant";
pres.author = "DocuTrust AI";
pres.company = "DocuTrust AI";

function newSlide(bg) {
  const s = pres.addSlide();
  slideNo += 1;
  s.background = { color: bg };
  slidesInfo[slideNo] = { groups: [], links: [] };
  s.no = slideNo;
  return s;
}
const auto = (s, steps) => slidesInfo[s.no].groups.push({ start: "auto", steps });
const click = (s, steps) => slidesInfo[s.no].groups.push({ start: "click", steps });
const link = (s, name, to) => slidesInfo[s.no].links.push({ name, to });
const fx = (n, t = "fade", dur = 500, delay = 0) => ({ n, t, dur, delay });
/* Staggered entrance of several named shapes, all in one step */
const stagger = (names, t = "rise", gap = 140, dur = 500) => names.map((n, i) => fx(n, t, dur, i * gap));

/* ------------------------------------------------------------------ small drawing helpers */
function text(s, str, o) {
  s.addText(str, { fontFace: BODY, isTextBox: true, margin: 0, valign: "top", color: P.ink, fontSize: 16, ...o });
}
function panel(s, o, fill, line) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.12, fill: { color: fill }, line: line ? { color: line, width: 0.75 } : { color: fill, width: 0 }, ...o });
}
function title(s, str, color = P.ink) {
  text(s, str, { x: X0, y: 0.7, w: CW, h: 0.95, fontFace: DISPLAY, fontSize: 40, color, valign: "top", objectName: "title" });
}
async function badge(s, name, color, bg, o) {
  /* icon in a filled circle */
  const { x, y, d } = o;
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg, width: 0 }, objectName: o.objectName + "_c" });
  const pad = d * 0.27;
  s.addImage({ data: await icon(name, color), x: x + pad, y: y + pad, w: d - 2 * pad, h: d - 2 * pad, objectName: o.objectName + "_i" });
  return [o.objectName + "_c", o.objectName + "_i"];
}
function cite(s, label, x, y, name, dark) {
  const w = label.length * 0.092 + 0.35;
  s.addText(label, {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w, h: 0.36, fontFace: MONO, fontSize: 12, align: "center", valign: "middle", margin: 0,
    color: dark ? P.paper : P.ink, fill: { color: dark ? P.dsurf : P.paper }, line: { color: dark ? P.dmute : P.line2, width: 0.75 }, objectName: name,
  });
  return w;
}
function note(s, str) {
  s.addNotes(str);
}

/* ================================================================== 1. Title */
async function slide1() {
  const s = newSlide(P.dark);
  text(s, "DocuTrust AI", { x: X0, y: 2.2, w: 6.4, h: 1.2, fontFace: DISPLAY, fontSize: 66, color: P.paper, objectName: "t_title" });
  text(s, "A private document assistant for one team. Every answer shows the file and page it came from.", {
    x: X0, y: 3.6, w: 5.9, h: 1.3, fontSize: 22, color: P.dmute, objectName: "t_sub",
  });
  text(s, "Prototype walkthrough", { x: X0, y: 5.3, w: 5, h: 0.4, fontSize: 16, color: P.paper, objectName: "t_tag" });

  // A miniature of the product: question, answer, source
  panel(s, { x: 7.5, y: 1.55, w: 5.0, h: 4.4, objectName: "t_card" }, P.dsurf, P.dline);
  s.addText("When can I carry unused leave into next year?", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.12, x: 7.9, y: 1.95, w: 4.2, h: 0.62, fontFace: BODY, fontSize: 14, color: P.ink, fill: { color: P.paper },
    line: { color: P.paper, width: 0 }, align: "left", valign: "middle", margin: [10, 10, 0, 0], objectName: "t_q",
  });
  text(s, "Up to 5 unused days carry over and must be used by 31 March. Anything beyond that expires.", {
    x: 7.9, y: 2.95, w: 4.2, h: 1.2, fontSize: 16, color: P.paper, objectName: "t_a",
  });
  cite(s, "leave-policy.pdf | 3", 7.9, 4.55, "t_cite", true);
  text(s, "Answered from 1 passage", { x: 7.9, y: 5.1, w: 4.2, h: 0.3, fontSize: 12, color: P.dmute, objectName: "t_meta" });

  auto(s, [
    [fx("t_title", "rise", 700), fx("t_sub", "rise", 700, 200), fx("t_tag", "fade", 600, 400)],
    [fx("t_card", "fade", 500)],
    [fx("t_q", "rise", 500)],
    [fx("t_a", "wipeTop", 1400)],
    [fx("t_cite", "fade", 400), fx("t_meta", "fade", 400, 100)],
  ]);
  note(s, "Open with the one-line promise: ask a question, get an answer, see the exact source. The card on the right plays the whole idea in five seconds.");
}

/* ================================================================== 2. Problem */
async function slide2() {
  const s = newSlide(P.paper);
  title(s, "The answers exist, but nobody can find them");
  const items = [
    ["LuFiles", "Knowledge is scattered", "Policies, contracts and handbooks live in different folders, drives and inboxes."],
    ["LuSearch", "Search finds files, not answers", "You still open six PDFs to learn how many days of leave you have."],
    ["LuLock", "Public chatbots are not an option", "Private files cannot go to a tool that nobody can audit or restrict."],
  ];
  const w = (CW - 0.7) / 3;
  const names = [];
  for (let i = 0; i < items.length; i++) {
    const x = X0 + i * (w + 0.35);
    const k = `p${i}`;
    panel(s, { x, y: 2.2, w, h: 3.4, objectName: k }, P.soft);
    const b = await badge(s, items[i][0], P.paper, P.ink, { x: x + 0.4, y: 2.6, d: 0.8, objectName: k + "_b" });
    text(s, items[i][1], { x: x + 0.4, y: 3.65, w: w - 0.8, h: 0.8, fontSize: 22, fontFace: DISPLAY, objectName: k + "_h" });
    text(s, items[i][2], { x: x + 0.4, y: 4.5, w: w - 0.8, h: 1.2, fontSize: 16, color: P.mute, objectName: k + "_t" });
    names.push([k, ...b, k + "_h", k + "_t"]);
  }
  auto(s, names.map((group) => group.map((n, j) => fx(n, "rise", 500, j * 40))));
  note(s, "Three problems in order: scattered knowledge, search that returns files, and the trust problem with public tools.");
}

/* ================================================================== 3. How it works */
async function slide3() {
  const s = newSlide(P.paper);
  title(s, "From upload to a cited answer in four steps");
  const steps = [
    ["LuUpload", "Upload", "PDF, Word, PowerPoint, Markdown, text and images."],
    ["LuLayers", "Index", "Files are split into passages and searched by keyword and by meaning."],
    ["LuMessageSquare", "Ask", "Plain questions. Only files you are allowed to open are searched."],
    ["LuQuote", "Check the source", "Each answer names its file and page. Hover a tag to read the passage."],
  ];
  const w = 2.45;
  const gap = (CW - 4 * w) / 3;
  const groups = [];
  for (let i = 0; i < steps.length; i++) {
    const x = X0 + i * (w + gap);
    const k = `f${i}`;
    const b = await badge(s, steps[i][0], P.paper, P.ink, { x, y: 2.5, d: 1.0, objectName: k + "_b" });
    text(s, `${i + 1}`, { x: x + 1.2, y: 2.62, w: 0.8, h: 0.7, fontFace: DISPLAY, fontSize: 40, color: P.line2, objectName: k + "_n" });
    text(s, steps[i][1], { x, y: 3.85, w, h: 0.5, fontSize: 22, fontFace: DISPLAY, objectName: k + "_h" });
    text(s, steps[i][2], { x, y: 4.45, w, h: 1.5, fontSize: 16, color: P.mute, objectName: k + "_t" });
    groups.push([...b.map((n) => fx(n, "fade", 450)), fx(k + "_n", "fade", 450), fx(k + "_h", "rise", 450, 80), fx(k + "_t", "rise", 450, 160)]);
  }
  auto(s, groups);
  note(s, "Walk left to right. The important point is step four: the answer always carries its source.");
}

/* ================================================================== prototype shell */
const NAV = [
  { key: "chat", label: "Chat", icon: "LuMessageSquare", slide: 5 },
  { key: "docs", label: "Documents", icon: "LuFileText", slide: 6 },
  { key: "audit", label: "Audit log", icon: "LuShieldCheck", slide: 7 },
  { key: "usage", label: "Usage", icon: "LuGauge", slide: 8 },
];
const WX = 0.6, WY = 0.45, WW = 12.13, WH = 6.35, SB = 2.5;
const MX = WX + SB + 0.4; // main content left
const MW = WW - SB - 0.8; // main content width

async function shell(s, active, heading) {
  panel(s, { x: WX, y: WY, w: WW, h: WH, objectName: "win" }, P.paper, P.line2);
  // sidebar: a square-cornered panel inside the rounded window, inset by the border
  s.addShape(pres.shapes.RECTANGLE, { x: WX + 0.02, y: WY + 0.12, w: SB - 0.02, h: WH - 0.24, fill: { color: P.soft }, line: { color: P.soft, width: 0 }, objectName: "sb" });
  s.addShape(pres.shapes.LINE, { x: WX + SB, y: WY + 0.12, w: 0, h: WH - 0.24, line: { color: P.line, width: 0.75 }, objectName: "sb_line" });
  text(s, "DocuTrust AI", { x: WX + 0.3, y: WY + 0.3, w: SB - 0.6, h: 0.4, fontFace: DISPLAY, fontSize: 20, objectName: "logo" });
  for (let i = 0; i < NAV.length; i++) {
    const n = NAV[i];
    const y = WY + 1.1 + i * 0.6;
    const on = n.key === active;
    s.addText(n.label, {
      shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: WX + 0.2, y, w: SB - 0.4, h: 0.5, fontFace: BODY, fontSize: 15, bold: on,
      color: P.ink, fill: { color: on ? P.line : P.soft }, line: { color: on ? P.line : P.soft, width: 0 }, align: "left", valign: "middle",
      margin: [46, 4, 0, 0], objectName: "nav_" + n.key,
    });
    s.addImage({ data: await icon(n.icon, P.ink), x: WX + 0.4, y: y + 0.14, w: 0.22, h: 0.22, objectName: "navi_" + n.key });
    link(s, "nav_" + n.key, n.slide);
    link(s, "navi_" + n.key, n.slide);
  }
  s.addText("Back to overview", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: WX + 0.2, y: WY + WH - 0.8, w: SB - 0.4, h: 0.5, fontFace: BODY, fontSize: 14, color: P.mute,
    fill: { color: P.soft }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: "nav_home",
  });
  link(s, "nav_home", 4);
  text(s, heading, { x: MX, y: WY + 0.3, w: MW - 2.4, h: 0.55, fontFace: DISPLAY, fontSize: 26, objectName: "heading" });
  text(s, "Sample data. Click to play the animations; use the sidebar to move between screens.", {
    x: WX, y: WY + WH + 0.12, w: WW, h: 0.3, fontSize: 12, color: P.mute, align: "center", objectName: "caption",
  });
}

/* ================================================================== 4. Prototype overview */
async function slide4() {
  const s = newSlide(P.soft);
  title(s, "Try the prototype");
  text(s, "Four screens from the product, built from the same layout and wording. Pick one, then click through it in slideshow mode.", {
    x: X0, y: 1.6, w: 9.5, h: 0.8, fontSize: 18, color: P.mute, objectName: "intro",
  });
  const tiles = [
    ["chat", "Chat", "Ask a question, watch the answer arrive, hover a source.", "LuMessageSquare", 5],
    ["docs", "Documents", "Upload a file and see it get indexed.", "LuFileText", 6],
    ["audit", "Audit log", "Every action is chained. Verify that nothing was edited.", "LuShieldCheck", 7],
    ["usage", "Usage", "Questions, files and storage against the workspace limits.", "LuGauge", 8],
  ];
  const w = (CW - 0.4) / 2;
  const h = 1.95;
  const groups = [];
  for (let i = 0; i < tiles.length; i++) {
    const [key, label, desc, ic, to] = tiles[i];
    const x = X0 + (i % 2) * (w + 0.4);
    const y = 2.75 + Math.floor(i / 2) * (h + 0.3);
    const k = "tile_" + key;
    s.addText("", { shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.14, x, y, w, h, fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, objectName: k });
    const b = await badge(s, ic, P.paper, P.ink, { x: x + 0.4, y: y + 0.45, d: 0.8, objectName: k + "_b" });
    text(s, label, { x: x + 1.5, y: y + 0.4, w: w - 1.9, h: 0.5, fontSize: 24, fontFace: DISPLAY, objectName: k + "_h" });
    text(s, desc, { x: x + 1.5, y: y + 0.98, w: w - 1.9, h: 0.8, fontSize: 15, color: P.mute, objectName: k + "_t" });
    // transparent hit area on top, so the whole tile is the link
    s.addText("", { shape: pres.shapes.RECTANGLE, x, y, w, h, fill: { color: P.paper, transparency: 100 }, line: { color: P.paper, width: 0, transparency: 100 }, objectName: k + "_hit" });
    link(s, k + "_hit", to);
    groups.push([k, ...b, k + "_h", k + "_t"].map((n, j) => fx(n, "rise", 450, j * 30)));
  }
  auto(s, [groups.flat().map((f, i) => ({ ...f, delay: i * 25 }))]);
  note(s, "Switch to slideshow mode. Each tile opens a screen; the sidebar inside the screens moves between them, and Back to overview returns here.");
}

/* ================================================================== 5. Prototype: chat */
async function slide5() {
  const s = newSlide(P.soft);
  await shell(s, "chat", "Leave questions");
  // question bubble (right)
  s.addText("How many days of annual leave do I get, and can I carry them over?", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.12, x: MX + MW - 6.9, y: WY + 1.05, w: 6.9, h: 0.62, fontFace: BODY, fontSize: 15, color: P.paper,
    fill: { color: P.ink }, line: { color: P.ink, width: 0 }, align: "left", valign: "middle", margin: [12, 12, 0, 0], objectName: "q",
  });
  // answer (full width, no bubble)
  text(s, "You get 20 days of annual leave each calendar year. Up to 5 unused days can be carried into the next year and expire on 31 March. Leave longer than 3 days needs your manager's approval at least two weeks ahead.", {
    x: MX, y: WY + 1.95, w: MW, h: 1.55, fontSize: 17, objectName: "a",
  });
  text(s, "Answered from 2 passages in 1.4 s, local model", { x: MX, y: WY + 3.5, w: 6, h: 0.3, fontSize: 12, color: P.mute, objectName: "meta" });
  const thumb = await icon("LuThumbsUp", P.mute);
  s.addImage({ data: thumb, x: MX, y: WY + 3.9, w: 0.22, h: 0.22, objectName: "thumb" });
  text(s, "Helpful", { x: MX + 0.32, y: WY + 3.9, w: 1.2, h: 0.25, fontSize: 12, color: P.mute, objectName: "thumb_t" });
  // source tags
  const cy = WY + 4.9;
  const w1 = cite(s, "leave-policy.pdf | 3", MX, cy, "chip1", false);
  cite(s, "hr-handbook.docx | 12", MX + w1 + 0.15, cy, "chip2", false);
  // guide popover above the first tag
  const pw = 5.5, ph = 1.7, py = cy - 0.12 - ph;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    rectRadius: 0.14, x: MX, y: py, w: pw, h: ph, fill: { color: P.paper }, line: { color: P.line2, width: 0.75 },
    shadow: { type: "outer", color: "000000", opacity: 0.16, blur: 10, offset: 3, angle: 90 }, objectName: "pop",
  });
  s.addShape(pres.shapes.ISOSCELES_TRIANGLE, { x: MX + 0.5, y: py + ph - 0.01, w: 0.24, h: 0.12, flipV: true, fill: { color: P.paper }, line: { color: P.paper, width: 0 }, objectName: "pop_arrow" });
  text(s, "leave-policy.pdf, page 3", { x: MX + 0.25, y: py + 0.16, w: pw - 0.5, h: 0.3, fontFace: MONO, fontSize: 12, bold: true, objectName: "pop_h" });
  s.addText(
    [
      { text: "Full-time employees receive " },
      { text: "20 days", options: { highlight: P.mark } },
      { text: " of " },
      { text: "annual leave", options: { highlight: P.mark } },
      { text: " each year. Up to 5 unused days may be " },
      { text: "carried over", options: { highlight: P.mark } },
      { text: " and must be used by 31 March." },
    ],
    { x: MX + 0.25, y: py + 0.52, w: pw - 0.5, h: 0.78, fontFace: BODY, fontSize: 14, color: P.ink, isTextBox: true, margin: 0, valign: "top", objectName: "pop_t" },
  );
  text(s, "Words from your question are marked. This is what the answer used.", { x: MX + 0.25, y: py + 1.34, w: pw - 0.5, h: 0.28, fontSize: 11, color: P.mute, objectName: "pop_n" });
  // composer
  s.addText("Ask about your documents", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.12, x: MX, y: WY + WH - 0.95, w: MW - 0.7, h: 0.55, fontFace: BODY, fontSize: 14, color: P.mute,
    fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, align: "left", valign: "middle", margin: [12, 12, 0, 0], objectName: "composer",
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.12, x: MX + MW - 0.55, y: WY + WH - 0.95, w: 0.55, h: 0.55, fill: { color: P.ink }, line: { color: P.ink, width: 0 }, objectName: "send" });
  s.addImage({ data: await icon("LuSend", P.paper), x: MX + MW - 0.4, y: WY + WH - 0.8, w: 0.25, h: 0.25, objectName: "send_i" });

  click(s, [[fx("q", "rise", 450)]]);
  click(s, [
    [fx("a", "wipeTop", 1800), fx("meta", "fade", 400, 1500)],
    [fx("thumb", "fade", 300), fx("thumb_t", "fade", 300), fx("chip1", "rise", 400, 100), fx("chip2", "rise", 400, 200)],
  ]);
  click(s, [[fx("pop", "fade", 300), fx("pop_arrow", "fade", 300), fx("pop_h", "fade", 300, 100), fx("pop_t", "fade", 300, 100), fx("pop_n", "fade", 300, 100)]]);
  note(s, "Click 1: the question. Click 2: the answer streams in, then the two source tags appear. Click 3: the guide a person sees when they hover a tag, with the words from their question marked in the passage the answer used.");
}

/* ================================================================== 6. Prototype: documents */
async function slide6() {
  const s = newSlide(P.soft);
  await shell(s, "docs", "Documents");
  s.addText("Upload", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: MX + MW - 1.5, y: WY + 0.3, w: 1.5, h: 0.5, fontFace: BODY, fontSize: 15, color: P.paper,
    fill: { color: P.ink }, line: { color: P.ink, width: 0 }, align: "center", valign: "middle", margin: 0, objectName: "upload_btn",
  });
  s.addText("Search documents", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: MX, y: WY + 1.05, w: MW, h: 0.5, fontFace: BODY, fontSize: 14, color: P.mute,
    fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, align: "left", valign: "middle", margin: [12, 12, 0, 0], objectName: "search",
  });
  // header row
  const cols = { name: MX + 0.9, size: MX + MW - 4.1, status: MX + MW - 2.3 };
  const hy = WY + 1.8;
  text(s, "Name", { x: cols.name, y: hy, w: 3, h: 0.3, fontSize: 13, color: P.mute, objectName: "h_name" });
  text(s, "Size", { x: cols.size, y: hy, w: 1.2, h: 0.3, fontSize: 13, color: P.mute, objectName: "h_size" });
  text(s, "Status", { x: cols.status, y: hy, w: 2, h: 0.3, fontSize: 13, color: P.mute, objectName: "h_status" });
  const rows = [
    ["PDF", "leave-policy.pdf", "214 KB"],
    ["DOCX", "onboarding-guide.docx", "88 KB"],
    ["PPTX", "q3-roadmap.pptx", "1.2 MB"],
    ["PDF", "vendor-contract.pdf", "640 KB"],
  ];
  const rh = 0.78;
  for (let i = 0; i < 3; i++) {
    const y = WY + 2.2 + i * rh;
    const k = "row" + i;
    s.addShape(pres.shapes.LINE, { x: MX, y, w: MW, h: 0, line: { color: P.line, width: 0.75 }, objectName: k + "_ln" });
    s.addText(rows[i][0], {
      shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x: MX, y: y + 0.22, w: 0.7, h: 0.34, fontFace: MONO, fontSize: 11, color: P.ink,
      fill: { color: P.soft }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: k + "_ext",
    });
    text(s, rows[i][1], { x: cols.name, y: y + 0.22, w: 3.8, h: 0.34, fontSize: 15, valign: "middle", objectName: k + "_name" });
    text(s, rows[i][2], { x: cols.size, y: y + 0.22, w: 1.4, h: 0.34, fontSize: 14, color: P.mute, valign: "middle", objectName: k + "_size" });
    {
      s.addText("Indexed", {
        shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x: cols.status, y: y + 0.2, w: 1.1, h: 0.38, fontFace: BODY, fontSize: 13, color: P.ok,
        fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: k + "_st",
      });
    }
  }
  // the new upload: row 3 with a progress bar that the Indexed tag then covers
  const y3 = WY + 2.2 + 3 * rh;
  s.addShape(pres.shapes.LINE, { x: MX, y: y3, w: MW, h: 0, line: { color: P.line, width: 0.75 }, objectName: "row3_ln" });
  s.addText("PDF", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x: MX, y: y3 + 0.22, w: 0.7, h: 0.34, fontFace: MONO, fontSize: 11, color: P.ink,
    fill: { color: P.soft }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: "row3_ext",
  });
  text(s, "vendor-contract.pdf", { x: cols.name, y: y3 + 0.22, w: 3.8, h: 0.34, fontSize: 15, valign: "middle", objectName: "row3_name" });
  text(s, "640 KB", { x: cols.size, y: y3 + 0.22, w: 1.4, h: 0.34, fontSize: 14, color: P.mute, valign: "middle", objectName: "row3_size" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.04, x: cols.status, y: y3 + 0.34, w: 1.1, h: 0.1, fill: { color: P.line }, line: { color: P.line, width: 0 }, objectName: "bar_track" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.04, x: cols.status, y: y3 + 0.34, w: 1.1, h: 0.1, fill: { color: P.ink }, line: { color: P.ink, width: 0 }, objectName: "bar_fill" });
  s.addText("Indexed", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x: cols.status, y: y3 + 0.2, w: 1.1, h: 0.38, fontFace: BODY, fontSize: 13, color: P.ok,
    fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: "row3_done",
  });
  s.addShape(pres.shapes.LINE, { x: MX, y: y3 + rh, w: MW, h: 0, line: { color: P.line, width: 0.75 }, objectName: "row_end" });
  text(s, "4 of 500 documents. Files are searched by keyword and by meaning, and only by people allowed to open them.", {
    x: MX, y: WY + 5.55, w: MW, h: 0.3, fontSize: 12, color: P.mute, objectName: "foot",
  });

  click(s, [
    [fx("row3_ln", "fade", 300), fx("row3_ext", "rise", 400), fx("row3_name", "rise", 400, 40), fx("row3_size", "rise", 400, 80), fx("bar_track", "fade", 400, 120)],
    [fx("bar_fill", "wipe", 1600)],
    [fx("row3_done", "fade", 350)],
  ]);
  note(s, "Click once: a new file appears, a progress bar fills while the server reads and indexes it, then the status becomes Indexed. From this moment questions can use it.");
}

/* ================================================================== 7. Prototype: audit log */
async function slide7() {
  const s = newSlide(P.soft);
  await shell(s, "audit", "Audit log");
  s.addText("Verify chain", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: MX + MW - 1.9, y: WY + 0.3, w: 1.9, h: 0.5, fontFace: BODY, fontSize: 15, color: P.ink,
    fill: { color: P.paper }, line: { color: P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: "verify_btn",
  });
  const cx = { seq: MX, time: MX + 0.8, actor: MX + 2.3, event: MX + 4.3, object: MX + 6.6 };
  const hy = WY + 1.2;
  [["seq", "No."], ["time", "Time"], ["actor", "Person"], ["event", "Action"], ["object", "Object"]].forEach(([k, label]) =>
    text(s, label, { x: cx[k], y: hy, w: 2.2, h: 0.3, fontSize: 13, color: P.mute, objectName: "ah_" + k }),
  );
  const rows = [
    ["41", "09:12:04", "Amina R.", "document.upload", "leave-policy.pdf"],
    ["42", "09:14:37", "Bilal K.", "chat.question", "Leave questions"],
    ["43", "09:15:02", "Amina R.", "member.invite", "sara@example.com"],
    ["44", "09:21:48", "Sara T.", "document.search", "travel policy"],
    ["45", "09:30:11", "Bilal K.", "document.share", "q3-roadmap.pptx"],
    ["46", "09:42:19", "Amina R.", "audit.verify", "chain"],
  ];
  const rh = 0.56;
  const seq = [];
  rows.forEach((r, i) => {
    const y = WY + 1.6 + i * rh;
    const k = "ar" + i;
    s.addShape(pres.shapes.LINE, { x: MX, y, w: MW, h: 0, line: { color: P.line, width: 0.75 }, objectName: k + "_ln" });
    const names = [k + "_ln"];
    ["seq", "time", "actor", "event", "object"].forEach((c, j) => {
      const mono = c === "seq" || c === "time" || c === "event";
      text(s, r[j], { x: cx[c], y: y + 0.12, w: 2.25, h: 0.32, fontSize: mono ? 13 : 14, fontFace: mono ? MONO : BODY, color: c === "seq" ? P.mute : P.ink, valign: "middle", objectName: `${k}_${c}` });
      names.push(`${k}_${c}`);
    });
    seq.push(names.map((n, j) => fx(n, "fade", 300, j * 20)));
  });
  s.addShape(pres.shapes.LINE, { x: MX, y: WY + 1.6 + rows.length * rh, w: MW, h: 0, line: { color: P.line, width: 0.75 }, objectName: "a_end" });
  // verification result
  const vy = WY + 5.25;
  s.addText("Chain verified. 46 events checked, none edited.   Head hash a3f9 07c2 91de c21e", {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.1, x: MX, y: vy, w: MW, h: 0.6, fontFace: BODY, fontSize: 14, color: P.ok, bold: true,
    fill: { color: P.paper }, line: { color: P.ok, width: 1 }, align: "left", valign: "middle", margin: [46, 8, 0, 0], objectName: "verified",
  });
  s.addImage({ data: await icon("LuShieldCheck", P.ok), x: MX + 0.2, y: vy + 0.17, w: 0.26, h: 0.26, objectName: "verified_i" });
  click(s, seq);
  click(s, [[fx("verified", "fade", 400), fx("verified_i", "fade", 400)]]);
  note(s, "Click 1: the log fills in, one event at a time. Click 2: verifying recomputes every hash. If anyone had edited a past event, the chain would break at that line and the check would say so.");
}

/* ================================================================== 8. Prototype: usage */
async function slide8() {
  const s = newSlide(P.soft);
  await shell(s, "usage", "Usage");
  const meters = [
    ["Questions today", "18 of 100", 0.18],
    ["Documents", "4 of 500", 0.008],
    ["Storage", "2.1 MB of 500 MB", 0.004],
    ["Members", "4 of 25", 0.16],
  ];
  const groups = [];
  meters.forEach(([label, value, frac], i) => {
    const y = WY + 1.2 + i * 0.85;
    const k = "m" + i;
    text(s, label, { x: MX, y, w: 4, h: 0.32, fontSize: 16, objectName: k + "_l" });
    text(s, value, { x: MX + MW - 3.5, y, w: 3.5, h: 0.32, fontSize: 15, color: P.mute, align: "right", fontFace: MONO, objectName: k + "_v" });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.05, x: MX, y: y + 0.42, w: MW, h: 0.12, fill: { color: P.line }, line: { color: P.line, width: 0 }, objectName: k + "_t" });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.05, x: MX, y: y + 0.42, w: Math.max(MW * frac, 0.12), h: 0.12, fill: { color: P.ink }, line: { color: P.ink, width: 0 }, objectName: k + "_f" });
    groups.push([fx(k + "_l", "fade", 300), fx(k + "_v", "fade", 300), fx(k + "_t", "fade", 300), fx(k + "_f", "wipe", 800, 150)]);
  });
  // two stat cards
  const stats = [["1.4 s", "Median time to the first answer"], ["11 of 12", "Answers rated helpful this week"]];
  stats.forEach(([big, small], i) => {
    const w = (MW - 0.3) / 2;
    const x = MX + i * (w + 0.3);
    const y = WY + 4.7;
    const k = "st" + i;
    panel(s, { x, y, w, h: 1.1, objectName: k }, P.paper, P.line2);
    text(s, big, { x: x + 0.3, y: y + 0.18, w: 2.0, h: 0.7, fontFace: DISPLAY, fontSize: 32, valign: "middle", objectName: k + "_b" });
    text(s, small, { x: x + 2.15, y: y + 0.18, w: w - 2.4, h: 0.7, fontSize: 14, color: P.mute, valign: "middle", objectName: k + "_s" });
    groups.push([fx(k, "fade", 350), fx(k + "_b", "fade", 350), fx(k + "_s", "fade", 350)]);
  });
  auto(s, groups);
  note(s, "Limits keep a workspace predictable: questions per day, documents, storage and members. The numbers on this screen are sample data.");
}

/* ================================================================== 9. Trust */
async function slide9() {
  const s = newSlide(P.paper);
  title(s, "Built so an administrator can trust it");
  const cards = [
    ["LuUsers", "Roles decide who sees what", "Owner, Admin, Manager and Member. Each file is open to a department, a role or named people."],
    ["LuLock", "Workspaces are sealed", "45 attempts across search, download, edit and chat in our isolation test. None reached another workspace."],
    ["LuScrollText", "Every action is logged", "Events are chained by hash. Editing the past breaks the chain, and verification shows where."],
    ["LuBan", "Sensitive content is caught", "Card numbers, keys and ID numbers are flagged, and repeated violations freeze an account."],
  ];
  const w = (CW - 0.4) / 2;
  const h = 2.05;
  const groups = [];
  for (let i = 0; i < cards.length; i++) {
    const x = X0 + (i % 2) * (w + 0.4);
    const y = 2.0 + Math.floor(i / 2) * (h + 0.3);
    const k = "tr" + i;
    panel(s, { x, y, w, h, objectName: k }, P.soft);
    const b = await badge(s, cards[i][0], P.paper, P.ink, { x: x + 0.35, y: y + 0.4, d: 0.75, objectName: k + "_b" });
    text(s, cards[i][1], { x: x + 1.4, y: y + 0.3, w: w - 1.75, h: 0.45, fontSize: 20, fontFace: DISPLAY, objectName: k + "_h" });
    text(s, cards[i][2], { x: x + 1.4, y: y + 0.85, w: w - 1.75, h: 1.0, fontSize: 14, color: P.mute, objectName: k + "_t" });
    groups.push([k, ...b, k + "_h", k + "_t"].map((n, j) => fx(n, "rise", 450, j * 40)));
  }
  auto(s, groups);
  note(s, "The isolation figure comes from our own test on synthetic data: 45 deliberate attempts to read, change or search another workspace's files, 0 succeeded.");
}

/* ================================================================== 10. Beyond Q&A */
async function slide10() {
  const s = newSlide(P.paper);
  title(s, "More than answers: it helps the team run");
  const cols = [
    ["LuCalendarCheck", "A chat that books the meeting", "In a team room, the assistant notices when people settle on a time, then adds it to the calendar and emails the invitees."],
    ["LuQrCode", "Attendance by QR", "A daily code on the office screen. Absences are counted in business days, and repeated absences add strikes."],
    ["LuFilePen", "Forms and letters", "Ask for a leave request or a letter. It drafts it from the policy and exports a Word file."],
  ];
  const w = (CW - 0.7) / 3;
  const groups = [];
  for (let i = 0; i < cols.length; i++) {
    const x = X0 + i * (w + 0.35);
    const k = "b" + i;
    panel(s, { x, y: 2.2, w, h: 3.5, objectName: k }, P.soft);
    const b = await badge(s, cols[i][0], P.paper, P.ink, { x: x + 0.4, y: 2.6, d: 0.8, objectName: k + "_b" });
    text(s, cols[i][1], { x: x + 0.4, y: 3.65, w: w - 0.8, h: 0.85, fontSize: 21, fontFace: DISPLAY, objectName: k + "_h" });
    text(s, cols[i][2], { x: x + 0.4, y: 4.55, w: w - 0.8, h: 1.2, fontSize: 14, color: P.mute, objectName: k + "_t" });
    groups.push([k, ...b, k + "_h", k + "_t"].map((n, j) => fx(n, "rise", 450, j * 40)));
  }
  auto(s, groups);
  note(s, "These are the features that make it a workplace tool rather than a search box. Detection of meetings and moderation uses fixed rules, so behaviour is predictable.");
}

/* ================================================================== 11. Architecture */
async function slide11() {
  const s = newSlide(P.paper);
  title(s, "Two Vercel projects and one database");
  const bw = 2.45, bh = 1.25, y = 2.7;
  const gap = (CW - 4 * bw) / 3;
  const boxes = [
    ["Browser", "Pages and the chat"],
    ["Website", "Vercel. Next.js"],
    ["API", "Vercel. Django"],
    ["Database", "Neon Postgres"],
  ];
  const groups = [];
  const arrows = [];
  boxes.forEach(([h1, h2], i) => {
    const x = X0 + i * (bw + gap);
    const k = "ar" + i;
    const dark = i === 2;
    s.addText([{ text: h1, options: { fontFace: DISPLAY, fontSize: 22, breakLine: true } }, { text: h2, options: { fontFace: BODY, fontSize: 14 } }], {
      shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.14, x, y, w: bw, h: bh, color: dark ? P.paper : P.ink, fill: { color: dark ? P.ink : P.soft },
      line: { color: dark ? P.ink : P.line2, width: 0.75 }, align: "center", valign: "middle", margin: 0, objectName: k,
    });
    groups.push([fx(k, "rise", 450)]);
    if (i < 3) {
      const ax = x + bw + 0.12;
      s.addShape(pres.shapes.LINE, { x: ax, y: y + bh / 2, w: gap - 0.24, h: 0, line: { color: P.ink, width: 1.5, endArrowType: "triangle" }, objectName: "arrow" + i });
      groups.push([fx("arrow" + i, "wipe", 350)]);
    }
  });
  // models under the API
  const mx = X0 + 2 * (bw + gap);
  s.addText([{ text: "Models", options: { fontFace: DISPLAY, fontSize: 20, breakLine: true } }, { text: "Local Ollama or a cloud model", options: { fontFace: BODY, fontSize: 14 } }], {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.14, x: mx, y: 4.85, w: bw, h: 1.1, color: P.ink, fill: { color: P.paper }, line: { color: P.line2, width: 0.75 },
    align: "center", valign: "middle", margin: 0, objectName: "models",
  });
  s.addShape(pres.shapes.LINE, { x: mx + bw / 2, y: y + bh + 0.1, w: 0, h: 4.85 - (y + bh) - 0.2, line: { color: P.ink, width: 1.5, endArrowType: "triangle" }, objectName: "arrow_m" });
  groups.push([fx("arrow_m", "fade", 350), fx("models", "rise", 450, 150)]);
  text(s, "The website forwards /api/workspace to the API, so sign-in cookies belong to one site. Accounts, files, the search index and the audit log all live in the one database.", {
    x: X0, y: 4.85, w: 5.8, h: 1.2, fontSize: 15, color: P.mute, objectName: "arch_note",
  });
  groups.push([fx("arch_note", "fade", 500)]);
  auto(s, groups);
  note(s, "Deployment is deliberately small. The same code also runs on a plain server with the included Dockerfile.");
}

/* ================================================================== 12. What we have checked */
async function slide12() {
  const s = newSlide(P.paper);
  title(s, "What we have checked so far");
  const stats = [
    ["0 of 45", "cross-workspace attempts that got through"],
    ["180", "chat messages sorted into the right action"],
    ["80", "moderation messages, no misses and no false alarms"],
    ["72", "person-months of attendance counted correctly"],
  ];
  const w = (CW - 0.9) / 4;
  const groups = [];
  stats.forEach(([big, small], i) => {
    const x = X0 + i * (w + 0.3);
    const k = "ck" + i;
    panel(s, { x, y: 2.3, w, h: 2.9, objectName: k }, P.soft);
    text(s, big, { x: x + 0.3, y: 2.65, w: w - 0.6, h: 0.9, fontFace: DISPLAY, fontSize: 40, objectName: k + "_b" });
    text(s, small, { x: x + 0.3, y: 3.75, w: w - 0.6, h: 1.2, fontSize: 15, color: P.mute, objectName: k + "_s" });
    groups.push([k, k + "_b", k + "_s"].map((n, j) => fx(n, "rise", 450, j * 40)));
  });
  text(s, "Results come from synthetic documents and template-written messages, produced by a seeded generator in the repository. Rules, not a language model, do the sorting. A human-written test set and a user study are next.", {
    x: X0, y: 5.6, w: CW, h: 0.9, fontSize: 14, color: P.mute, objectName: "ck_note",
  });
  groups.push([fx("ck_note", "fade", 500)]);
  auto(s, groups);
  note(s, "Be direct about the limits: these are checks on our own generated data. They show the logic works as designed, not how it performs on real company files.");
}

/* ================================================================== 13. Roadmap */
async function slide13() {
  const s = newSlide(P.paper);
  title(s, "Where it goes next");
  const cols = [
    ["Working now", ["Cited answers with hover guides", "Roles, workspaces and sharing", "Audit log with chain check", "Meeting assistant and QR attendance", "Usage limits and re-indexing"]],
    ["Next", ["Human-written test set", "User study with the SUS score", "Background indexing for large files", "OCR in the hosted build"]],
    ["Later", ["Direct-to-storage uploads for 50 MB files", "Single sign-on", "Mobile check-in"]],
  ];
  const w = (CW - 0.7) / 3;
  const groups = [];
  cols.forEach(([head, items], i) => {
    const x = X0 + i * (w + 0.35);
    const k = "rd" + i;
    const first = i === 0;
    panel(s, { x, y: 2.1, w, h: 4.1, objectName: k }, first ? P.ink : P.soft);
    text(s, head, { x: x + 0.4, y: 2.45, w: w - 0.8, h: 0.5, fontSize: 24, fontFace: DISPLAY, color: first ? P.paper : P.ink, objectName: k + "_h" });
    const runs = items.map((it, j) => ({ text: it, options: { bullet: true, breakLine: j < items.length - 1, paraSpaceAfter: 8 } }));
    text(s, runs, { x: x + 0.4, y: 3.2, w: w - 0.8, h: 2.8, fontSize: 15, color: first ? P.paper : P.ink, objectName: k + "_t" });
    groups.push([k, k + "_h", k + "_t"].map((n, j) => fx(n, "rise", 450, j * 50)));
  });
  auto(s, groups);
  note(s, "Left column is what the prototype just showed. The middle column is what we need before calling it ready for customers.");
}

/* ================================================================== 14. Close */
async function slide14() {
  const s = newSlide(P.dark);
  text(s, "See it with your own files", { x: X0, y: 1.7, w: 11.5, h: 1.2, fontFace: DISPLAY, fontSize: 54, color: P.paper, objectName: "c_title" });
  const steps = [["1", "Create a workspace"], ["2", "Upload a policy"], ["3", "Ask a question"]];
  const names = [];
  steps.forEach(([n, label], i) => {
    const y = 3.7 + i * 0.8;
    s.addText(n, {
      shape: pres.shapes.OVAL, x: X0, y, w: 0.5, h: 0.5, fontFace: BODY, fontSize: 16, color: P.ink, fill: { color: P.paper }, line: { color: P.paper, width: 0 },
      align: "center", valign: "middle", margin: 0, objectName: `c_n${i}`,
    });
    text(s, label, { x: X0 + 0.8, y: y + 0.05, w: 5, h: 0.4, fontSize: 20, color: P.paper, valign: "middle", objectName: `c_s${i}` });
    names.push([fx(`c_n${i}`, "rise", 400), fx(`c_s${i}`, "rise", 400, 60)]);
  });
  cite(s, "leave-policy.pdf | 3", 8.6, 3.75, "c_cite", true);
  text(s, "Every answer has a source.", { x: 8.6, y: 4.3, w: 3.4, h: 0.5, fontSize: 16, color: P.dmute, objectName: "c_line" });
  auto(s, [[fx("c_title", "rise", 700)], ...names, [fx("c_cite", "fade", 400), fx("c_line", "fade", 400, 100)]]);
  note(s, "Close on the action: a workspace takes a minute to create, and the first question can be asked as soon as one file is indexed.");
}

/* ================================================================== XML patching: animations, transitions, links */
const SET_VIS = (id, spid) =>
  `<p:set><p:cBhvr><p:cTn id="${id}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="${spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>`;

const PRESET = {
  fade: { id: 10, sub: 0, filter: "fade" },
  wipe: { id: 22, sub: 8, filter: "wipe(left)" },
  wipeTop: { id: 22, sub: 1, filter: "wipe(up)" },
  rise: { id: 42, sub: 0, filter: "fade", move: true },
};

function timingXml(info, ids, withText) {
  let n = 2;
  const next = () => ++n;
  const build = [];
  const unknown = [];
  const effectXml = (f, nodeType) => {
    const spid = ids[f.n];
    if (!spid) {
      unknown.push(f.n);
      return "";
    }
    const pr = PRESET[f.t];
    const cid = next();
    const setId = next();
    const aid = next();
    const tgt = `<p:tgtEl><p:spTgt spid="${spid}"/></p:tgtEl>`;
    const grp = withText.has(spid) ? ' grpId="0"' : "";
    if (withText.has(spid)) build.push(spid);
    let body = SET_VIS(setId, spid) + `<p:animEffect transition="in" filter="${pr.filter}"><p:cBhvr><p:cTn id="${aid}" dur="${f.dur}"/>${tgt}</p:cBhvr></p:animEffect>`;
    if (pr.move) {
      const mid = next();
      body += `<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="${mid}" dur="${f.dur}" fill="hold"/>${tgt}<p:attrNameLst><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="#ppt_y+.03"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_y"/></p:val></p:tav></p:tavLst></p:anim>`;
    }
    return `<p:par><p:cTn id="${cid}" presetID="${pr.id}" presetClass="entr" presetSubtype="${pr.sub}" fill="hold"${grp} nodeType="${nodeType}"><p:stCondLst><p:cond delay="${f.delay}"/></p:stCondLst><p:childTnLst>${body}</p:childTnLst></p:cTn></p:par>`;
  };
  const groups = info.groups.map((g) => {
    const outer = next();
    const inner = next();
    let t = 0;
    const steps = g.steps
      .map((step, si) => {
        const sid = next();
        const effs = step
          .map((f, ei) => effectXml(f, ei === 0 ? (si === 0 && g.start === "click" ? "clickEffect" : "afterEffect") : "withEffect"))
          .join("");
        const dur = Math.max(...step.map((f) => f.delay + f.dur));
        const xml = `<p:par><p:cTn id="${sid}" fill="hold"><p:stCondLst><p:cond delay="${t}"/></p:stCondLst><p:childTnLst>${effs}</p:childTnLst></p:cTn></p:par>`;
        t += dur;
        return xml;
      })
      .join("");
    const start = g.start === "auto" ? '<p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>' : '<p:cond delay="indefinite"/>';
    return `<p:par><p:cTn id="${outer}" fill="hold"><p:stCondLst>${start}</p:stCondLst><p:childTnLst><p:par><p:cTn id="${inner}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>${steps}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>`;
  });
  if (unknown.length) throw new Error("Unknown shape names in animation: " + [...new Set(unknown)].join(", "));
  const bld = [...new Set(build)].map((spid) => `<p:bldP spid="${spid}" grpId="0" animBg="1"/>`).join("");
  return (
    `<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>` +
    `<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>${groups.join("")}</p:childTnLst></p:cTn>` +
    `<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>` +
    `<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>` +
    `</p:childTnLst></p:cTn></p:par></p:tnLst>${bld ? `<p:bldLst>${bld}</p:bldLst>` : ""}</p:timing>`
  );
}

async function patch() {
  const zip = await JSZip.loadAsync(fs.readFileSync(OUT), { createFolders: false });
  for (const [num, info] of Object.entries(slidesInfo)) {
    const file = `ppt/slides/slide${num}.xml`;
    let xml = await zip.file(file).async("string");
    // name -> id, and which shapes carry text (those need a build entry)
    const ids = {};
    for (const m of xml.matchAll(/<p:cNvPr id="(\d+)" name="([^"]*)"/g)) ids[m[2]] = m[1];
    const withText = new Set();
    for (const m of xml.matchAll(/<p:sp>[\s\S]*?<\/p:sp>/g)) {
      const id = (m[0].match(/<p:cNvPr id="(\d+)"/) || [])[1];
      if (id && /<a:t>[^<]+<\/a:t>/.test(m[0])) withText.add(id);
    }
    // links: a slide-jump on the shape itself
    if (info.links.length) {
      const relsFile = `ppt/slides/_rels/slide${num}.xml.rels`;
      let rels = await zip.file(relsFile).async("string");
      info.links.forEach((l, i) => {
        const rid = `rIdJump${i + 1}`;
        rels = rels.replace("</Relationships>", `<Relationship Id="${rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slide${l.to}.xml"/></Relationships>`);
        const id = ids[l.name];
        if (!id) throw new Error(`link target ${l.name} missing on slide ${num}`);
        const re = new RegExp(`<p:cNvPr id="${id}" name="[^"]*"[^>]*?(/?)>`);
        const hl = `<a:hlinkClick r:id="${rid}" action="ppaction://hlinksldjump" tooltip="Go to slide ${l.to}"/>`;
        xml = xml.replace(re, (all, self) => (self ? all.slice(0, -2) + ">" + hl + "</p:cNvPr>" : all + hl));
      });
      zip.file(relsFile, rels);
    }
    const transition = `<p:transition spd="med"><p:fade/></p:transition>`;
    const timing = info.groups.length ? timingXml(info, ids, withText) : "";
    if (!xml.includes("</p:clrMapOvr>")) throw new Error("slide has no clrMapOvr");
    xml = xml.replace("</p:clrMapOvr>", `</p:clrMapOvr>${transition}${timing}`);
    zip.file(file, xml);
  }
  // Drop the empty folder entries pptxgenjs writes; some cloud viewers refuse files that contain them
  const clean = new JSZip();
  for (const [name, entry] of Object.entries(zip.files)) if (!entry.dir) clean.file(name, await entry.async("nodebuffer"), { createFolders: false });
  const buf = await clean.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
  fs.writeFileSync(OUT, buf);
}

(async () => {
  await slide1(); await slide2(); await slide3(); await slide4(); await slide5(); await slide6(); await slide7();
  await slide8(); await slide9(); await slide10(); await slide11(); await slide12(); await slide13(); await slide14();
  await pres.writeFile({ fileName: OUT });
  await patch();
  try { fs.unlinkSync(path.join(__dirname, ".rows.json")); } catch (e) { /* none */ }
  console.log("wrote", OUT, "with", slideNo, "slides");
})();
