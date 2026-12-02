# Text contrast check — December 2, 2026

Reference: [WCAG 2.2, Understanding SC 1.4.3 Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html). Normal text requires 4.5:1; large text requires 3:1. Placeholder text is included. Truly inactive controls are exempt. A rounded value must not be used to pass a value below the threshold.

## Findings and changes

- Existing muted text `#65635d` over card stock `#e3ddd1`: 4.442:1, below 4.5.
- Existing placeholders `#a9a59d` over input surface `#fafaf7`: 2.347:1, below 4.5.
- Changed the shared muted token to `#5c5a54`; changed both placeholder rules to that token and explicitly set placeholder opacity to 1. Typography, layout and theme remain consistent.

| Combination after change | Contrast (rounded for display) |
| --- | --- |
| Ink `#11110f` / canvas `#f0ece3` | 16.03:1 |
| Muted `#5c5a54` / canvas `#f0ece3` | 5.85:1 |
| Muted `#5c5a54` / card `#e3ddd1` | 5.10:1 |
| Placeholder `#5c5a54` / input `#fafaf7` | 6.59:1 |
| Wine `#641f28` / canvas `#f0ece3` | 10.07:1 |
| Light `#f0ece3` / wine `#641f28` | 10.07:1 |

Ratios use sRGB relative luminance, linearization, and `(Llighter + 0.05) / (Ldarker + 0.05)`. Runtime checks used computed browser styles, not sampled antialiased screenshot pixels. Transparent foreground/background colors were composited over the ancestor background stack. Any non-solid background or ancestor opacity was marked for separate review rather than automatically passed.

## Local runtime sample

Checked home, signup, login, dashboard, questionnaire, weekly registration and all eight DEBUG match-card states. 489 text/control/placeholder samples were checked; no below-threshold active text was found. Minimum sampled contrast: 5.0990678883:1. There were no unresolved background-image/opacity cases among checked active text. Three disabled preview action buttons were excluded, not counted as passing. The existing account used for the authenticated sample was a fictional local account; no live student data was accessed.

Scope: these rendered local pages and states, not every organizer/error/hover/browser/user-generated-content combination. This checks text contrast only, not full WCAG conformance, keyboard access, non-text control boundaries, or deployment. The CSS change must be merged and deployed before the public staging/production site can be claimed to contain the fix.
