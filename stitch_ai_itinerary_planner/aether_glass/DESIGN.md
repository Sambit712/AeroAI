---
name: Aether Glass
colors:
  surface: '#0c1324'
  surface-dim: '#0c1324'
  surface-bright: '#33394c'
  surface-container-lowest: '#070d1f'
  surface-container-low: '#151b2d'
  surface-container: '#191f31'
  surface-container-high: '#23293c'
  surface-container-highest: '#2e3447'
  on-surface: '#dce1fb'
  on-surface-variant: '#bacac5'
  inverse-surface: '#dce1fb'
  inverse-on-surface: '#2a3043'
  outline: '#859490'
  outline-variant: '#3c4a46'
  surface-tint: '#3cddc7'
  primary: '#57f1db'
  on-primary: '#003731'
  primary-container: '#2dd4bf'
  on-primary-container: '#00574d'
  inverse-primary: '#006b5f'
  secondary: '#ddb7ff'
  on-secondary: '#490080'
  secondary-container: '#6f00be'
  on-secondary-container: '#d6a9ff'
  tertiary: '#d7d6ff'
  on-tertiary: '#1000a9'
  tertiary-container: '#b6b8ff'
  on-tertiary-container: '#3636c4'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#62fae3'
  primary-fixed-dim: '#3cddc7'
  on-primary-fixed: '#00201c'
  on-primary-fixed-variant: '#005047'
  secondary-fixed: '#f0dbff'
  secondary-fixed-dim: '#ddb7ff'
  on-secondary-fixed: '#2c0051'
  on-secondary-fixed-variant: '#6900b3'
  tertiary-fixed: '#e1e0ff'
  tertiary-fixed-dim: '#c0c1ff'
  on-tertiary-fixed: '#07006c'
  on-tertiary-fixed-variant: '#2f2ebe'
  background: '#0c1324'
  on-background: '#dce1fb'
  surface-variant: '#2e3447'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  title-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '500'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  label-sm:
    fontFamily: Geist
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.05em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  unit: 4px
  container-max: 1440px
  gutter: 24px
  margin-desktop: 64px
  margin-mobile: 16px
---

## Brand & Style

This design system targets a high-end, technical audience seeking a sophisticated AI-driven workspace. The aesthetic is rooted in **Dark Glassmorphism**, emphasizing depth, transparency, and luminous accents against a deep, infinite void.

The visual narrative centers on "The Intelligent Layer"—UI elements that feel like floating panes of interactive light. The emotional response is one of calm focus, high-tech precision, and premium exclusivity. By utilizing frosted textures and vibrant gradients, the interface moves away from flat corporate norms toward a more immersive, cinematic experience.

## Colors

The palette is anchored by a deep navy core (`#020617`), providing a high-contrast foundation for translucent layers. 

- **Primary & Secondary:** A vibrant transition from Teal to Purple creates an "AI energy" signature used for primary actions and data visualizations.
- **Glass Surfaces:** Backgrounds are not solid; they use a semi-transparent Slate (`rgba(15, 23, 42, 0.6)`) to allow underlying gradients or glows to bleed through subtly.
- **Status Colors:** 
    - **Approved:** Emerald-400 for success.
    - **Needs Revision:** Amber-400 for warnings.
    - **Error:** Rose-500 for critical issues.

## Typography

This design system utilizes **Inter** for its systematic clarity and excellent legibility in dark environments. For technical metadata and status labels, **Geist** is introduced to provide a precise, developer-centric feel.

- **Scale:** Large display titles use tight tracking (-0.02em) to feel impactful and "engineered."
- **Contrast:** Use white (900/50 opacity) for primary text and Slate-400 for secondary text to maintain hierarchy without straining the eyes.
- **Rendering:** Anti-aliasing should be forced for all light-on-dark text to preserve stroke weight.

## Layout & Spacing

The layout follows a **Fluid Grid** model with a 12-column structure for desktop. To emphasize the floating nature of the UI, margins are generous, allowing the background depth to be visible.

- **Rhythm:** An 8px base grid drives all component dimensions, while a 4px "half-step" is used for fine-tuning icons and labels.
- **Padding:** Glass cards should never have cramped content; use a minimum of 24px internal padding to maintain the "airy" premium feel.
- **Breakpoints:**
  - Mobile: < 768px (4 columns)
  - Tablet: 768px - 1024px (8 columns)
  - Desktop: > 1024px (12 columns)

## Elevation & Depth

Depth is achieved through **Stacking and Blurs** rather than traditional black shadows.

1.  **Backdrop Blur:** Every floating surface must apply a `backdrop-filter: blur(12px)`.
2.  **Edge Treatment:** Apply a 1px solid border with a linear gradient (Top-Left: `white/20%` to Bottom-Right: `white/5%`). This creates a "rim light" effect on the edge of the glass.
3.  **Shadows:** Use large, low-opacity "Ambient Glows" instead of shadows. Use a primary color tint (e.g., `rgba(45, 212, 191, 0.1)`) for shadows of active or high-priority elements.
4.  **Z-Indexing:** 
    - Base: Background navy.
    - Level 1: Main content cards (12px blur).
    - Level 2: Modals and Popovers (20px blur + subtle outer glow).

## Shapes

The shape language is controlled and geometric. A `rounded-md` (8px) base is used for most components to balance friendliness with professional precision.

- **Cards/Panels:** Use `rounded-xl` (24px) for major layout containers.
- **Buttons/Inputs:** Use `rounded-md` (8px).
- **Status Badges:** Use `rounded-full` (pill-shaped) to distinguish them from interactive buttons.

## Components

### Buttons
- **Primary:** Gradient background (`Teal to Purple`), white text, and a subtle white inner-glow on the top edge.
- **Secondary (Glass):** `rgba(255, 255, 255, 0.05)` background with a 1px white/10% border. Hover state increases the blur and border opacity.

### Status Badges
- **Approved:** Emerald-500 text on a `rgba(16, 185, 129, 0.1)` background with a soft emerald glow.
- **Needs Revision:** Amber-500 text on a `rgba(245, 158, 11, 0.1)` background.

### Input Fields
- **Style:** Dark backgrounds (`#0f172a`) with a 1px border.
- **Focus State:** The border transitions to the Teal-to-Purple gradient, and the field gains a subtle outer glow of the primary color.

### Glass Cards
- Major containers for AI outputs. Must feature the `glass_border` and `backdrop-filter`. Titles within cards should be set in Inter Bold to cut through the frosted background.

### AI Progress/Thinking
- Use a shimmering "skeleton" effect where a gradient pulse moves across a glass surface, indicating the AI is processing information.