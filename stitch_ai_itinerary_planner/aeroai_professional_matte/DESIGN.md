---
name: AeroAI Professional Matte
colors:
  surface: '#101415'
  surface-dim: '#101415'
  surface-bright: '#363a3b'
  surface-container-lowest: '#0b0f10'
  surface-container-low: '#191c1e'
  surface-container: '#1d2022'
  surface-container-high: '#272a2c'
  surface-container-highest: '#323537'
  on-surface: '#e0e3e5'
  on-surface-variant: '#c4c7c7'
  inverse-surface: '#e0e3e5'
  inverse-on-surface: '#2d3133'
  outline: '#8e9192'
  outline-variant: '#444748'
  surface-tint: '#c8c6c5'
  primary: '#c8c6c5'
  on-primary: '#313030'
  primary-container: '#121212'
  on-primary-container: '#7e7d7d'
  inverse-primary: '#5f5e5e'
  secondary: '#bcc7de'
  on-secondary: '#263143'
  secondary-container: '#3e495d'
  on-secondary-container: '#aeb9d0'
  tertiary: '#accec5'
  on-tertiary: '#163630'
  tertiary-container: '#001612'
  on-tertiary-container: '#64847c'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#e5e2e1'
  primary-fixed-dim: '#c8c6c5'
  on-primary-fixed: '#1c1b1b'
  on-primary-fixed-variant: '#474646'
  secondary-fixed: '#d8e3fb'
  secondary-fixed-dim: '#bcc7de'
  on-secondary-fixed: '#111c2d'
  on-secondary-fixed-variant: '#3c475a'
  tertiary-fixed: '#c7eae1'
  tertiary-fixed-dim: '#accec5'
  on-tertiary-fixed: '#00201b'
  on-tertiary-fixed-variant: '#2d4c46'
  background: '#101415'
  on-background: '#e0e3e5'
  surface-variant: '#323537'
typography:
  display:
    fontFamily: Inter
    fontSize: 48px
    fontWeight: '700'
    lineHeight: '1.1'
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: '1.2'
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.2'
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.3'
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: '1.6'
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.5'
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: '1'
    letterSpacing: 0.05em
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  unit: 4px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 40px
  max-width: 1440px
---

## Brand & Style

This design system moves away from high-gloss digital aesthetics toward a tactile, physical presence inspired by industrial design and modern productivity hardware. The brand personality is authoritative, precise, and focused, catering to power users who value clarity over decoration.

The style is a blend of **Minimalism** and **Tactile Matte**. It replaces the "screen-first" glow of typical AI tools with a "surface-first" approach. Interfaces should feel like they are etched or printed onto high-quality materials—think soft-touch plastics, anodized aluminum, and heavyweight paper. The emotional response is one of calm productivity and reliability.

## Colors

The palette is anchored in deep, desaturated tones to reduce eye strain and establish a professional atmosphere. 

- **Primary & Secondary**: Used for the foundational architecture. `#121212` serves as the base canvas, while `#1E293B` (Slate) provides depth for containers and cards.
- **Accents**: We use a desaturated Sage Green (`#84A59D`) for primary actions and success states. It is muted to avoid the "neon" look. A Stone Blue (`#64748B`) is used for secondary interactive elements.
- **Surface Texture**: Backgrounds should implement a microscopic `#ffffff` noise overlay at 2% opacity to simulate a physical matte texture and prevent banding in deep grays.

## Typography

The typography system relies exclusively on **Inter** to maintain a systematic, utilitarian appearance. The focus is on extreme legibility and "ink-on-paper" crispness.

- **Contrast**: Text should never be pure white. Use `neutral_color_hex` at 90% opacity for primary content and 60% for secondary content to maintain the soft-touch aesthetic.
- **Rhythm**: Generous line heights are used to ensure that even dense technical data remains scannable.
- **Labels**: Small-scale labels use uppercase with increased letter spacing to mimic technical markings on hardware.

## Layout & Spacing

The layout follows a **Fixed Grid** philosophy for desktop to maintain a sense of structured "workstation" design. 

- **Grid**: A 12-column grid with a 24px gutter. Content is centered with a max-width of 1440px.
- **Mobile**: Transitions to a fluid 4-column layout with 16px margins.
- **Spacing Scale**: All spacing (padding, margins) must be increments of the 4px base unit. 
- **Density**: The design system leans toward high-density information layouts but preserves "breathing room" around key action groups.

## Elevation & Depth

This design system avoids luminosity and glow. Depth is achieved through **Tonal Layering** and **Ambient Shadows**.

- **Layers**: Level 0 is the deep primary background. Level 1 (Cards/Panels) uses the secondary slate color. Level 2 (Modals/Popovers) uses a slightly lighter version of slate.
- **Shadows**: Shadows are large, highly diffused, and use a dark neutral tint (e.g., `rgba(0,0,0,0.4)`). There is no "glow" or color bleed in the shadows.
- **Borders**: Every elevated surface features a subtle 1px solid border. The border color should be slightly lighter than the surface it sits on to create a "beveled" matte edge effect.

## Shapes

The shape language is disciplined and geometric. We use "Soft" roundedness (`0.25rem`) to take the sharp edge off the interface without it becoming playful or "bubbly." 

- **Small elements**: Buttons, inputs, and chips use a constant 4px radius.
- **Large elements**: Cards and containers may use up to 8px (`rounded-lg`) to maintain visual proportion.
- **Iconography**: Icons should be thin-stroke (1.5px) and utilize sharp or slightly softened corners to match the typography.

## Components

### Buttons
Buttons are solid and flat. Primary buttons use the Sage Green accent with dark text. Secondary buttons use a Slate background with a 1px Stone Blue border. Avoid all gradients. Interaction is shown through a slight color darkening (matte press) rather than an increase in brightness.

### Input Fields
Inputs are recessed. They use a background darker than the container they sit in, with a 1px border that becomes Stone Blue on focus. Use "Inter" at 14px for input text to maintain a crisp, professional look.

### Cards
Cards do not use shadows by default. They are defined by their 1px border and a subtle surface color change. Shadows are reserved only for cards that are actively being dragged or are hovering.

### Chips & Tags
Use for metadata only. These should have a very low contrast against the background—typically a dark slate fill with light slate text—to keep them from distracting from primary content.

### Lists
Lists use thin 1px dividers in a low-opacity slate. Ensure generous vertical padding (12px - 16px) to maintain the minimalist "paper" feel of the document.