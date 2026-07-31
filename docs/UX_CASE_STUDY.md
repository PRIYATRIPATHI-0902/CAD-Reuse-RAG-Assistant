# UI/UX Case Study — CAD Reuse RAG Assistant

**An AI-powered search interface that helps engineers reuse existing CAD models instead of
redesigning them — via natural-language chat or by uploading a 3D geometry file.**

Role: Designed and built end-to-end — product framing, interaction design, visual system, and
full-stack implementation (React frontend, FastAPI backend, FAISS retrieval, Gemini LLM
integration).

---

## 1. The problem

Engineers routinely redesign parts that already exist in their own CAD library, because there's
no fast way to check first. Existing tools search **filenames**, not **what a part actually is**
— its material, its dimensions, its shape. The cost isn't just wasted design time; it's
duplicate parts multiplying through a PLM system indefinitely.

The design challenge: build an interface that makes "search before you draw" *faster* than just
opening a new CAD file — for two very different kinds of input (a sentence, or a 3D file), with
one consistent mental model.

## 2. Users & context

- **Primary user**: a mechanical/manufacturing engineer, mid-task in CAD software, deciding
  whether to model something new.
- **Key constraint**: this has to be faster than *not* checking. If the interface adds friction,
  engineers will skip it and redesign anyway — the tool has to earn its place in an existing
  workflow, not replace one.
- **Trust matters as much as speed**: a wrong or overconfident match is worse than no match —
  the interface has to make the AI's confidence and reasoning visible, not just output a ranked
  list and hope it's right.

## 3. Design process

### Information architecture
Two genuinely different input types — free text and a file upload — could have been forced into
one search box. I deliberately split them into two explicit modes (tabs) instead, because the
*mental model* of "describe what you need" and "show me what I have" are different enough that
blending them would have made both worse. Each mode gets its own affordances (a chat input vs. a
dropzone) rather than one generic box trying to guess intent.

### Establishing trust before detail
Early wireframes jumped straight to a dense results table (score, material, dimensions, holes,
all at once). That put the *evidence* before the *verdict* — a user had to scan a table to figure
out what the system thought was best. I restructured around **assistant-first, evidence-second**:
a plain-language recommendation appears first ("Best match: CAD-27091 — SS304, 40.5\" length..."),
then the ranked cards below let the user verify it. This mirrors how a colleague would actually
hand off a recommendation — conclusion first, backup data on request.

### Visual similarity scoring
A raw percentage ("94.2%") doesn't tell a scanning eye anything on its own. I added a three-tier
color system (green / amber / red bands) on every score badge, so an engineer scanning a dozen
results can triage by color before reading a single number — this is the same pattern used for
signal strength or battery indicators, applied to match confidence.

### Grounding the AI visually, not just in the prompt
The backend explicitly prevents the LLM from inventing parts (see the main README's RAG
architecture section) — but that guarantee is invisible unless the UI reflects it. Every
recommendation the assistant makes is immediately followed by result cards showing the *actual*
retrieved data behind it, so the user can visually cross-check the claim against the evidence in
the same screen, without asking "wait, is that part real?"

### Geometry as a first-class result, not a footnote
Once thumbnail rendering was added to the backend (isometric previews generated directly from
parsed WRL geometry), the obvious mistake would have been treating it as decoration. Instead,
thumbnails sit at the same visual weight as the similarity score in every result card — for a
spatial task like "does this look like the part I need," a shape you can see is more useful than
a shape you have to imagine from a filename.

## 4. Visual design system

**"Blueprint Engineering"** — a palette chosen to feel like the domain (engineering drawings,
technical schematics) rather than a generic SaaS dashboard:

| Role | Color | Use |
|---|---|---|
| Primary | `#0B2E4F` (deep blueprint navy) | Chrome, headers, primary surfaces |
| Secondary | `#1C7293` (teal) | Interactive elements, user messages |
| Accent | `#FF7A45` (orange) | Calls to action, key numbers, alerts |
| Surface | `#EAF4FB` (ice) | Light panels, cards |

Typography pairs a serif display face (Cambria) for headings — giving the product a more
"engineering document" feel than a typical sans-only tech UI — with a clean sans-serif (Calibri)
for body text and data, prioritizing legibility for dense technical values like dimensions and
gauge specs.

## 5. Screens

### Natural language search
Conversational interface; example prompts help first-time users understand the level of detail
that produces good results (material + dimension + gauge, not just a part name).

![Natural language search results](./screenshots/ui_chat_search.png)

### Geometry search (WRL upload)
Drag-and-drop upload surfaces the *actual parsed geometry* (vertex count, face count, bounding
box) before showing results — making the "what did the system just measure" step visible instead
of a black box between upload and results.

![Geometry search results](./screenshots/ui_geometry_search.png)

### Part detail modal
A deliberate escape hatch: result cards stay dense/scannable, but every field an engineer might
need for a real reuse decision (bend radius, K-factor, full configuration/length variant table,
exact source file path) is one click away rather than crowding the card grid.

![Part detail modal](./screenshots/ui_part_detail_modal.png)

## 6. Key decisions & tradeoffs

| Decision | Why | Tradeoff accepted |
|---|---|---|
| Two separate tabs instead of one unified search box | Different input types need different affordances | Slightly more upfront choice for the user vs. a single box |
| Assistant recommendation before the result grid | Matches how a colleague hands off a recommendation | Adds a read step before the "scan the table" behavior some users default to |
| Color-coded score bands, not just numbers | Faster triage when scanning many results | Requires a legend/convention the user learns once |
| Thumbnails rendered server-side and cached, not client-side | Consistent rendering regardless of browser/device; near-zero repeat cost | First view of any part has a small render delay |
| Placeholder icon (not a broken image) when no reference geometry exists | Missing data shouldn't look like a bug | Requires explicit empty-state design work per data field |

## 7. What I'd do next

- User-test the two-tab split against a single smart-input box that auto-detects file vs. text,
  to confirm the explicit split is actually faster in practice and not just cleaner in theory.
- Add inline diffing on the detail modal ("this differs from your stated need by: +2 GA") instead
  of requiring the user to compare numbers manually.
- Surface a lightweight onboarding pass for the geometry-search unit comparison (bounding box /
  vertex / face weighting), since "how" the similarity score was computed is currently only
  documented in the README, not in the product itself.

---

*Full technical writeup, architecture, and setup instructions: [README.md](../README.md)*
