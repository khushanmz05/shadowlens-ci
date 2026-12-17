---
name: ShadowLens
description: Awareness levels for AI-assistant transcripts; the classifier proposes, an admin decides.
colors:
  shell: "#12324a"
  shell-hover: "#1b4462"
  shell-ink: "#d9e6ef"
  ground: "#f4f6f7"
  surface: "#ffffff"
  ink: "#14212b"
  muted-ink: "#566673"
  hairline: "#dfe5e9"
  field-edge: "#7f8e9a"
  on-dark: "#ffffff"
  focus: "#2f6fa3"
  flagged: "#d64040"
  flagged-bg: "#fbe7e7"
  flagged-ink: "#9e2323"
  review: "#e8a317"
  review-bg: "#fdf3dc"
  review-ink: "#7a5200"
  cleared: "#2e8b57"
  cleared-bg: "#e6f3ec"
  cleared-ink: "#1f6b41"
  quality-poor: "#7499b8"
  quality-weak: "#55809f"
  quality-adequate: "#3b6787"
  quality-good: "#264e6b"
  quality-excellent: "#12324a"
  quality-missing: "#7a8894"
typography:
  display:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 700
    lineHeight: 1.25
  headline:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1.33
  count:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1
    fontFeature: "tnum"
  title:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 700
    lineHeight: 1.5
  title-sm:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 700
    lineHeight: 1.5
  body:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  body-sm:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.43
  meta:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1.33
rounded:
  swatch: "3px"
  sm: "6px"
  md: "8px"
  lg: "10px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  card-y: "14px"
  lg: "16px"
  section: "20px"
  page-y: "24px"
  page-x-sm: "32px"
  page-x-lg: "40px"
components:
  button-primary:
    backgroundColor: "{colors.shell}"
    textColor: "{colors.on-dark}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.lg}"
    padding: "0 14px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.shell-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "0 14px"
    height: "36px"
  button-secondary-hover:
    backgroundColor: "{colors.ground}"
  button-destructive:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.flagged-ink}"
    rounded: "{rounded.lg}"
    padding: "0 14px"
    height: "36px"
  button-destructive-hover:
    backgroundColor: "{colors.flagged-bg}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "4px 10px"
    height: "40px"
  filter-select:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.lg}"
    height: "36px"
  badge-flagged:
    backgroundColor: "{colors.flagged-bg}"
    textColor: "{colors.flagged-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "24px"
  badge-review:
    backgroundColor: "{colors.review-bg}"
    textColor: "{colors.review-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "24px"
  badge-cleared:
    backgroundColor: "{colors.cleared-bg}"
    textColor: "{colors.cleared-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "24px"
  badge-false-alarm:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.muted-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "24px"
  badge-neutral:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.muted-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "24px"
  surface-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "16px"
  nav-item:
    textColor: "{colors.shell-ink}"
    typography: "{typography.body}"
    rounded: "{rounded.lg}"
    padding: "0 10px"
    height: "40px"
  nav-item-hover:
    backgroundColor: "{colors.shell-hover}"
    textColor: "{colors.on-dark}"
  nav-item-active:
    backgroundColor: "{colors.on-dark}"
    textColor: "{colors.shell}"
  error-box:
    backgroundColor: "{colors.flagged-bg}"
    textColor: "{colors.flagged-ink}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
---

# Design System: ShadowLens

## Overview

**Creative North Star: "The Awareness Map"**

ShadowLens borrows the language of European weather-warning maps: one level, one colour, one pictogram per hazard, read at a glance by anyone who has seen a Meteoalarm forecast. The world lends colour, pictograms, type and one signature element (the awareness strip). It never lends layout or controls: everything else is a standard, quiet work tool of white surfaces on a cool light ground, framed by a slate-blue shell.

The density is that of a daily check-in tool used on office monitors. Each page leads with its answer (a title, a one-line description saying what is counted and over which period, then counts or a summary) and puts details underneath in hairline-bordered surfaces and tables. One family (Atkinson Hyperlegible) at two weights carries every word; every number is tabular. Depth comes from tone and hairlines, not shadows; only floating layers (menus, dialogs, the chart tooltip) lift off the page.

Colour is a signal and nothing else. Red, amber and green mean an awareness level or the matching verdict, and every coloured mark is repeated in words. The single exception is dark red text (and its pale tint) for error messages and for actions that delete something.

**Key Characteristics:**
- Slate shell, cool light ground, white surfaces, hairline borders.
- Severity colours reserved for levels and verdicts; always paired with a text label.
- One typeface, regular and bold only, tabular figures everywhere numbers appear.
- Flat data surfaces at 10px radius; shadows only on floating layers.
- One orchestrated motion moment: the awareness strip reveals left to right.
- WCAG 2.2 AA throughout, verified by `scripts/check-contrast.py`.

## Colors

A calm slate-and-paper neutral system with a three-step warning scale held in reserve for meaning.

### Primary
- **Warning-map Slate** (shell, #12324a): the sidebar, the mobile top bar, the primary button fill, the selected item in a select list, the selected-day ring on the strip, link text (Review, back links), the caret, and the selection tint (20% mix). White on it is 13.28:1.
- **Deep Slate Hover** (shell-hover, #1b4462): hover fill for nav items, the menu button and the primary button. Shell-ink on it is 8.06:1.
- **Slate Mist** (shell-ink, #d9e6ef): resting nav text and organisation name on the shell (10.45:1), and the fill of the sidebar's attention-count pill (shell text on it, 10.45:1).

### Severity (levels and verdicts only)
Each level has three tones: a strong colour for dots, strip cells and legend swatches; a pale background; and a dark ink for text on that background.
- **Flagged Red** (flagged #d64040, flagged-bg #fbe7e7, flagged-ink #9e2323): Flagged level and Confirmed incident verdict. Ink on tint 6.51:1; white on the strong red (strip cells) 4.50:1.
- **Review Amber** (review #e8a317, review-bg #fdf3dc, review-ink #7a5200): Needs review level. Ink on tint 6.27:1. Strip cells put ink (#14212b) on the strong amber, 7.55:1. The strong amber is never used for text or on its own (2.17:1 on white).
- **Cleared Green** (cleared #2e8b57, cleared-bg #e6f3ec, cleared-ink #1f6b41): Cleared level and the "all cleared or false alarm" day. Ink on tint 5.68:1.

### Usage quality scale
An ordered single-hue slate ramp, light (poor) to dark (excellent), never a severity: quality-poor #7499b8 (3.00:1 on white), quality-weak #55809f (4.22:1), quality-adequate #3b6787 (6.04:1), quality-good #264e6b (8.81:1), quality-excellent #12324a (13.28:1). Transcripts with no quality label use a hatched neutral (quality-missing #7a8894 striped over ground at 135deg), never a quality colour.

### Neutral
- **Cool Ground** (ground, #f4f6f7): page background, table header tint (60%), hover tint on rows and secondary buttons, read-only fields, neutral badges, skeleton blocks.
- **Paper White** (surface, #ffffff): every card, section, table container, dialog, toast and field.
- **Ink** (ink, #14212b): all primary text; 16.38:1 on surface, 15.11:1 on ground.
- **Muted Ink** (muted-ink, #566673): descriptions, meta lines, table headers, hazard pictograms, axis labels; 5.93:1 on surface, 5.47:1 on ground. Also the dashed drop-zone border (75%) and scrollbar thumb (45% mix).
- **Hairline** (hairline, #dfe5e9): every card border, table row divider and section divider. Decorative, not a control edge.
- **Field Edge** (field-edge, #7f8e9a): the border of inputs, selects and textareas, kept at 3:1 for WCAG 1.4.11 (3.37:1 on surface, 3.11:1 on ground).
- **Focus Blue** (focus, #2f6fa3): the focus ring only (5.35:1 on surface, 4.94:1 on ground), plus the drop-zone border and icon while files are dragged over.
- **On-dark White** (on-dark, #ffffff): text and marks on the shell and on solid flagged cells; the active nav item's fill.

### Named Rules
**The One Meaning Rule.** Red, amber and green mean a level or its verdict and nothing else, on every page. The only exception is dark red text (flagged-ink, with flagged-bg behind it) for error messages and for delete actions; never as a fill or a dot outside a level.

**The Words First Rule.** Colour only repeats what the words already say. Every dot, chip and strip cell carries a text label or an accessible name; pale states carry a drawn mark (a check for cleared, a question mark for not assessed) so they never differ by colour alone.

**The Contrast Gate Rule.** Tokens stay as 6-digit hex in `index.css` so `scripts/check-contrast.py` can check every text and focus pair; a palette change that fails it does not ship.

## Typography

**Display Font:** Atkinson Hyperlegible (with system-ui, sans-serif)
**Body Font:** Atkinson Hyperlegible
**Label/Mono Font:** none; the same family with tabular figures

**Character:** A single hyperlegible family, self-hosted at 400 and 700 only, chosen for unambiguous letterforms on a tool where misreading a number matters. Hierarchy comes from size and weight, never from a second face, italics or letter-spacing.

### Hierarchy
- **Display** (700, 28px, 1.25): the page title in the page header; balanced wrapping.
- **Headline** (700, 24px): the signed-out card title (Sign in, Invite).
- **Count** (700, 26px, line-height 1, tabular): the number in a count tile, followed by muted words saying what it counts.
- **Title** (700, 17px): section headings (Organisation sections, Files, By hazard, Quality by period).
- **Title small** (700, 16px): card headings inside a page (Findings, Metrics, Conversation, Your verdict, Danger zone, the strip title, empty and error state titles).
- **Body** (400, 15px, 1.5): the base size for body, table cells, page descriptions, nav items, fields on auth pages, filter selects.
- **Body small** (400 or 700, 14px): buttons (bold), field labels, descriptions inside cards, error boxes, dialog text.
- **Meta** (400 or 700, 13px): table column headers (bold, muted), uploader lines, legend items, hints, the strip's date range.
- **Label** (700, 12px): badges, strip-cell day numbers, chart axis labels and value labels. This is the floor.

### Named Rules
**The 12px Floor Rule.** No text renders below 12px anywhere, including chart axes and legends.

**The Tabular Rule.** Every number (`td`, `th`, `time`, `data`, counts, percentages, dates) uses tabular figures and sits right-aligned in its column, one line per row.

**The Two Weights Rule.** Only 400 and 700 are loaded; no synthesised weights or styles (`font-synthesis: none`).

## Layout

Desktop first (designed 1280 to 1920, usable at 1024 and 390).

- **Frame:** from 1024px a 232px slate sidebar sits beside the page in a two-column grid, sticky and full height. Below 1024px a sticky 56px slate top bar holds a 40px menu button, the logo and the organisation name; the menu opens the same sidebar in a 264px left sheet (max 85vw).
- **Evaluation area** (`/evaluation`, internal evaluators only): a full-width slate top bar with the logo, "Evaluation" and its own two links instead of the sidebar, so it is never mistaken for an organisation's dashboard. Same container, sections and tables. Right, wrong, better and worse are said in words, never in severity colours.
- **Page container:** every page uses the same container: centred, max 1240px, padding 16px (phone), 32px (from 640px), 40px (from 1024px) horizontally, 24px vertically (32px from 1024px), a single-column grid with a 20px gap. The left edge of every page is the same.
- **Narrower columns stay left-aligned inside the 1240px container:** Upload's column is max 1040px, The Organisation pages use the full width; the Organisation overview is a strip of key facts, then "Worth checking" (only when there is something, in neutral colours), then a wide and a narrow column of panels whose titles open their pages. They do not re-centre, so titles line up from page to page.
- **Signed-out pages:** ground background, a 400px centred column, logo above one white card (20px padding, 28px from 640px), 40px top padding (64px from 640px).
- **Detail page:** main column plus a 300px margin (verdict, history, retention) from 1280px; the margin is sticky. Below that the margin stacks under the main column.
- **Rhythm:** 20px between page blocks; 14px between count tiles; 16px card padding (14px vertical on count tiles); 12px gaps inside cards; 8px between controls.
- **Reflow:** layouts reflow in whole grid columns: count tiles go 1 to 3 (or 2) columns at 640px; key-value grids go 1, 2, 3 columns at 640 and 1024; the strip shows 7 columns on phones, 15 (30-day) or all days from 768, and all days in one row from 1280. Tables keep a minimum width and scroll horizontally inside a focusable, labelled region.
- **Measure:** prose descriptions in empty states and danger zones are capped at 65ch (`max-w-prose`).

## Elevation & Depth

Flat by default. Data surfaces (cards, sections, tables, counts, the strip) have no shadow: depth is a white surface with a 1px hairline border on the cool ground. Only layers that float above the page cast a shadow.

### Shadow Vocabulary
- **Popover** (Tailwind `shadow-md` plus a 1px ink ring at 10%): select lists and dropdown menus.
- **Dialog** (Tailwind `shadow-lg` plus a 1px ink ring at 10%): confirmation dialogs.
- **Chart tooltip** (`box-shadow: 0 6px 20px -8px color-mix(in srgb, var(--color-ink) 35%, transparent)`): the hover card on the quality chart.

### Named Rules
**The Flat Data Rule.** Anything that holds data sits flat on the ground with a hairline; a shadow means "this floats and will go away".

## Shapes

Gently rounded, hairline-edged rectangles. Surfaces, buttons and fields share the 10px radius; small pills inside them (badges, strip cells, error boxes) step down to 8px; legend swatches are 3px; the attention-count pill and dots are fully round. Borders are 1px: hairline for surfaces and dividers, field edge for controls, a 2px dashed muted-ink border for the drop zone (solid focus blue while dragging), a dashed hairline for empty strip days. No gradients, no glass, no coloured side borders; the only pattern is the 135deg hatch for missing quality labels.

Pictograms are lucide line icons at 1.75 stroke (16 to 20px, 18px in nav and hazard labels), always beside a text label, in muted ink or the current text colour.

## Components

### Buttons
Quiet, bold-labelled, one primary per page header.
- **Shape:** 10px radius, 36px tall (32px small, 36 or 32px square icon buttons), 14px horizontal padding, 14px bold label, 16px icon with an 8px gap.
- **Primary:** shell fill, white text; hover shell-hover. Used for the page's main action (Upload transcripts) and confirm actions in dialogs.
- **Secondary:** white with a hairline border, ink text; hover ground. Download PDF, Mark as false alarm, Try again, Choose files, Revoke, Remove, Cancel.
- **Destructive:** white with a flagged-ink border at 40%, flagged-ink text; hover flagged-bg. Delete transcript, Delete organisation, and Confirm incident (the verdict that takes the flagged colour). Removing access (Revoke an invitation, Remove a member, Leave) uses secondary buttons that open a confirmation dialog.
- **Ghost / Link:** ghost is ink on transparent with a ground hover; link is shell text, underlined on hover.
- **Focus / Disabled:** a 2px focus-blue ring offset 2px; disabled is 50% opacity with no pointer events. Pointer cursor on every button and select.

### Badges (level and verdict chips)
- **Style:** 24px tall, 8px radius, 8px padding, 12px bold. Flagged, Needs review and Cleared use their tint and ink, with an 8px dot in the strong colour before the word. Confirmed incident uses the flagged tint without a dot. False alarm is white with a hairline border and muted text. No verdict and Unknown are ground with muted text.
- **Verdict tooltip:** the title names who decided and when ("Confirmed by Name · 24 Nov 2026").

### Hazard label (signature)
One lucide pictogram per hazard (Privacy leak: lock; Fraud: banknote; Illegal content: ban; Policy violation: shield-x; Other illegal request: circle-alert) at 18px and 1.75 stroke in muted ink, followed by the hazard name in ink. Never a pictogram alone.

### Awareness strip (signature)
- **Structure:** a white card titled "Highest unresolved level per day" with the date range at right, one button per day, and a legend underneath.
- **Cells:** 44px minimum height, 8px radius, day number (12px bold, tabular) over the weekday (or "Today"). Flagged: solid red, white text. Needs review: solid amber, ink text. Cleared: green tint, green ink, a check mark. Not assessed: ground with hairline border and a question-mark icon. No transcripts: white with a dashed hairline border.
- **States:** today has a 2px ink outline (focus-blue when focused); a selected day has a 2px shell ring offset 2px and `aria-pressed`; hover darkens by 5%. Each cell's accessible name states the weekday, date, status in words, count and "today".
- **Motion:** on first render only, cells reveal left to right (420ms, cubic-bezier(0.16, 1, 0.3, 1), 6px rise, 18ms stagger), only under `prefers-reduced-motion: no-preference`.

### Counts
A white card with a hairline border, 10px radius, 16px by 14px padding: the number at 26px bold ink, then muted words saying what it counts. On Needs attention each count leads with a 14px level dot, and the three counts are three different levels. Periods are named in the page description, and no count shows a change versus a previous period.

### Cards / Containers
- **Corner Style:** 10px.
- **Background:** surface on ground.
- **Shadow Strategy:** none (see Elevation).
- **Border:** 1px hairline; sections with a header separate it from content with a hairline.
- **Internal Padding:** 16px; section headers 16px by 12px.
- **Danger zone:** a plain card titled "Danger zone" with a muted explanation and a destructive button at the right, the same on the transcript page and the Organisation page. No red fill or red border on the card.

### Tables
Transcript tables share one header and cell rhythm: column headers 13px bold muted ink on a 60% ground tint, sentence case; cells 15px with 12px vertical and 10px horizontal padding (16px from 1280px); hairline row dividers; a faint ground hover. The file name is the row's link (bold ink, shell and underlined on hover) with "uploaded by Name" in 13px muted ink underneath. Confidence and Received are right-aligned and tabular. A missing value shows a muted dash on screen and "Unavailable" to screen readers, never zero. Wide tables scroll inside a focusable region named after the table.

### Inputs / Fields
- **Style:** white (transparent on surface) with a 1px field-edge border, 10px radius, ink text, muted placeholder. Auth fields are 40px tall at 15px; the verdict note is a textarea of at least 80px at 15px. Labels sit above in 14px bold ink; hints below in 13px muted ink.
- **Focus:** border turns focus blue plus a 2px focus-blue ring.
- **Error / Disabled:** invalid fields take a flagged-ink border and a 20% flagged-ink ring and are described by the form's one error box. Read-only fields are ground with muted text and are never marked invalid. Disabled is 50% opacity.
- **Filter select:** a 36px white select at 15px whose trigger shows its own name in muted ink before the value ("Period Last 14 days"); the open list highlights the item with a shell fill and white text.

### Error box and states
- **Error box:** flagged-bg with flagged-ink text at 14px, 8px radius, 8 to 10px by 12px padding, an alert triangle on forms; `role="alert"`; one remedy per error. Used in dialogs, forms and organisation sections.
- **Empty state:** a white hairline card, centred, 48px vertical padding: a 16px bold title saying what is missing, a muted description, and at most one next action.
- **Error state:** the same card with a muted alert icon, "This page couldn't load", the user-facing reason and a secondary "Try again" button.
- **Loading:** skeleton rows on ground tint inside a white hairline card, matching the final layout, with `aria-busy`.
- **Toasts:** bottom right, white with hairline border, ink text, neutral icons; they confirm what happened and never use severity colours.

### Confirmation dialog
Every irreversible action goes through an in-app dialog: title as a question ("Delete Acme?"), a description that names exactly what is lost, Cancel plus a confirm button labelled with the action. Deleting an organisation requires typing its name. While the request runs the dialog ignores Escape and outside clicks; a failure stays in the dialog as an error box.

### Navigation
- **Sidebar:** slate shell, 14px by 20px padding: logo (white mark and wordmark), organisation switcher, then nav items. Items are 40px minimum, 10px radius, 15px with an 18px icon. Resting: shell-ink text; hover: shell-hover fill and white text; active: white fill with bold shell text. Needs attention carries a round shell-ink pill with the unreviewed count (12px bold, tabular). On `/organisation` pages, Organisation goes bold without a fill and unfolds its pages below: indented under a thin line, text only, 36px minimum (40px in the phone menu), the open page with the white fill. Items scroll on short screens; the switcher and the user stay in view. The signed-in user and sign-out sit at the bottom.
- **Mobile:** the slate top bar and the same sidebar in a sheet, which closes on navigation.
- **Focus on the shell:** a 2px white ring offset over the shell colour. Nav items use an inset ring instead, because their list scrolls.

### Page header
Title (28px bold) and a one-line muted description at 15px that says what is counted and over which period; the page's controls and its primary action sit at the right, wrapping beneath on narrow screens. Detail pages place a bold shell back link ("All transcripts") above the title.

### Quality chart
Stacked bars in the quality ramp, a labelled y axis ("Transcripts") and x axis at 12px muted ink, the average score above each bar at 12px bold, a legend including the hatched "No quality label", a one-line caption explaining the encoding and keyboard use, and the same numbers in a collapsible table underneath.

## Do's and Don'ts

### Do:
- **Do** put every page inside the 1240px container with the 16 / 32 / 40px side padding, and keep narrower columns (1040px, 880px) left-aligned in it.
- **Do** say what every number counts and over which period, in the label or the page description.
- **Do** use the level badge, hazard label and verdict badge components for every level, hazard and verdict, so they read the same on every page.
- **Do** pair every colour, dot and pictogram with words; give pale states a drawn mark.
- **Do** show missing values as "Unavailable" (or a muted dash with an "Unavailable" screen-reader label), never as zero.
- **Do** use the 2px focus-blue ring (white on the shell) on every interactive element, keep targets at least 24px (40px for nav and auth fields), and give wide tables a focusable, labelled scroll region.
- **Do** route every irreversible action through the confirmation dialog, and report success with a neutral toast.
- **Do** keep field and control edges at field-edge (3:1) and run `scripts/check-contrast.py` after any token change.
- **Do** use the vocabulary of `docs/glossary.md`: prediction, finding, hazard, confidence, Flagged / Needs review / Cleared, verdict (Confirmed incident / False alarm), No verdict, awaiting a verdict, incident (confirmed only), Needs attention, received, uploaded by.

### Don't:
- **Don't** use eyebrow or kicker labels above titles, hero banners, or hero-metric templates.
- **Don't** build rows of identical stat cards; a count tile earns its place only by counting something different from its neighbours, and report totals go in a table row, not a card per number.
- **Don't** use `window.confirm`, `window.prompt` or `window.alert`; use the confirmation dialog.
- **Don't** set any text below 12px.
- **Don't** use red, amber or green for anything but levels and verdicts; dark red text for errors and delete actions is the only exception, never as a fill or a dot.
- **Don't** use a colour outside the tokens in `index.css`, gradients, glass, tinted icon tiles, or coloured side borders on cards.
- **Don't** put shadows on data surfaces.
- **Don't** use unicode glyphs as icons, or a pictogram without its label.
- **Don't** show placeholder, "soon" or dead controls, invented numbers, or fake status.
- **Don't** animate anything beyond the strip reveal and standard hover and focus transitions; respect `prefers-reduced-motion`.
- **Don't** present a prediction as a fact: a flagged transcript is not an incident until an admin confirms it.
