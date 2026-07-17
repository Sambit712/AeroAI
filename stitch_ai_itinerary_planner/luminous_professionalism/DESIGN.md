---
name: Luminous Professionalism
colors:
  surface: '#f8f9fa'
  surface-dim: '#d9dadb'
  surface-bright: '#f8f9fa'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f4f5'
  surface-container: '#edeeef'
  surface-container-high: '#e7e8e9'
  surface-container-highest: '#e1e3e4'
  on-surface: '#191c1d'
  on-surface-variant: '#564334'
  inverse-surface: '#2e3132'
  inverse-on-surface: '#f0f1f2'
  outline: '#897362'
  outline-variant: '#ddc1ae'
  surface-tint: '#904d00'
  primary: '#904d00'
  on-primary: '#ffffff'
  primary-container: '#ff8c00'
  on-primary-container: '#623200'
  inverse-primary: '#ffb77d'
  secondary: '#115cb9'
  on-secondary: '#ffffff'
  secondary-container: '#659dfe'
  on-secondary-container: '#003370'
  tertiary: '#575f67'
  on-tertiary: '#ffffff'
  tertiary-container: '#a2abb4'
  on-tertiary-container: '#374047'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#ffdcc3'
  primary-fixed-dim: '#ffb77d'
  on-primary-fixed: '#2f1500'
  on-primary-fixed-variant: '#6e3900'
  secondary-fixed: '#d7e2ff'
  secondary-fixed-dim: '#acc7ff'
  on-secondary-fixed: '#001a40'
  on-secondary-fixed-variant: '#004491'
  tertiary-fixed: '#dbe4ed'
  tertiary-fixed-dim: '#bfc8d0'
  on-tertiary-fixed: '#141d23'
  on-tertiary-fixed-variant: '#3f484f'
  background: '#f8f9fa'
  on-background: '#191c1d'
  surface-variant: '#e1e3e4'
typography:
  display-lg:
    fontFamily: Hanken Grotesk
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  display-lg-mobile:
    fontFamily: Hanken Grotesk
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Hanken Grotesk
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  body-lg:
    fontFamily: Work Sans
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Work Sans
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
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  base: 8px
  xs: 4px
  sm: 12px
  md: 24px
  lg: 48px
  xl: 80px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 64px
---

## Brand & Style
The design system embodies a modern corporate identity that balances high-energy innovation with grounded reliability. It targets professional environments that require clarity and speed without sacrificing visual character. 

The aesthetic is a fusion of **Minimalism** and **Modern Corporate**, utilizing a light, airy canvas to let functional elements breathe. The interface feels "matte" and tactile, avoiding glossy distractions in favor of clean surfaces and purposeful accents. The introduction of topographical patterns adds a layer of sophisticated technicality, suggesting depth and data-driven precision.

## Colors
The palette is anchored by an off-white background (`#F8F9FA`), providing a soft, low-strain canvas for high-contrast elements. 

- **Primary Orange (#FF8C00):** Used for primary actions, progress indicators, and key highlights to inject energy and draw immediate focus.
- **Secondary Deep Blue (#0056B3):** Provides a professional counterbalance, used for navigation, secondary buttons, and links to establish trust.
- **Surface Strategy:** Backgrounds utilize the off-white neutral, while interactive cards and containers use pure white (`#FFFFFF`) to create subtle separation.
- **Text:** Primary text is a deep near-black for maximum legibility, while secondary text uses a neutral slate to reduce visual noise.

## Typography
This design system utilizes a three-font hierarchy to maximize clarity and technical appeal.

1. **Hanken Grotesk (Headlines):** A sharp, contemporary sans-serif used for impact and brand presence.
2. **Work Sans (Body):** Selected for its exceptional readability in professional contexts, maintaining a grounded feel.
3. **Geist (Labels/Data):** A technical, monospaced-influenced font used for small labels, buttons, and data points to provide a "developer-precise" aesthetic.

Large headlines should use tighter letter spacing to maintain a cohesive visual block, while labels utilize increased spacing for legibility at small scales.

## Layout & Spacing
The design system employs a **Fluid Grid** model based on an 8px square rhythm. 

- **Desktop:** 12-column grid with 24px gutters and wide 64px outer margins to focus content in the center.
- **Tablet:** 8-column grid with 20px gutters.
- **Mobile:** 4-column grid with 16px gutters and 16px margins.

Spacing is used generously to emphasize the "airy" brand personality. Sections should be separated by `lg` or `xl` tokens to prevent visual clutter, ensuring a clear information hierarchy.

## Elevation & Depth
Depth is communicated through **Tonal Layers** and **Low-Contrast Outlines** rather than heavy shadows.

- **Level 0 (Background):** `#F8F9FA` off-white.
- **Level 1 (Cards/Containers):** Pure white `#FFFFFF` with a 1px border in `#E9ECEF`.
- **Level 2 (Interactive/Floating):** Pure white with a very soft, diffused shadow: `0 4px 20px rgba(0, 0, 0, 0.04)`.
- **Topographical Accents:** Cards and section backgrounds may feature a subtle, low-opacity (2-4%) SVG topographical line pattern in the primary or secondary color to add texture without breaking the matte feel.

## Shapes
The shape language is **Soft** and professional. 

A standard border radius of `0.25rem` (4px) is applied to small components like checkboxes and small buttons, while larger cards and input fields utilize `0.5rem` (8px). This approach maintains a structured, architectural feel while removing the harshness of sharp corners.

## Components
- **Buttons:** Primary buttons use a solid `#FF8C00` with white text. Secondary buttons use a `#0056B3` outline with a ghost background. Use `label-sm` typography for all button text.
- **Input Fields:** Use a white background with a 1px border in `#DEE2E6`. On focus, the border shifts to the primary orange with a soft 2px outer glow.
- **Cards:** Pure white backgrounds. Apply topographical patterns as a subtle watermark in the bottom-right corner. Use `md` padding (24px) for internal content.
- **Chips/Badges:** Small, high-contrast pills. Use `#0056B3` background with white text for status, or light grey backgrounds for categories.
- **Lists:** Use subtle horizontal dividers (`1px solid #F1F3F5`). Ensure vertical padding is consistent with the `sm` spacing token.
- **Checkboxes/Radios:** Square-ish with `xs` rounding. Active state uses `#FF8C00` to stand out clearly against the off-white background.