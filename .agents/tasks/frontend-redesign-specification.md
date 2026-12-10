# Frontend redesign investigation and implementation specification

## Summary answer

DocuTrust AI already has a Next.js 16 App Router frontend in `/data/FYP/web`; this is a redesign and completion task, not a migration from another frontend framework. The current code already covers the main public site, authentication flows, workspace shell, AI chat, document upload/search/access, cross-company sharing, forms and letters, attendance with QR and strikes, people/departments/roles, team chat, notes, announcements, audit verification, AI settings, usage, account export, theme switching, public Roman Urdu copy, global search, reduced-motion handling, and responsive layouts.

The redesign should therefore preserve the existing Django contracts and behavior while replacing or refining the visual system, navigation, content hierarchy, motion choreography, responsive composition, and missing states. The largest current gaps relevant to the requested brief are that `/demo/` is not a route even though the landing page contains sample demos, `/contact/` is currently informational rather than a working early-access form, the forgot-password page explicitly says reset links are not switched on even though the backend endpoint exists, language switching is limited to the public landing page, and there are no dedicated global notification center, onboarding flow, keyboard-shortcut help screen, `error.tsx`, `not-found.tsx`, or route-level loading UI. These should be handled as frontend work only when an existing backend contract supports them; new backend behavior must be marked as requiring backend work rather than invented.

The project rules require a restrained monochrome “records room” visual language: two neutral themes, no gradients/glows/glass/neon/purple, local fonts and assets, short copy, transform/opacity motion, and full `prefers-reduced-motion` support. The requested visual richness should come from layered information design, purposeful page transitions, source/citation interactions, responsive composition, charts, progressive disclosure, and carefully staged motion, not from decorative effects that conflict with `web/DESIGN.md`.

---

## Standalone copy-paste prompt for the frontend coding agent

You are redesigning the entire DocuTrust AI frontend in `/data/FYP/web`. Work only in the frontend unless a backend contract is demonstrably missing. Do not replace the Django API, change database behavior, weaken authorization, expose provider credentials, or invent working backend features. The result must remain a Next.js 16 App Router application using React 19, TypeScript, Tailwind CSS 4, GSAP, Lenis only for the public website, `next-themes`, local fonts, and the existing first-party API proxy.

### 1. Non-negotiable product and engineering constraints

1. Preserve all existing API paths, HTTP methods, request bodies, response shapes, cookies, upload behavior, SSE streaming behavior, download behavior, error statuses, and capability checks. Treat the Django server as authoritative for authentication, authorization, workspace isolation, limits, provider routing, document access, and audit records.
2. Do not add secrets to the browser bundle. Gemini, hosted-provider, SMTP, calendar, origin-verification, Django, database, and storage credentials remain server-side. Do not read or render `.env.local`, `.env`, or secret values in the UI.
3. Keep the browser talking to the site origin. Continue using `/data/FYP/web/src/proxy.ts` to rewrite `/api/workspace/*` to `DJANGO_API_URL` and add the server-only origin verification headers. Do not make production browser calls directly to a separate Django origin. Leave `NEXT_PUBLIC_WORKSPACE_API_URL` unset in production unless the deployment design explicitly changes.
4. Preserve the anti-forgery request header and `credentials: "include"` behavior in `/data/FYP/web/src/lib/workspace-api.ts`. If the API client is improved, keep automatic access-token refresh, abort support, upload progress, SSE parsing, CSV/file downloads, and the existing error semantics.
5. Do not present sample data, fake counts, fake testimonials, fake uptime, or planned features as live product data. Public examples must be visibly labelled sample data. Workspace numbers must come from the API or display an honest loading/empty state.
6. Use the existing project terminology: “workspace”, “documents”, “AI chat”, “team chat”, “shared with me”, “activity”, “people and roles”, “forms and letters”, “attendance”, “AI settings”, and “usage”. Do not silently rename backend concepts in a way that makes the FYP demonstration harder to explain.
7. Do not reintroduce proposal-only features that the current project deliberately removed. In particular, do not advertise live meeting/calendar/email automation, OCR availability, PowerPoint/image support, daily attendance codes, QR security, paid billing, multi-tenant administration, or team-chat AI as universally working unless the UI reads the real backend capability/configuration and labels unavailable or planned behavior accurately. The backend currently exposes some of these capabilities in specific environments; the UI must reflect actual API responses and configuration.
8. Preserve accessibility: semantic landmarks, visible keyboard focus, labelled controls, correct `htmlFor`/`id` pairs, keyboard-operable dialogs and tabs, `aria-live` for streaming/status updates, no hover-only information, text alternatives for charts and QR, and a skip link. Never make content depend on animation.
9. Support 360px and wider. Use the existing Tailwind responsive conventions: base mobile, `sm` around 640px, `md` around 768px, `lg` around 1024px, `xl` around 1280px, and `2xl` for wide displays. Use container queries where a component’s own width matters, as the current documents table does.
10. Run the actual project checks after each coherent slice: from `/data/FYP/web`, `npm run lint` and `npm run build`. Do not add a test framework without a reason; use the existing lint/build checks and add focused tests only if the project’s test setup is extended deliberately. For API behavior, rely on existing backend tests and do not replace them with frontend mocks.

### 2. Visual direction and design tokens

Retain and refine the “records room” identity from `/data/FYP/web/DESIGN.md` and `/data/FYP/web/src/app/globals.css`.

- Default theme: liquid black/dark. Alternate theme: white/light. A theme switcher is required in the public header, auth pages, and workspace header. Preserve the before-first-paint theme restoration in `/data/FYP/web/src/app/layout.tsx`. If a system option is added, mark it as a frontend preference and make sure it does not break the current two-theme token contract.
- Use the existing neutral tokens: `bg-bg`, `bg-deep`, `bg-surface`, `bg-raised`, `bg-hover`, `border-line`, `border-line-strong`, `text-ink`, `text-ink-2`, `text-ink-3`, `text-ok`, `text-danger`, `bg-danger-soft`, and `bg-mark`.
- Keep the signature citation treatment `.cite` for source names, pages, and chunk references. Use citations only when a source is actually named. Do not turn every label into a badge.
- Keep the local Geist, Geist Mono, and Newsreader font setup in `/data/FYP/web/src/app/layout.tsx` and `/data/FYP/web/src/app/fonts/`. Do not add a CDN font.
- Keep controls at roughly 10px radius, cards at 16px, windows/modals at 18–20px, tags/keycaps at 6px. Use a 4px spacing rhythm and a restrained hairline system.
- No gradients, glow, neon, coloured blurred shadows, glassmorphism, purple palette, emoji labels, fake status dots, decorative sparkle, or gradient text. Do not use an accent colour that conflicts with the existing monochrome rule.
- Use one rich element per screen: for example, the live cited answer frame on the landing page, the source panel in AI chat, the document detail panel, the attendance calendar, or the audit-chain verification result.
- Typography should explain hierarchy without small uppercase labels or wide tracking. Page titles use the existing serif display treatment; dense interface text uses Geist; IDs, hashes, times, model names, and citations use Geist Mono.

### 3. Motion system

Keep animation sophisticated but quiet, deterministic, and optional.

- Content must be fully readable at rest. Entrances may use 8–16px translation plus opacity over 300–700ms with the existing soft easing.
- Animate transform, opacity, colours, and carefully controlled `grid-template-rows` for disclosure. Do not animate layout dimensions, margins, large blurs, or continuously moving decoration.
- Preserve `useReducedMotion()` and GSAP `matchMedia()` checks. Every GSAP animation must be scoped with `useGSAP`; every CSS animation must collapse under `prefers-reduced-motion: reduce`.
- No looping motion except a loading spinner. The WebGL contour field in `/data/FYP/web/src/components/field/LiquidField.tsx` remains decorative, hidden from assistive technology, paused offscreen, and absent if WebGL 2 is unavailable.
- Use the existing liquid theme transition and public route transition only where they improve orientation. Workspace tab changes must remain quick and should not trap the user behind a transition.
- Streaming answers must update an `aria-live="polite"` region. Never animate each token in a way that makes screen readers or text selection unreliable.
- Motion examples: stagger a dashboard’s real cards after data loads; slide a source drawer from the selected citation; animate an audit verification check through loaded rows; reveal a mobile sheet with opacity/transform; animate a tab marker; do not add parallax, autoplay carousels, or attention-seeking loops.

### 4. Application shell, navigation, and global behavior

Refine `/data/FYP/web/src/components/workspace/Shell.tsx`, `/data/FYP/web/src/components/workspace/ui.tsx`, `/data/FYP/web/src/components/workspace/WorkspaceContext.tsx`, `/data/FYP/web/src/components/workspace/WorkspaceSearch.tsx`, and the route group layouts rather than bypassing them.

- Public shell: sticky header with logo, section links, search/command palette, language switcher, theme switcher, sign-in/create-account or current-user/workspace actions, and a mobile menu. Keep the existing section navigation and footer links, but make the menu hierarchy clearer and add the requested public pages.
- Auth shell: preserve the records-room visual, but make the form the clear primary task on mobile and desktop. Keep theme control, privacy/terms links, consistent error placement, password visibility affordance if added, and a clear “where you are” step for invitation/reset flows.
- Workspace shell: retain desktop sidebar collapse, mobile drawer, account/sign-out control, search field, theme control, connection error banner, and capability-driven navigation. Group navigation into “Work”, “Write”, and “Manage” or a similarly plain structure without hiding pages the current user is permitted to use.
- Navigation visibility must continue to derive from `boot.capabilities` and workspace kind. Do not use role-name checks in the client to grant access. Hidden navigation is only a convenience; every API call must still handle 401, 403, 404, 409, 429, and offline errors.
- Add a notifications surface only as a frontend presentation of events already known to the current session, API responses, upload/indexing state, chat completion/failure, announcements, and team unread counts. If persistent server notifications are desired, mark them “requires backend work”; do not fabricate a notification endpoint.
- Preserve Ctrl/Cmd+K and the existing command palette. Add `/` only where it does not steal focus from an input. Include pages, documents, notes, announcements, quick actions, theme, sign-out, and permitted content results. Keep arrow-key navigation, Enter, Escape, focus return, and a result count.
- Add a keyboard-shortcuts help entry and a compact modal listing real shortcuts: Ctrl/Cmd+K search, Escape close, arrow keys/Enter palette navigation, and any implemented route-specific shortcut. Do not list shortcuts that do not exist.
- Add a first-run onboarding surface driven by actual empty states and local storage, not fake backend records. It can guide a new user through profile, upload, ask, and activity verification. It must be dismissible, never block the workspace, and never claim an upload or answer exists before it does.
- Show a global offline/connection state when requests fail with status 0. Offer retry and preserve already loaded data. Do not clear the whole workspace for a temporary failure.

### 5. Public pages and realistic product content

Preserve the existing public route group under `/data/FYP/web/src/app/(site)/` and its component patterns under `/data/FYP/web/src/components/landing/`, `/components/legal/`, `/components/site/`, `/components/tour/`, and `/components/search/`.

#### `/`

Redesign the product landing page as a polished product stage with these sections in order:

1. Hero: “Ask your documents anything” or a similarly direct version. Show a working sample answer frame with citations and a visibly different refusal state. Explain that answers come only from files the current person may open.
2. Three-step explanation: upload, ask, verify.
3. Interactive demo: sample search ranking, refusal, access matrix, and tamper-evident audit chain. Keep the sample label on the frame. Use the existing `samples.ts` data rather than inventing unrelated claims.
4. Product/workspace preview: chat, files, notes, team rooms, and audit. Make clear that the public preview is illustrative and the signed-in workspace uses live Django data.
5. Role/access explanation: employee/member, manager, admin/owner, and custom permission roles. Explain that permission filtering happens before retrieval ranking.
6. Security/data-location section: local/private mode, optional cloud provider, server-side keys, workspace isolation, and audit-chain limitation. Say that cloud behavior depends on the real server mode.
7. Configuration-backed specifications: supported extensions and upload limit must come from `facts`/API configuration, not hardcoded conflicting values.
8. FAQ and closing CTA.

Use grounded content from `/data/FYP/web/src/lib/samples.ts`: `leave-policy.pdf`, `hr-handbook.docx`, `expense-policy.pdf`, `remote-work.md`, `vendor-checklist.txt`, questions such as annual leave carry-over and PKR 40,000 travel approval, and sample people such as Ayesha Khan, Bilal Ahmed, and Sana Malik. Every such item must be labelled sample/demo data. Use `/data/FYP/web/src/lib/facts.ts` for configured limits and `/data/FYP/web/src/lib/faq.ts` for the current FAQ source.

#### `/demo/` and `/status/`

- `/status/` is existing and must remain a real liveness page using `/api/workspace/health/`; retain checking, running, unavailable, latency, and retry/connection copy. It must not imply uptime history.
- `/demo/` does not currently exist. Add it only as a frontend-only, no-user-data interactive demonstration using the existing `samples.ts` and tour components, or keep the demo embedded on `/` and clearly state that no `/demo/` route is needed. Do not call a nonexistent backend demo endpoint. If adding the route, label every value “sample data”.

#### `/contact/`

The current page is informational, while the backend has `POST /api/early-access/` with validation and local storage in Django admin (`backend/site_pages/views.py`, `site_pages/models.py`). Redesign the page with a real form only if the Next.js server-side submission path is implemented securely. It should collect full name, work email, organisation, team size, interest, optional note, and a honeypot if supported by the backend. State that requests are stored locally for the demo and are not emailed automatically. Show field errors, submitting, success, invalid, rate-limit, and offline states. If the coding agent does not implement the server action/proxy path, leave the page informational and explicitly mark the form as requiring backend/server-action work.

#### `/security/`, `/privacy/`, `/terms/`, `/pricing/`, `/founders/`, `/changelog/`

Preserve their factual content and config-backed legal facts from `/data/FYP/web/src/lib/facts.ts`. Improve reading hierarchy, table of contents, mobile section navigation, link focus, print/readability, and metadata. Do not turn planned capabilities into claims. The Founders page may use the three names and responsibilities in `/data/FYP/web/src/lib/founders.ts`; do not add invented biographies, photos, employers, metrics, testimonials, or social links.

Pricing must say early access/beta is free and that there are no paid plans unless the repository’s source of truth changes. If limits are shown, use the current API/configured values and label environment-specific limits. Changelog entries must be factual and must not list unsupported features as shipped.

### 6. Authentication pages and states

Preserve the route files under `/data/FYP/web/src/app/(auth)/` and the API wrappers in `/data/FYP/web/src/lib/auth.ts`.

- `/login/`: username/company-domain normalization, password, sign-in, loading, generic invalid-credentials error, lockout/429 message, disabled/frozen account message, offline error, redirect for existing sessions, and redirect to `/change-password` when `must_change_password` is true. Keep the generic wrong-username/wrong-password behavior.
- `/signup/`: solo vs organization choice, organization name/slug/designation/optional size/website, personal name, username, password, validation, name/slug conflict, rate limit, loading, success redirect, and account/workspace explanation. Do not imply email verification when the backend does not provide it.
- `/forgot-password/`: the backend already exposes `/auth/forgot/`, while the current UI says the feature is not switched on. Either wire a safe username form to that endpoint with a generic success response, or state in the implementation notes that the page remains intentionally disabled. Never reveal whether an account exists. Render loading, generic success, invalid input, rate-limit, offline, and server-error states.
- `/reset-password/`: token from query string, Suspense boundary, missing/expired/used token, password validation, loading, success, invalid token, and sign-in CTA.
- `/change-password/`: current temporary password, new password, validation, loading, failure, success, and forced-password-change guard. It is the only authenticated page allowed while `must_change_password` is true.
- `/accept-invite/`: token query string, invited workspace/role context only if the backend exposes it, name/password, missing/expired/revoked/used invite, existing-account conflict, loading, success, and redirect. Do not render or invent invite details unavailable from the API.
- Use the current session cookies and `apiRequest`; never store passwords or tokens in local storage. Query tokens may be removed from the URL after consumption only if that does not break retry behavior.

### 7. Workspace route and page requirements

The existing route pages under `/data/FYP/web/src/app/workspace/` are thin wrappers around area components. Keep that pattern. Every page must support loading, loaded, empty, error, forbidden/restricted, offline, and action-busy states appropriate to its data. Use real API data and preserve the current deep links (`?open=`, `?upload=`, `?q=`, `?note=`, `?new=`, `?checkin=1`).

#### `/workspace/` overview

Use live `/documents/`, `/rooms/`, `/announcements/`, `/notes/`, and permitted `/audit/?limit=6` data as current `HomeView` does. Redesign the page into a clear “today at a glance” dashboard:

- document count and recent files;
- organization-only people and room counts;
- pinned/important announcements;
- private quick note composer and recent notes;
- recent activity only when the user can view audit;
- contextual empty states that explain the next action;
- optional onboarding checklist based on actual absence of profile/documents/chat/activity.

Do not count inaccessible records, do not show audit content to users without `view_audit`, and do not use fake trend percentages.

#### `/workspace/chat/` AI/RAG

Keep the two-pane history/conversation interaction and mobile list/detail switch from `ChatView.tsx`.

- Load `/chats/`, `/chats/<id>/`, create/delete threads, and use `streamChat()` for `/chats/<id>/messages/stream/`.
- Preserve SSE `start`, `token`, `done`, and `error` events; show searching permitted documents, provider/model wait, streamed text, completion, failure/retry, and aborted-request states.
- Render cited answers from `ChatMessage.citations` with source title, page, snippet, and query-term highlighting. Keep refusal as a distinct “No permitted source matched” state using the server message.
- Preserve answer rating via `/chats/<thread>/messages/<message>/rating/`, response time, provider/model disclosure, draft cards, copy/download actions for generated drafts, and the fact that deleting a chat does not delete audit history.
- Model picker values must come from `boot.models`; show unavailable/unconfigured providers as unavailable. Never infer that a cloud provider is safe merely because it appears in a dropdown. Make cloud/private behavior explicit using the returned `mode`, `external`, `available`, and `note` values.
- Keep example prompts grounded in the project: annual leave carry-over, travel approval, remote work, leave application, and reimbursement email. Examples are shortcuts, not fake history.
- Handle no documents, no conversations, no source/refusal, provider unavailable, rate-limit, slow model, network loss mid-stream, and server error.

#### `/workspace/documents/`

Preserve the upload queue, real XHR progress, drag/drop, multiple files, access configuration, index status, search, table, details panel, versions, download, re-index, sharing, edit, delete, and deep links.

- Upload calls `POST /documents/` as `FormData`; use `boot.limits.max_upload_bytes` and `boot.limits.extensions` for client hints only. The server remains authoritative.
- Show uploading, extracting/indexing, indexed with passage count, unsupported type, too large, malformed file, OCR unavailable, provider/index failure, retryable failure, and dismissed/finished queue states.
- Display configured file types from the bootstrap response. Current backend extraction supports PDF, DOCX, PPTX, TXT, MD, and image extensions, with OCR conditional on Tesseract. Do not promise OCR on hosts that lack it.
- List only accessible documents from `GET /documents/`. Keep filename, title, department, owner, access summary, size, created date, passage/chunk count, index note, SHA-256, and current version.
- Search within permitted content through `GET /documents/?q=...`; never implement a client-side search that can expose text from a document absent from the API response.
- Preserve access modes `rbac` and `scope`, department/role/person grants, owner/admin edit boundaries, and access-update audit notice. Explain in the UI that permission filtering happens before search ranking.
- Preserve version endpoints, download endpoints, cross-workspace share by company code/email with optional expiry only when the backend accepts it, revoke/stop sharing, and read-only Shared With Me behavior.
- On mobile, use a full-height or bottom sheet for details with a back/close action; on desktop use the existing sticky detail panel. Maintain keyboard focus and announce selected document.

#### `/workspace/shared/`

Use `GET /shared/` and `/shared/<document_id>/file/`. Show sender/company, size, date/expiry, read-only explanation, download, loading, empty, expired/revoked/unavailable, forbidden, and offline states. Do not offer edit/delete/share controls for the recipient.

#### `/workspace/forms/`

Preserve `GET /forms/templates/`, `POST /forms/generate/`, `POST /forms/docx/`, custom template CRUD, and letterhead update.

- Show the fixed templates returned by the server, grouped/searchable, with English/Roman Urdu selection and profile fields visibly sourced from `/account/`.
- Preserve the current draft output: plain text, blanks, missing fields, letterhead, language fallback note, copy, `.txt`, and `.docx` downloads.
- Keep provider/model selection from the server catalogue. Do not imply that the model has access to documents when form generation is based on typed/profile data.
- For Owners/Admins or the returned `can_manage` capability, show custom company template and letterhead editors. Do not show them to unauthorized users.
- Handle missing required fields, no templates, generator failure, model unavailable, Roman Urdu fallback, download failure, and unsaved/editing states.
- The AI chat may return a draft message with `draft_title`; keep the same draft action component and output semantics in both entry points.

#### `/workspace/attendance/`

This is organization-only through the current `OrgOnly` guard and `GET /attendance/`.

- Preserve one check-in/check-out per day via `/attendance/check-in/` and `/attendance/check-out/`, including the `?checkin=1` QR entry path.
- Show today’s state, check-in/out time, duration, monthly calendar, records table, absence days, strikes, freeze/deactivated/active status, and people below the signed-in user in the reporting line only.
- Owners/Admins with `users.manage` may access `/attendance/qr/` and `/attendance/evaluate/`. Keep QR image loading, no-store behavior, QR failure state, monthly evaluation, already-evaluated state, strike-added result, and frozen result.
- Do not describe the fixed QR as proof of physical presence. The proposal explicitly says it is only a signed-in link and cannot prove physical presence.
- Do not add daily rotating codes, holidays, geofencing, freeze controls, or payroll behavior unless marked as frontend-only concept or requiring backend work. Use “strike” and “freeze” only where the API returns those concepts.

#### `/workspace/members/` and `/workspace/people/`

Keep their distinction:

- Members: invite, create account with one-time temporary password, role/department changes, pause/reactivate, invitation list/revoke, and one-time secret display/copy. Use the actual `boot.capabilities`, role rank, and server response. Never persist or log invite URLs or temporary passwords after the one-time display.
- People and roles: tabbed people/departments/roles directory; department hierarchy; role descriptions/ranks/permissions; custom role and department CRUD; deletion constraints; member reporting lines and managed departments. Use permission catalog returned by bootstrap.
- Show forbidden/restricted states rather than empty lists when a capability is absent. Keep owner/admin protection and “cannot manage yourself or equal/higher roles” copy aligned with backend enforcement.
- Make dense tables usable on mobile with stacked rows/cards, horizontal scroll only when necessary, and accessible row actions.

#### `/workspace/team/`

Organization-only. Preserve room list, general/department/member scope, unread and mention counts, create/edit/delete room, polling every few seconds, typing indicator, send/edit/delete message, mention suggestions, mobile room/list switch, “new messages” jump button, and optional meeting assistant labels only when the API returns `meeting_assistant`.

- This is polling, not WebSockets. Do not claim real-time guarantees.
- Do not add Redis/WebSocket presence as frontend behavior. Mark it backend/infrastructure work if requested later.
- Keep room and message access server-authoritative. Handle room removed/forbidden during polling, send failure, edit/delete failure, and offline recovery.

#### `/workspace/notes/`

Preserve private list/editor layout, filter, create, autosave after typing stops, saved/saving/error status, pin/unpin, delete confirmation, deep links, mobile back, no-notes state, and cleanup of blank notes. Make clear that notes are private to their author because the API scopes them that way.

#### `/workspace/announcements/`

Preserve list filtering (all/pinned/important), expand/collapse, create/edit/pin/unpin/delete capability checks, URL-open deep link, local ordering, audit-copy, and empty/filter-empty/error/loading states. Announcements are workspace-wide only for organization accounts. Do not show announcement management controls without `manage_announcements`.

#### `/workspace/audit/` and `/workspace/activity/`

- My Activity: `/activity/`, available to every signed-in role, only the current user’s events.
- Activity/audit: capability-gated by `view_audit`, with summary, people selection, filters, dates, text search, paginated newest-first events, expandable detail, actor/role/department/object/details, IP/device only if returned, previous/event hashes, CSV export, chain verification, and broken-chain visualization.
- Use “tamper-evident” rather than “immutable forever” or “externally anchored”. The backend model prevents ordinary edits/deletes and verifies SHA-256 links, but the docs explicitly state that a database owner could rewrite the whole chain.
- Show restricted, empty, loading, no-more-results, export-failure, verification-running, valid-chain, broken-chain, and offline states. Do not reveal another member’s timeline without the backend permission/hierarchy response.

#### `/workspace/ai-settings/`

Capability-gated by `manage_ai`. Preserve `GET/PATCH /ai-settings/` and `POST /ai-settings/preview/`.

- Explain private/cloud mode, provider catalogue, selected provider/model, privacy/balanced/speed priority, cloud allowance, task switches, policy rows, cloud sends in the last 30 days, and sensitive-text routing.
- The policy table must come from the server response. Do not hardcode “Gemini for everything” when the actual mode is private or the provider is unavailable.
- The preview must clearly say it does not call a model or store the typed text. Do not send the preview text anywhere except the existing preview API.
- Preserve warnings for unavailable local/cloud providers, disallowed document cloud routing, and unsaved settings.

#### `/workspace/usage/`

Capability-gated by `view_usage`. Use `/usage/` data for document/storage/question meters, daily question/refusal bars, 30-day totals, active askers, answer timing, first-token timing, ratings, indexed passages, and top askers. Use accessible labels and a text summary for every chart. Empty usage must say “No questions yet” rather than drawing fake activity.

#### `/workspace/account/`

Preserve profile editing, profile fields used by forms, workspace details/company code, JSON export, and protected owner-only delete flow. Keep confirmation by exact workspace name plus password, export-before-delete affordance, irreversible-action warning, protected workspace restriction, and signed-out redirect after deletion. Do not add billing/subscription/payment controls because those are out of scope in the project plan.

### 8. Error, loading, empty, forbidden, and offline design

Create a consistent state vocabulary and reuse the existing `Skeleton`, `EmptyState`, `ErrorNote`, `Spinner`, `Toast`, and `ConfirmModal` patterns.

- Loading: content-shaped skeletons that preserve layout; no shimmer requirement; `aria-busy` and a useful label.
- Empty: explain why it is empty and give one real next action. Examples: upload a document, ask a first question, create a note, invite a person, post an announcement.
- Search-empty: distinguish “nothing matches the filter” from “nothing exists yet”.
- Forbidden/restricted: explain that the current permission or workspace kind does not allow the page, without leaking protected data.
- Not found/stale deep link: if `?open=<id>` no longer exists or is no longer accessible, show an honest unavailable message and return to the list.
- Offline/backend unreachable: keep cached/previously loaded UI where safe, show a connection banner and retry. Disable only actions that need the server.
- 401: refresh once through the existing client, then redirect to sign-in. 403: show permission/temporary-password explanation. 404: treat as unavailable, not as a generic crash. 409: show the server conflict. 429: show rate-limit/retry guidance without exposing internal limits not returned by the server. 5xx: show a retryable error.
- Add route-level `loading.tsx`, `error.tsx`, and `not-found.tsx` only where compatible with the current Next 16 rules. Keep `useSearchParams` pages inside Suspense boundaries as required by `web/DESIGN.md`.

### 9. Localization strategy

The existing `/data/FYP/web/src/lib/i18n.tsx` provides English and Roman Urdu translations for the public landing page only. Extend this carefully:

- Use stable message IDs or typed dictionaries for all new copy. Do not use machine-translated Urdu script without a reviewed source.
- Support English (`en`) and Roman Urdu (`ur-Latn`) first. English is the fallback for missing workspace strings.
- Keep names, filenames, hashes, timestamps, model IDs, API error details, and citation contents unchanged except for surrounding labels.
- Use locale-aware number/date formatting, but do not translate filenames or backend event keys.
- Persist the user’s preference in local storage only if it is safe and hydration-safe. If a route-based locale system is added, keep API paths and auth redirects unchanged.
- Set `document.documentElement.lang` correctly (`en` or `ur-Latn`) and ensure Roman Urdu does not accidentally switch layout direction to RTL.
- Language switching must be keyboard accessible, announce the new language, and respect reduced motion.

### 10. Performance and security requirements

- Keep server components for route metadata and thin route wrappers. Use client components only for interaction/data fetching.
- Do not ship WebGL or GSAP to pages that do not need them. Keep Lenis public-site-only and never apply it inside workspace scroll panes.
- Lazy-load heavy public demo/field code where useful. Avoid rendering large hidden trees for mobile/desktop simultaneously if it materially increases work.
- Keep upload progress based on XHR; do not replace it with a fake timer.
- Avoid polling when the tab is hidden; retain current visibility checks for unread/team chat. Abort fetches on unmount and route changes.
- Keep `cache: "no-store"` for authenticated workspace requests and avoid static caching of private data.
- Maintain security headers in `/data/FYP/web/next.config.ts`: nosniff, frame denial, strict referrer policy, permissions policy, HSTS in the existing deployment context, and no powered-by header.
- Do not put raw audit IPs/device strings, passwords, invite secrets, reset tokens, or sensitive prompts into analytics, logs, URL query strings, or toast messages.
- Treat document excerpts as untrusted content in the UI as well as the backend. Never execute HTML/Markdown from a document and never allow document text to become interface instructions.

### 11. Suggested implementation sequence

1. Inventory current routes, components, API types, and source-of-truth rules. Keep the existing route/component split and document any intentional new route.
2. Stabilize tokens, typography, shell primitives, focus behavior, modal/sheet behavior, responsive containers, `PageHeader`, cards, state components, and theme/language controls.
3. Redesign the public site and auth shell, including factual sample content and the public demo/status distinction.
4. Redesign workspace shell, command palette, onboarding, notifications presentation, global offline/error handling, and mobile navigation.
5. Redesign overview, documents/shared, and AI chat first because they demonstrate the core proposal value.
6. Redesign forms, attendance, members/people, team, notes, announcements, audit/activity, AI settings, usage, and account while preserving each endpoint mapping.
7. Add missing route-level loading/error/not-found states, accessibility pass, localization fallback pass, and responsive pass.
8. Run `npm run lint` and `npm run build`; run the backend pytest command from `/data/FYP` only for integration confidence if the environment is available. Do not modify or restart a server as part of this frontend task.
9. Record any unimplemented requested feature as either “frontend-only/mock”, “existing API used”, or “requires backend work” in the final implementation notes.

### 12. Acceptance criteria

- `cd /data/FYP/web && npm run lint` passes.
- `cd /data/FYP/web && npm run build` passes with Next.js 16.4.6.
- All existing route paths render or redirect correctly: public pages, auth pages, and every `/workspace/*` page listed above.
- Sign-in/signup/invite/password-change behavior still uses HttpOnly cookies and existing API wrappers.
- A signed-in user can load bootstrap, navigate by capability, upload a permitted file, see real progress/index status, search permitted content, open details, change access when authorized, ask a streaming question, inspect citations/refusal, rate the answer, and download generated files without changing backend contracts.
- Organization-only pages remain inaccessible to solo accounts; restricted admin pages remain permission-gated.
- Documents, chat, forms, attendance, team, notes, announcements, activity, audit, AI settings, usage, and account screens each have explicit loading, empty, error, forbidden, offline, and action-busy behavior where applicable.
- Public copy distinguishes live backend checks from sample browser demos and does not claim unsupported proposal features.
- Theme and language switches work with keyboard and reduced motion. No page becomes unreadable in either theme.
- At 360px, no primary action, form label, chat composer, citation, table action, dialog, or navigation control is unusable. At desktop widths, two-pane screens use the available width without causing horizontal page overflow.
- Screen-reader and keyboard checks find a skip link, visible focus, labelled inputs, modal focus return, accessible tabs, live streaming/status regions, chart summaries, and no focus trapped in hidden mobile content.
- No secrets are exposed in client code or rendered content, and no new backend feature is implied without an explicit label.

---

## Implementation checklist

### Foundation and shell

- [ ] Confirm the current branch/worktree state before editing; do not overwrite unrelated changes.
- [ ] Preserve `web/src/proxy.ts`, `web/next.config.ts`, local fonts, security headers, and the `@/*` TypeScript alias.
- [ ] Refine `globals.css` tokens and shared primitives without violating the monochrome/no-gradient rules.
- [ ] Verify theme restoration before first paint and reduced-motion behavior.
- [ ] Verify public header/footer, auth shell, workspace sidebar/drawer, skip link, focus return, and sign-out.
- [ ] Preserve command palette keyboard behavior and add only real shortcuts.
- [ ] Add safe onboarding and notification presentation without inventing persistence APIs.

### Public and auth

- [ ] Redesign `/`, including hero, cited answer/refusal preview, upload/ask/verify story, access roles, security, FAQ, and CTA.
- [ ] Decide and document whether `/demo/` is added as a sample-only route or remains embedded on `/`.
- [ ] Keep `/status/` live against the health endpoint with checking/up/down states.
- [ ] Decide and document whether `/contact/` uses `POST /api/early-access/`; never build a fake form submission.
- [ ] Redesign security, privacy, terms, pricing, founders, and changelog without adding unsupported claims.
- [ ] Redesign login, signup, forgot/reset password, change password, and invite acceptance with all API-backed states.
- [ ] Add route-level loading/error/not-found handling where useful.

### Workspace

- [ ] Overview uses real documents, rooms, announcements, notes, and permitted audit data.
- [ ] AI chat preserves SSE streaming, citations, refusal, model disclosure, rating, drafts, history, delete, and retries.
- [ ] Documents preserve upload progress, indexing, search, access modes, versions, sharing, details, downloads, re-index, delete, and deep links.
- [ ] Shared With Me remains read-only and expiry-aware.
- [ ] Forms preserve fixed/custom templates, profile prefilling, English/Roman Urdu, blank detection, letterhead, copy, TXT, and DOCX.
- [ ] Attendance preserves check-in/out, QR, calendars, reports-line visibility, evaluations, strikes, and honest QR limitations.
- [ ] Members and People/Roles preserve capability/rank/permission enforcement and one-time invite/temp-password display.
- [ ] Team chat preserves polling, unread/mentions, room scopes, typing, message edits/deletes, and mobile list/detail behavior.
- [ ] Notes preserve private ownership, autosave, pinning, filtering, blank cleanup, and deletion.
- [ ] Announcements preserve organization scope, filtering, pinning, editing, deletion, and audit wording.
- [ ] Activity/audit preserve personal scope, capability scope, filters, pagination, CSV, hashes, verification, and broken-chain states.
- [ ] AI settings preserve policy preview, privacy/balanced/speed, provider availability, task switches, and no-model-call preview.
- [ ] Usage preserves server-provided meters/charts and accessible text summaries.
- [ ] Account preserves profile fields, workspace/company code, JSON export, protected owner/delete flow, and irreversible confirmation.

### Quality and evidence

- [ ] Test light/dark themes and both language modes at 360px, 768px, 1024px, 1280px, and a wide desktop size.
- [ ] Test keyboard-only navigation, dialog Escape/focus return, tabs, command palette, upload, chat composer, citations, tables, and mobile back controls.
- [ ] Test reduced motion and a browser without WebGL 2.
- [ ] Test no API, 401, 403, 404, 409, 429, 5xx, aborted request, and offline behavior.
- [ ] Run `cd /data/FYP/web && npm run lint`.
- [ ] Run `cd /data/FYP/web && npm run build`.
- [ ] If integration testing is performed, run `cd /data/FYP && .venv/bin/python -m pytest -q`; do not claim it passed unless it was actually run.
- [ ] Record every requested surface as existing/preserved, redesigned, frontend-only/mock, or requiring backend work.

---

## Source evidence and assumptions

### Repository and build evidence

- `/data/FYP/README.md`: identifies `backend/` as Django APIs/models/routes, `web/` as the Next.js 16 website/workspace, and gives the checks `cd backend && ../.venv/bin/python -m pytest -q` and `cd web && npm run lint && npm run build`.
- `/data/FYP/web/package.json`: confirms Next `16.4.6`, React `19.3.0`, TypeScript, Tailwind 4, GSAP, Lenis, Lucide, and `next-themes`; scripts are `dev`, `build`, `start`, and `lint`.
- `/data/FYP/web/README.md`: confirms App Router, React 19, Tailwind 4 CSS variables, GSAP/Lenis, local fonts, the API environment variables, and the no-Django connection-error behavior.
- `/data/FYP/web/DESIGN.md`: requires the monochrome records-room direction, no visual slop, local fonts, shared primitives, transform/opacity motion, reduced-motion handling, Suspense for search params, and the current workspace data/request conventions.
- `/data/FYP/web/src/app/layout.tsx`: root metadata, local fonts, theme provider, transition provider, toast provider, skip link, and before-first-paint script.
- `/data/FYP/web/src/app/globals.css`: current light/dark tokens, typography, citation/tag/keycap styles, focus ring, modal transitions, motion reduction, and container styles.
- `/data/FYP/web/src/proxy.ts`: only `/api/workspace/:path*` is rewritten to Django and server-only origin headers are added.
- `/data/FYP/web/next.config.ts`: `cacheComponents`, standalone option, security headers, trailing-slash behavior, and Tailwind turbopack rule.
- `/data/FYP/web/Dockerfile`: production build uses Node 22 Alpine, standalone output, and a non-root runtime user.

### Existing route and component evidence

- Public routes exist at `/data/FYP/web/src/app/(site)/page.tsx`, `contact/page.tsx`, `security/page.tsx`, `privacy/page.tsx`, `terms/page.tsx`, `pricing/page.tsx`, `status/page.tsx`, `changelog/page.tsx`, and `founders/page.tsx`. There is no current `/demo/page.tsx`.
- Auth routes exist at `/data/FYP/web/src/app/(auth)/login/page.tsx`, `signup/page.tsx`, `forgot-password/page.tsx`, `reset-password/page.tsx`, `change-password/page.tsx`, and `accept-invite/page.tsx`.
- Workspace routes exist at `/data/FYP/web/src/app/workspace/page.tsx`, `chat`, `documents`, `shared`, `forms`, `attendance`, `members`, `people`, `team`, `notes`, `announcements`, `audit`, `activity`, `member-activity`, `ai-settings`, `usage`, and `account`, with `/data/FYP/web/src/app/workspace/layout.tsx` supplying the provider/shell.
- `/data/FYP/web/src/components/workspace/Shell.tsx`: capability- and workspace-kind-driven navigation, mobile drawer, collapsed desktop sidebar, search, theme, account/sign-out, connection error banner, and route gate.
- `/data/FYP/web/src/components/workspace/WorkspaceContext.tsx`: bootstrap request, session status (`loading`, `in`, `out`, `change`), server-known signed-in user, capabilities, and request/refresh helpers.
- `/data/FYP/web/src/components/workspace/WorkspaceSearch.tsx` and `/data/FYP/web/src/components/search/CommandPalette.tsx`: Ctrl/Cmd+K search over pages/documents/notes/announcements, document text search after four characters, quick actions, keyboard navigation, theme, and sign-out.
- `/data/FYP/web/src/components/auth/AuthForms.tsx`: current sign-in, solo/organization signup, disabled forgot-password copy, token reset, invitation acceptance, and temporary-password change flows.
- `/data/FYP/web/src/components/landing/Hero.tsx`, `HowItWorks.tsx`, `ProductTour.tsx`, `Roles.tsx`, `WorkspaceSection.tsx`, `Security.tsx`, `Faq.tsx`, and `/data/FYP/web/src/components/tour/{SearchDemo,RefuseDemo,AccessDemo,LedgerDemo}.tsx`: current public product story and sample demos.
- `/data/FYP/web/src/components/motion/{TransitionProvider,TransitionLink,SmoothScroll,ScrollReveal,PageEnter,useReducedMotion}.tsx`, `/data/FYP/web/src/components/theme/*`, and `field/LiquidField.tsx`: existing public transitions, theme wave, smooth scrolling, reveal system, reduced-motion hook, and optional WebGL decoration.
- `/data/FYP/web/src/components/ui/{Button,Field,Modal,Segmented,Spinner,Toast,Cite}.tsx` and `/data/FYP/web/src/components/workspace/ui.tsx`: existing reusable controls, modal/focus behavior, toast/status, citation, card, page, skeleton, empty/error, avatar, tag, and confirm modal primitives.
- `/data/FYP/web/src/hooks/useResource.ts`: abortable loading, reload, previous-data preservation, and error handling pattern.
- `/data/FYP/web/src/lib/workspace-api.ts`: `apiRequest`, refresh-session behavior, streaming SSE parser, XHR upload progress, form/download helpers, all current TypeScript API types, formatting helpers, and `DEMO_PERSONA` compatibility placeholder.
- `/data/FYP/web/src/lib/auth.ts`: auth endpoint wrappers and username normalization.
- `/data/FYP/web/src/lib/i18n.tsx`: public English/Roman Urdu dictionary and local preference; it currently returns English outside the landing page.
- `/data/FYP/web/src/lib/facts.ts`, `faq.ts`, `founders.ts`, and `samples.ts`: configuration-backed public facts, FAQ copy, founder data, and realistic labelled sample documents/questions/people/audit entries.
- `/data/FYP/web/src/components/workspace/home/HomeView.tsx`: current live overview data sources and quick note/announcement/recent activity composition.
- `/data/FYP/web/src/components/workspace/chat/ChatView.tsx` and `ChatMessage.tsx`: thread history, streaming, model picker, examples, citations, refusal, ratings, response time, draft output, and delete semantics.
- `/data/FYP/web/src/components/workspace/documents/{DocumentsView,Uploader,DocumentDetails,AccessFields,support}.tsx`: document list/filter/search, upload progress/indexing, access modes/grants, versions, sharing, detail panel, download, re-index, and delete.
- `/data/FYP/web/src/components/workspace/shared/SharedWithMe.tsx`: read-only externally shared documents.
- `/data/FYP/web/src/components/workspace/forms/{FormsView,DraftActions,CompanyTemplates}.tsx`: fixed/custom templates, profile data, language, model choice, generated drafts, letterhead, copy/TXT/DOCX actions.
- `/data/FYP/web/src/components/workspace/attendance/AttendanceView.tsx`: check-in/out, `?checkin=1`, monthly calendar/records, reporting-line team view, QR download, and evaluation results.
- `/data/FYP/web/src/components/workspace/members/MembersView.tsx` and `people/{DirectoryView,DirectoryForms,tree,ViewTabs}.tsx`: invitations, temporary accounts, member status, departments, roles, permissions, hierarchy, and delete constraints.
- `/data/FYP/web/src/components/workspace/chat/TeamChatView.tsx`, `RoomEditor.tsx`, `RoomMessages.tsx`, `Composer.tsx`, and `mentions.tsx`: polling team rooms, scopes, unread/mentions, typing, message mutation, and mention UI.
- `/data/FYP/web/src/components/workspace/notes/NotesView.tsx`, `announcements/{AnnouncementsView,AnnouncementForm}.tsx`, `audit/{AuditView,EventFeed,PeopleList,PeopleTable,describe}.tsx`, `activity/ActivityViews.tsx`, `ai/AiSettings.tsx`, `usage/UsageView.tsx`, and `account/{AccountView,WorkspaceCard}.tsx`: current implementations of the remaining requested workspace surfaces.

### Backend contract evidence

- `/data/FYP/backend/docutrust_site/urls.py`: authoritative route list for auth, bootstrap, settings, invites, members, documents, versions, shares, shared files, models, chats/SSE/rating, rooms/polling/typing, departments, roles, notes, announcements, forms, attendance/QR/evaluate/check-in/out, account/export, audit/activity/export/summary/user/verify, health, early access, and admin.
- `/data/FYP/backend/workspace/views.py`: bootstrap, capabilities, document upload/detail/version/share, chat/thread/message/stream/rating, room, department/member/role, notes, announcements, audit/activity, and AI/usage handlers.
- `/data/FYP/backend/workspace/extras.py`: forms, letterhead, DOCX generation, attendance data/check-in/evaluation/QR, account profile, and JSON export handlers registered into `views.py`.
- `/data/FYP/backend/workspace/models.py`: Workspace, Department, WorkspaceRole, Membership/status/strikes, documents/chunks, AI threads/messages/citations/ratings, rooms/messages, audit events/hash chain, notes, announcements, attendance, invitations, versions, cross-workspace shares, and form templates.
- `/data/FYP/backend/workspace/policies.py`: workspace-first query scope, document access evaluation, department descendants, reporting-line subordinate visibility, and room access.
- `/data/FYP/backend/workspace/permissions.py`: actual permission keys and role defaults. The frontend should consume capabilities/catalogue rather than duplicate role rules.
- `/data/FYP/backend/workspace/retrieval.py`: current file extensions, OCR conditions, 900/150 extraction chunk constants, BM25/vector weighting, threshold, and permission-first retrieval.
- `/data/FYP/backend/workspace/providers.py` and `router.py`: local/Gemini/hosted provider catalogue, private/cloud mode, sensitive text routing, document-local restrictions in private mode, streaming, refusal prompt, and server-side credential handling.
- `/data/FYP/backend/workspace/auth_views.py`: signup/login/refresh/logout/me/change-password/forgot/reset/invite behavior, generic login errors, lockout, one-time invite and temporary account semantics.
- `/data/FYP/backend/site_pages/views.py` and `site_pages/models.py`: validated early-access POST and locally stored request fields.
- `/data/FYP/docs/AUTH.md`: session, cookie, CSRF-header, role/rank, invitation, account status, and known authentication gaps.
- `/data/FYP/docs/THEORY.md`: permission-before-ranking RAG, grounded refusal, audit-chain limits, local/cloud boundaries, and OCR/model limitations.
- `/data/FYP/docs/project/plan.md`: agreed project scope, interface direction, honesty rules, current route map, committed additions, and explicitly out-of-scope features. Where this plan conflicts with current backend code, the implementation should read the live API response and label capability rather than hardcode a claim.
- `/data/FYP/docs/proposal/DocuTrust_AI_FYP_Proposal.docx`: proposal goals for bilingual RAG, citations, permission isolation, attendance, forms, workflows, audit, evaluation, and Next.js/Django architecture. The current project plan and implementation are the source of truth for what is actually shipped.

### Evaluation evidence

- `/data/FYP/eval/README.md`: synthetic/reproducible evaluation commands and warnings that template-written data produces optimistic results.
- `/data/FYP/eval/results/summary.md` and `summary.json`: keyword retrieval 92.6% top-3 overall and 85.2% Roman Urdu keyword-only, hybrid 100% on 108 synthetic questions, intent 100%, moderation 100%, attendance 100% across 72 person-months, isolation 0 breaches in 45 attempts, local median first token 0.37s, Gemini 1.82s, hosted not run.
- These results are evidence for public/project copy only when clearly labelled synthetic evaluation results. They are not permission to add fake live dashboard metrics or performance guarantees.

### Working-tree and safety observations

- A read-only `git -C /data/FYP status --short` showed an existing modification in `backend/workspace/authn.py` before any report writing. This investigation did not edit, commit, or restart anything, and the redesign agent must not overwrite that unrelated change.
- The investigation did not read `/data/FYP/web/.env.local` or any secret-bearing `.env` file. The report relies on `.env.example` variable names and documented behavior only.
- `/data/FYP_ENGLISH` was not needed to establish the frontend/API contracts; `/data/FYP` remains the source of truth.

### Assumptions and explicit boundaries

1. “Entire frontend redesign” means a substantial visual, interaction, responsive, content-hierarchy, accessibility, and state redesign of the existing Next.js app, not a backend rewrite or a promise to implement every historical proposal feature.
2. Existing backend behavior is preserved even where the project plan and proposal describe different limits or historical scope. For uploads, extensions, chunking, OCR, provider mode, share expiry, and attendance behavior, the UI should prefer bootstrap/API/configuration responses and honest capability labels.
3. The requested “notifications”, “onboarding”, “keyboard shortcuts”, and “global search” are frontend experiences unless an existing endpoint provides persistence. Persistent notifications, telemetry, billing, new locale infrastructure, or new real-time protocols require separate backend/infrastructure work.
4. The requested “complex animation” is interpreted within the repository’s explicit no-glow/no-gradient/no-loop/reduced-motion rules. Information-rich transitions and progressive disclosure are preferred over decorative animation.
5. No user data, live server, or AWS infrastructure was changed during this investigation.
