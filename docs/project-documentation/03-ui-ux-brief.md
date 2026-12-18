# AVENIQ — UI/UX Brief

**Product:** AVENIQ — Agentic Retail Operations Platform
**Document version:** 1.0
**Date:** 9 December 2026
**Document type:** UI/UX Design Brief
**Scope:** The implemented React console, plus clearly separated planned work

---

## Table of Contents

1. [Purpose of This Brief](#1-purpose-of-this-brief)
2. [Who We Are Designing For](#2-who-we-are-designing-for)
3. [Design Direction](#3-design-direction)
4. [Information Architecture and Navigation](#4-information-architecture-and-navigation)
5. [Visual System](#5-visual-system)
6. [Component Language](#6-component-language)
7. [Page Layouts](#7-page-layouts)
8. [Interaction and Feedback Patterns](#8-interaction-and-feedback-patterns)
9. [Responsiveness](#9-responsiveness)
10. [Accessibility](#10-accessibility)
11. [Content and Tone](#11-content-and-tone)
12. [Implemented vs Planned](#12-implemented-vs-planned)
13. [Design Gaps and Open Questions](#13-design-gaps-and-open-questions)

---

## 1. Purpose of This Brief

This brief explains how the AVENIQ interface looks, behaves and is organised. It is written for a reviewer who needs to judge the design decisions, not just the screens.

Two things are separated throughout:

- **Implemented** — present in the current code under `frontend/src`.
- **Planned** — proposed but not built. These items are collected in [section 12](#12-implemented-vs-planned) and never presented as finished.

---

## 2. Who We Are Designing For

| User | Context | Design consequence |
| --- | --- | --- |
| **Owner (Ayesha)** | Checks the shop in the morning and between customers. Approves payments and orders. | Numbers first, decisions clearly separated from browsing, approvals reachable in one click |
| **Staff (Bilal)** | Works at the counter with a customer waiting. Creates drafts and looks things up. | Fast search, short forms, obvious primary action, no owner-only controls in the way |
| **Reviewer or instructor** | Opens the app once, with demo data. | The product must explain itself: clear empty states, honest labels, no dead ends |

Design pressures that come directly from this setting:

- **Trust.** Money figures must look deliberate and align digit for digit.
- **Speed.** The most common action on each screen must be the most obvious one.
- **Control.** The owner must always be able to see what the assistant is about to do.
- **Low training cost.** No hidden gestures, no icon-only primary actions, no unexplained abbreviations.

---

## 3. Design Direction

### 3.1 Concept: "the ledger room"

The interface takes its cues from a well-kept shop ledger: warm paper, dark ink-green binding, thin ruled lines, and brass reserved for the money column.

This avoids the generic "AI dashboard" look — gradient cards, glassmorphism panels, purple accents and decorative charts — which would misrepresent a bookkeeping tool.

| Principle | How it appears |
| --- | --- |
| **Paper, not glass** | Warm off-white canvas (`#f2f3ee`) with white surfaces and hairline rules |
| **Ink-green chrome** | Sidebar and primary buttons in deep `#10211d`; teal `#0b6b5f` for interactive accents |
| **Brass means money** | `#9a6d22` marks outstanding credit, money figures and approval-related emphasis — nowhere else |
| **Structure through rules** | Thin dividers and table rules carry grouping; boxes and shadows are used sparingly |
| **Numbers are typographic** | Tabular figures, display face for headline values, consistent decimal alignment |
| **Quiet motion** | One short page-rise animation; no bouncing, parallax or looping decoration |

### 3.2 What the design deliberately avoids

- Uppercase, letter-spaced micro-labels on every section. Hierarchy comes from size, weight and colour instead.
- Decorative charts. A chart appears only where a real trend exists, with a plain empty state when it does not.
- Fake data to fill space. Every figure on screen is a real API value.
- Colour as the only signal. Every status also has a word.

---

## 4. Information Architecture and Navigation

### 4.1 Shell

The authenticated application uses a fixed left sidebar and a slim top bar.

```
┌───────────────┬──────────────────────────────────────────────┐
│  AVENIQ mark  │  Workspace / Orders            [user chip]   │  60px top bar
├───────────────┼──────────────────────────────────────────────┤
│  Operate      │                                              │
│   Dashboard   │   Page header (kicker, title, description,   │
│   AI assistant│   primary actions)                           │
│   Orders      │                                              │
│   Khata       │   Content: cards, tables, forms              │
│  Catalogue    │                                              │
│   Products    │                                              │
│   Inventory   │                                              │
│   Customers   │                                              │
│  Intelligence │                                              │
│   Reports     │                                              │
│   Approvals   │                                              │
│  System       │                                              │
│   Settings    │                                              │
└───────────────┴──────────────────────────────────────────────┘
```

### 4.2 Navigation model

| Section | Items | Notes |
| --- | --- | --- |
| Operate | Dashboard, AI assistant, Orders, Khata | Daily work |
| Catalogue | Products, Inventory, Customers | Records that support selling |
| Intelligence | Reports, Approvals | Read and decide |
| System | Settings | Owner only; the section is hidden for staff |

Details:

- On screens below the large breakpoint the sidebar becomes a 264 px drawer, opened from a menu button in the top bar, with a dimmed backdrop, a close control, body scroll lock and Escape to dismiss.
- The shell provides a skip link that becomes visible on keyboard focus and targets the main content region.
- The active item has a brass rail on its left edge, not a filled block.
- For staff, the Approvals label changes to **My requests**, which sets the correct expectation about visibility.
- Nested routes (`/orders/12`, `/customers/3`) highlight their parent section and show `Workspace / Orders` in the top bar.
- The top bar carries the signed-in identity and the current AI mode badge. In mock mode the badge reads normally in sentence case, without alarm styling.
- Settings is guarded by a route wrapper as well as by navigation visibility.

### 4.3 Route map

| Route | Screen | Access |
| --- | --- | --- |
| `/login` | Sign in | Public |
| `/` | Dashboard | Authenticated |
| `/assistant` | AI assistant | Authenticated |
| `/orders` | Order list | Authenticated |
| `/orders/:orderId` | Order detail | Authenticated |
| `/khata` | Khata summary | Authenticated |
| `/products` | Product catalogue | Authenticated |
| `/inventory` | Stock and movements | Authenticated |
| `/customers` | Customer directory | Authenticated |
| `/customers/:customerId` | Customer account | Authenticated |
| `/reports` | Reports | Authenticated |
| `/approvals` | Approval centre | Authenticated |
| `/settings` | Settings | Owner only |
| `*` | Not found | Authenticated |

---

## 5. Visual System

### 5.1 Colour tokens

Defined once in `frontend/src/styles/index.css` under `@theme`, so every screen inherits the same palette.

| Token | Hex | Used for |
| --- | --- | --- |
| `canvas` | `#f2f3ee` | Page background |
| `surface` | `#ffffff` | Cards, panels, inputs |
| `panel` | `#f7f8f4` | Table headers, inset blocks, subtle fills |
| `sidebar` | `#10211d` | Navigation chrome, login hero panel |
| `sidebar-raised` | `#1a2f29` | Hover state inside the sidebar |
| `sidebar-ink` | `#dbe2da` | Sidebar text |
| `sidebar-muted` | `#8b9c95` | Sidebar secondary text |
| `ink` | `#16211d` | Primary text |
| `muted` | `#65756e` | Secondary text, hints |
| `line` | `#e3e5dd` | Hairline dividers |
| `line-strong` | `#cbd1c5` | Input borders, emphasis rules |
| `accent` | `#0b6b5f` | Links, active states, primary actions |
| `accent-strong` | `#085249` | Hover and pressed accent |
| `accent-soft` | `#e5f1ed` | Selected rows, soft callouts |
| `brass` | `#9a6d22` | Money and approval emphasis |
| `brass-soft` | `#f5ecda` | Brass companion fill |
| `positive` | `#17694a` | Completed, in stock, approved |
| `warning` | `#8a5b12` | Pending, low stock, stale |
| `danger` | `#a63630` | Cancelled, out of stock, failed |

Each semantic colour has a soft variant used for alert backgrounds (`positive-soft`, `warning-soft`, `danger-soft`).

### 5.2 Typography

| Role | Typeface | Treatment |
| --- | --- | --- |
| Display | Archivo (500/600/700) | Page titles, KPI values, card titles, modal titles, wordmark |
| Body and UI | Inter (400/500/600/700) | Labels, tables, descriptions, forms |
| Numerals | Inter with `font-variant-numeric: tabular-nums` via a `.tabular` utility | Money and quantities |

Implemented sizes:

| Element | Size and weight |
| --- | --- |
| Login hero headline | 44 px / 600 / tight tracking |
| Page title | Display face, large, semibold, negative tracking |
| KPI value | 26 px / 600 / tabular |
| Card title | 14–15 px / 600 display |
| Table body | 13 px |
| Table header | 11 px / 500, muted, sentence case |
| Helper text | 11–12 px, muted |
| Form label | 12.5–13 px / 500, sentence case |

Both fonts are installed as packages and bundled locally, so there is no external font request.

### 5.3 Shape, spacing and depth

| Property | Value |
| --- | --- |
| Card radius | 14 px |
| Button and input radius | 9–10 px |
| Badge radius | Pill |
| Base spacing unit | 4 px; screens use 16 px (`gap-4`) between cards and 24 px (`space-y-6`) between blocks |
| Card shadow | Two very soft layers (`shadow-card`) |
| Focus ring | 2 px accent outline, 2 px offset; inputs use a 3 px accent ring at 12 % opacity |
| Dividers | 1 px `line`, often reduced opacity inside cards |

### 5.4 Signature details

- **Brass rule** on money and approval surfaces (`rule-brass` utility).
- **Etched grid** on the login hero panel (`grid-etch`).
- **Page rise** — a 450 ms fade-and-lift on page entry (`animate-rise`), disabled under reduced motion.
- **Brass rail** on the active sidebar item and on approval-focused cards.
- **Inner highlight** on primary buttons to suggest a pressed metal edge.

---

## 6. Component Language

All primitives live in `frontend/src/components/ui` and are reused across screens.

| Component | Behaviour |
| --- | --- |
| `Button` | Variants: primary (ink-green), secondary (white with border), ghost, danger, brass. Sizes sm/md. Loading state disables and shows a spinner. Visible pressed state. |
| `Card` | Header with title, optional description and action slot; body; optional brass accent rail |
| `Badge` + `StatusDot` | Tones: neutral, accent, positive, warning, danger, brass. Label text is capitalised normally, not upper-cased. Dot has a soft ring. |
| `Field`, `Input`, `Select`, `Textarea` | Sentence-case labels, optional hint, 3 px focus ring, consistent height |
| `PageHeader` | Kicker, display title, description, action group |
| `Modal`, `ConfirmDialog` | 16 px radius, blurred scrim, rise animation, display-face title, footer with cancel and confirm |
| `EmptyState` | Icon tile, short title, one explanatory line, optional action |
| `ErrorState` | Same shape as empty state, with the error code shown quietly and a retry action |
| `InlineAlert` | Warning or danger tone, used inside forms and on login |
| `PageSpinner`, `Skeleton` | Loading feedback for pages and KPI blocks |
| `Toast` | Bottom-corner confirmation with tone and optional description; used after writes |
| `Logo` | Brass base rule inside the mark, display wordmark, sentence-case tagline |

### 6.1 Data display rules

- Tables use a muted, low-weight header row and hairline row dividers; hover tint is very light.
- Money is right-aligned and tabular; quantities are tabular.
- Status is always a badge with a word, never colour alone.
- Long lists collapse to empty states with a next action, never a blank region.
- A table that can overflow horizontally scrolls inside its card, so the page never widens.

### 6.2 Form rules

- Every input has a visible label tied with `htmlFor`.
- Destructive or money-moving actions ask for confirmation through a dialog that names the consequence in plain words, for example "complete this order and deduct stock".
- Server validation messages appear in context, not as raw field paths.
- Primary submit is always at the right of the footer; cancel is secondary.

---

## 7. Page Layouts

### 7.1 Login

Split layout at desktop width.

- **Left (dark):** logo, brass rule, the headline "Run the shop. Keep the control.", one paragraph, three proof rows (agentic operations, owner-controlled actions, one source of truth), and a quiet footer line about local-first deployment.
- **Right (paper):** sign-in card with a display headline, email and password fields with leading icons, password visibility toggle, full-width primary button.
- **Developer aid:** demo account buttons appear only in development builds and only fill the credentials.

Below the large breakpoint the dark panel is hidden and the form takes the full width with the logo above it.

### 7.2 Dashboard

1. **KPI strip** — one card divided by rules into four cells: today's sales, outstanding Khata (brass figure), low stock, pending orders. Each cell has a small icon tile and a one-line hint.
2. **Trend and top products** — two-thirds / one-third split. The seven-day area chart is teal; when every value is zero, the chart is replaced by a dashed empty state with an instruction.
3. **Recent orders and alerts** — a compact table and a ruled low-stock list. Out-of-stock rows carry a red badge, low-stock rows a brass warning icon.

### 7.3 AI assistant

- **Conversation rail (268 px)** — a flat list of conversations with title and message count, an accent marker and a very light tint on the active item.
- **Chat panel** — header with the AI avatar tile, conversation title and run status badge; message stream with asymmetric bubbles; assistant messages carry a small "AVENIQ" attribution line.
- **Activity drawer** — a collapsed `<details>` section listing agent events (agent, event type, tool, summary). No prompts or reasoning.
- **Approval banner** — a warm warning strip that states clearly that nothing has been executed, with a link to Approvals.
- **Composer** — two-row textarea, Enter to send, Shift+Enter for a newline, character limit of 2000, send button disabled when empty.
- **Failure handling** — an inline alert plus a "Restore last message" action, and a visible note when the live stream has fallen back to polling.

### 7.4 Orders

- Page header with a primary "New order" button.
- One card: status filter in the header, then a table of order number, customer, payment type, total, status and created time.
- Create dialog: customer selector, payment type, repeatable item lines with product and quantity, discount, notes, and a line explaining that the server computes totals.

### 7.5 Order detail

Back link, order number and status, customer and timestamps, line-item table with totals block, and a context-aware action set: submit, approve, complete or cancel. Only actions valid for the current status and role are offered.

### 7.6 Khata

Three metric cards (outstanding credit, payments today, customers with balance), then a balances table with customer, phone, balance and a link to the account. Balance uses the warning/brass family because it represents money owed.

### 7.7 Customers and customer account

- **Directory:** search by name or phone, table of name, phone, balance, order count, and a "View account" link. Add and edit dialogs for owners.
- **Account:** profile header with contact details, balance summary, ledger statement table (type, source, amount, description, date) and a recent orders table. Owners get "Record payment" and "Edit"; the payment dialog shows the amount, an optional reference and a note.

### 7.8 Products

Filter bar with search, category, low-stock toggle and archived toggle. Table shows product, SKU, category, price, stock status badge and actions. Owners can create, edit, archive and create categories. Stock is displayed but not editable here, which matches the rule that stock changes only through inventory or orders.

### 7.9 Inventory

A stock table with product, SKU, on-hand, reorder level, suggested reorder and status; a "Low stock only" toggle and search; an owner-only adjustment dialog requiring a signed quantity and a reason. Below it, a movement history list with type, signed quantity, reference and note.

### 7.10 Reports

Four metric cards across the top (sales for the day, orders completed, payments received, outstanding credit), then a two-column card pair: sales report with totals and top products, and inventory report with valuation, stock health, average order value and new credit issued. Every value is read-only and labelled with its period.

### 7.11 Approvals

Filter chips for pending, approved and rejected; a list of requests with type, summary, requester and time; a detail panel with the display block (for example customer, amount, balance before and after, or order number, total and items) and the decision controls. Owners see approve and reject with a confirmation; staff see the same request read-only.

### 7.12 Settings

Owner-only. Four cards: shop profile, account, AI providers (mode badge, per-provider model, configured and available state), and read-only runtime values (currency, LLM mode, timeout). The page states that credentials are never exposed.

---

## 8. Interaction and Feedback Patterns

| Situation | Pattern |
| --- | --- |
| Page load | Skeleton blocks for KPI areas, then a labelled spinner for the rest |
| Action in progress | Button shows a spinner and becomes disabled; the form cannot be double-submitted |
| Success | Toast with a short label and, where useful, the affected record |
| Failure | Inline alert near the action, or an error card with a retry button |
| Empty data | Empty state with a next step, not a blank card |
| Session expiry | A single `401` event clears the session and returns the user to login with an expired-session notice |
| Assistant running | Status badge plus an activity line; the user can keep reading while it works |
| Stream unavailable | Automatic fallback to polling with a visible note |
| Destructive action | Confirmation dialog that names what will happen |
| Irreversible business action | Consequence stated in the dialog and repeated in the toast |

---

## 9. Responsiveness

Implemented breakpoints follow Tailwind defaults.

| Width | Behaviour |
| --- | --- |
| Under 640 px | Single column; KPI cells stack with dividing rules; tables scroll inside their card; navigation moves into an overlay drawer opened from the top bar |
| 640–1024 px | Two-column KPI grid; dashboard cards stack; assistant conversation rail sits above the chat |
| 1024 px and above | Sidebar visible; dashboard uses a two-thirds/one-thirds split; assistant uses a 268 px rail beside the chat |
| 1440 px and above | Full layout with comfortable line lengths; content does not stretch edge to edge |

Verified: the login screen was checked at 1440 px with no horizontal overflow, the dashboard was checked at desktop width, and the assistant was checked at a narrow width where the layout stacks. Other screens have been reviewed by build and code inspection rather than at every width.

---

## 10. Accessibility

### 10.1 Implemented

| Area | Implementation |
| --- | --- |
| Focus | Global `:focus-visible` outline in accent colour with offset; inputs add a ring |
| Labels | Form controls use `Field` with `htmlFor`; icon-only buttons carry `aria-label` |
| Semantics | Real `<table>` elements with header rows; headings in order; `nav` for navigation |
| Status text | Badges combine colour with a word, so colour is not the only signal |
| Decorative graphics | Icons marked `aria-hidden` where they repeat adjacent text |
| Motion | `prefers-reduced-motion` collapses animation and transition durations |
| Zoom and reflow | Layout uses fluid grids and scrollable tables rather than fixed widths |
| Skip link | A focus-revealed "Skip to main content" link precedes the navigation in the shell |
| Mobile drawer | The navigation drawer can be closed with its own button, the backdrop or the Escape key, and it locks body scroll while open |
| Contrast intent | Ink on paper and white on ink-green were chosen for strong contrast; brass is used on light surfaces at larger sizes |

### 10.2 Not done

- No formal WCAG 2.1 AA contrast audit.
- No screen-reader walkthrough.
- Focus containment inside dialogs has not been verified; dialogs should be checked with Tab and Escape.
- The sales chart is an SVG with a text summary nearby, but no dedicated table alternative.

---

## 11. Content and Tone

| Rule | Example |
| --- | --- |
| Speak plainly about consequences | "This action needs owner approval. Nothing has been changed yet." |
| Avoid hype | "Outstanding Khata", not "AI-powered credit intelligence" |
| Use the shop's vocabulary | Khata, order, stock, reorder level |
| Keep labels short and sentence case | "Record payment", "New order", "Low stock only" |
| Explain empty states as a next step | "Complete an order and the seven-day trend appears here." |
| Never blame the user | "This approval was already executed. No duplicate action was started." |
| Be honest about AI | "AVENIQ uses safe activity summaries only. Prompts, keys and internal reasoning are never shown." |

---

## 12. Implemented vs Planned

### 12.1 Implemented design work

| Item | Status |
| --- | --- |
| Token-based palette with warm canvas, ink-green chrome and brass accent | Done |
| Archivo display face and Inter body face, bundled locally | Done |
| Card, button, badge, field, overlay, state and logo refresh | Done |
| Sidebar with grouped sections and brass active rail | Done |
| Top bar with workspace breadcrumb and mode badge | Done |
| Editorial login screen with proof rows | Done |
| Dashboard KPI strip, chart empty state, ruled lists | Done |
| Assistant conversation rail, attributed bubbles, activity drawer, approval banner | Done |
| Consistent sentence-case labels across all working screens | Done |
| Reduced-motion support and focus-visible styling | Done |
| Responsive navigation drawer with backdrop, Escape close and scroll lock | Done |
| Skip-to-content link in the authenticated shell | Done |

### 12.2 Planned, not implemented

| Item | Intent | Priority |
| --- | --- | --- |
| Dialog focus trap and Escape handling audit | Guarantee keyboard containment and predictable dismissal | High |
| Chart table alternative | Provide the seven-day figures in a toggleable table | Medium |
| Audit log viewer screen | Give the stored audit trail a readable surface | Medium |
| Skeleton set for every table screen | Replace spinners with shape-matched placeholders | Low |
| Density toggle for tables | Let a busy counter user fit more rows | Low |
| Printable order and statement | Browser print stylesheet for receipts and Khata statements | Low |
| Dark theme | Not planned; the product is a daylight shop tool | Not planned |

These items are proposals for future work. None of them exist in the current interface.

---

## 13. Design Gaps and Open Questions

1. **Small-screen use.** The drawer works, but the whole console has not been tested on a real phone by an owner.
2. **Approval urgency.** Approvals are visible in navigation and on the dashboard, but there is no badge count beside the menu item.
3. **Assistant trust.** The activity drawer shows safe summaries. It is not yet clear whether a shop owner wants more detail or less.
4. **Money colour discipline.** Brass is reserved for money, but the Khata table currently also uses the warning family for balances; a single rule should be chosen and applied everywhere.
5. **Verification coverage.** Only login, dashboard and the assistant were checked visually at more than one width. Products, inventory, orders, customers, reports, approvals and settings were verified by build and token review.
