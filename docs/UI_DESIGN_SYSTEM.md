# AVS interface design system

Driver Mode prioritizes one measurement and the highest priority application state. Engineering Mode uses a persistent section list, a shared status bar and two columns of task panels. Both use local CSS, inline SVG symbols and system fonts. No build step, remote fonts or network assets are required.

## Palette

| Role | Value | Use |
| --- | --- | --- |
| Background | `#0B1018` | Canvas and dark text on status fills |
| Surface | `#131C28` | Instrument footer, navigation, panels |
| Elevated surface | `#192433` | Inputs, buttons and table headers |
| Border | `#263548` | Separators and inactive arcs |
| Accent | `#38BDF8` | Navigation, primary actions, provenance and chart |
| Primary | `#F1F5F9` | Values and headings |
| Secondary | `#94A3B8` | Labels and supporting text |
| Clear | `#22C55E` | Clear range and local availability |
| Caution | `#EAB308` | Level 1 and blocked work |
| Warning | `#F97316` | Level 2 |
| Danger | `#EF4444` | Level 3, impact and fault |
| Offline | `#64748B` | Inactive connection graphic |

State names accompany color. A dash means unavailable. The four schematic bands encode confirmed levels 0 through 3 by lighting one through four arcs. The car is a fixed reference for one ultrasonic reading. No target count, location or heading is inferred.

## Layout and interaction

- Use Inter with a system sans-serif fallback and JetBrains Mono with DejaVu Sans Mono or monospace for measurements and identifiers. Use tabular digits, 14 px supporting text and short uppercase technical labels.
- The Driver instrument uses dynamic viewport height. At 800×480 the header, measurement and four indicators share one screen. At 390×844 the diagram sits below the number and the indicators form two rows.
- Engineering uses 16 px gutters, 20 px panel padding, 12 px corners and 44 px minimum controls. Below 991 px the rail becomes wrapping links. At 750 px and below panels stack. Wide tables scroll inside their panel. Long identifiers wrap.
- Keep focus outlines, accessible names, current-page markers and text outcomes. No motion is required. Respect reduced motion. Show a loading or empty message before data arrives and give reasons for disabled jobs.
- The active stylesheet is `web/static/web/css/workbench.css`. The pre-existing local edits to `app.css` remain separate. The static size test counts both files.
