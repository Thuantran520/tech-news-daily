---
name: Tech News Daily
description: AI-powered bilingual tech news summaries and clustering.
colors:
  primary: "#38bdf8"
  secondary: "#0284c7"
  emerald: "#10b981"
  rose: "#f43f5e"
  amber: "#f59e0b"
  purple: "#a855f7"
  bg-dark: "#0b1120"
  bg-card: "#131d31"
  bg-elevated: "#1e293b"
  text-primary: "#f8fafc"
  text-secondary: "#cbd5e1"
  text-muted: "#94a3b8"
typography:
  display:
    fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', sans-serif"
    fontWeight: 700
    lineHeight: 1.2
  body:
    fontFamily: "'Plus Jakarta Sans', sans-serif"
    lineHeight: 1.6
  mono:
    fontFamily: "'JetBrains Mono', monospace"
rounded:
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  full: "9999px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "10px 20px"
  button-emerald:
    backgroundColor: "{colors.emerald}"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "10px 20px"
  card-glass:
    backgroundColor: "{colors.bg-card}"
    rounded: "{rounded.lg}"
    textColor: "{colors.text-primary}"
---

# Design System: Tech News Daily

## Overview

**Creative North Star: "The Cybernetic Command Center"**

The visual language is deep, dimensional, and atmospheric with glowing accents, focusing on tech-heavy, neon-infused efficiency and dark mode dominance. We rely on layered depth and frosted glassmorphism for precise data delivery, creating an environment that feels like an advanced executive HUD. We reject flat, paper-like design entirely.

**Key Characteristics:**
- Deep Midnight Slate backgrounds anchoring neon data points.
- Glassmorphic panels with subtle, ambient drop shadows.
- Distinctly high-tech typography pairing (Space Grotesk + Plus Jakarta Sans).
- Fluid morphing and glowing interactive states.

## Colors

The palette is anchored by deep, absorbing darks contrasted against highly saturated electric accents.

### Primary
- **Electric Cyan** (`#38bdf8`): The main interactive and highlighting color. Used for links, primary buttons, and key data points.

### Secondary
- **Deep Cyan** (`#0284c7`): Used for hover states and gradient depth on primary elements.
- **Neon Emerald** (`#10b981`): Used for success states, Vietnamese tags, and positive trends.
- **Alert Rose** (`#f43f5e`): Used for critical alerts, YouTube tags, and error states.
- **Warning Amber** (`#f59e0b`): Used for pending states and warnings.
- **Science Purple** (`#a855f7`): Used to denote AI, science, or advanced features.

### Neutral
- **Deep Midnight Slate** (`#0b1120`): The universal background for the application.
- **Card Surface** (`#131d31`): The base color for glass panels and content cards.
- **Elevated Surface** (`#1e293b`): Used for dialogs, popovers, and elevated widgets.
- **Text Primary** (`#f8fafc`): Crisp white for all main reading text and headings.
- **Text Secondary** (`#cbd5e1`): Slightly dimmed for metadata and secondary content.

### Named Rules
**The Neon Contrast Rule.** Saturated accent colors must always sit on top of deep dark neutrals. Do not mix mid-tones; the contrast between the dark void and the glowing neon is the essence of the system.

## Typography

**Display Font:** Space Grotesk (with Plus Jakarta Sans fallback)
**Body Font:** Plus Jakarta Sans (with sans-serif fallback)
**Label/Mono Font:** JetBrains Mono

**Character:** Technical, crisp, and highly legible. Space Grotesk brings a machine-like precision to headings, while Plus Jakarta Sans ensures smooth reading for long-form summaries.

### Hierarchy
- **Display** (700, 1.2): Space Grotesk. Used for article titles, section headers, and important numbers.
- **Headline** (700, 1.2): Space Grotesk. Sub-section headers.
- **Title** (600, 1.3): Space Grotesk. Card titles.
- **Body** (400/500, 1.6): Plus Jakarta Sans. Used for all article summaries and descriptive text.
- **Label** (700, 10.5px, 0.04em, uppercase): Space Grotesk. Used for tags, badges, and button labels.

### Named Rules
**The Tech Grotesk Rule.** Space Grotesk is strictly reserved for structural elements (headings, buttons, tags). Body text must always use the highly readable Plus Jakarta Sans.

## Layout

The layout uses a constrained max-width container (`1400px`) centered on the screen with `24px` padding. Content flows vertically with a focus on single-column reading efficiency on mobile, expanding to modular grid layouts on desktop. A responsive bottom navigation bar appears on mobile for rapid switching between modes.

## Elevation & Depth

Layered and glowing. Shadows are ambient, highlighting depth and interaction.

### Shadow Vocabulary
- **Card Shadow** (`0 4px 20px rgba(0, 0, 0, 0.3)`): Ambient depth for all glass panels and standard cards.
- **Glass Shadow** (`0 8px 32px rgba(0, 0, 0, 0.4)`): Deep elevation for overlays, modals, and major structural panels.
- **Neon Glow** (`0 4px 14px 0 rgba(59, 130, 246, 0.39)`): Colored, glowing shadows used on primary buttons and active states to simulate light emission.

### Named Rules
**The Atmospheric Depth Rule.** Elements do not cast sharp, directional shadows. Depth is achieved through diffuse, ambient shadows that blend into the dark background, or through colored neon glows on interactive elements.

## Shapes

Forms are geometric but approachable, relying on consistent radii.

- **Buttons and Inputs:** Medium radius (`12px`).
- **Cards and Panels:** Large radius (`16px`) for structural containers.
- **Tags and Badges:** Fully rounded (`9999px`) pill shapes.

## Components

Sleek and responsive, with fluid morphing and glowing hover states.

### Buttons
- **Shape:** Medium radius (`12px`).
- **Primary:** Electric Cyan to Deep Cyan gradient, with a pronounced cyan neon glow. Text is pure white.
- **Hover / Focus:** Lifts up (`translateY(-2px)`) with an intensified glowing shadow.
- **Secondary / Ghost:** Transparent backgrounds with subtle borders or text colors that illuminate upon hover.

### Chips
- **Style:** Fully rounded pills (`9999px`), uppercase technical font, heavily tracked.
- **State:** Highly transparent colored backgrounds (`rgba(..., 0.12)`) with bright text and a slightly opaque border, matching their semantic intent.

### Cards / Containers
- **Corner Style:** Large radius (`16px`).
- **Background:** Solid dark blue (`#131d31`) combined with subtle translucent borders to simulate glass.
- **Shadow Strategy:** Card Shadow for ambient depth.
- **Border:** Thin, light border (`rgba(148, 163, 184, 0.12)`) to catch the light.
- **Internal Padding:** `24px`.

### Inputs / Fields
- **Style:** Deep background (`#0b1120`), strong border (`1px solid rgba(148, 163, 184, 0.22)`), medium radius (`12px`).
- **Focus:** Border illuminates Electric Cyan with a subtle outer glow.

## Do's and Don'ts

### Do:
- **Do** use the established gradient and glow combinations for primary calls to action.
- **Do** maintain a strict dark mode environment; never introduce large areas of white or light gray.
- **Do** use morphing animations for component entry and exit.

### Don't:
- **Don't** use flat, shadowless cards. Every surface must have some ambient depth.
- **Don't** apply Space Grotesk to paragraph text; it hinders readability.
- **Don't** mix neon colors arbitrarily; adhere to the semantic mapping (Primary for action, Emerald for positive/VN, Rose for alerts/YT).
