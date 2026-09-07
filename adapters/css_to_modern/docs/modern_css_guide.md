# Modern CSS Migration & Best Practices Guide

This guide defines the target patterns for migrating legacy CSS stylesheets to Modern CSS standards.

## 1. CSS Custom Properties (Variables)
Extract hardcoded hex colors, spacing units, and border-radii into reusable tokens under `:root`:
```css
:root {
  --color-primary: #6366f1;
  --color-primary-hover: #4f46e5;
  --bg-dark: #0f172a;
  --bg-card: rgba(30, 41, 59, 0.7);
  --border-glass: rgba(255, 255, 255, 0.1);
  --radius-sm: 6px;
  --radius-md: 12px;
  --radius-lg: 18px;
  --transition-fast: 0.2s ease;
}
```

## 2. Native CSS Nesting
Modern CSS natively supports selector nesting using the `&` nesting selector without requiring SASS or Less:
```css
/* Legacy */
.card {
  padding: 1.5rem;
}
.card:hover {
  transform: translateY(-4px);
}
.card .title {
  font-size: 1.25rem;
}

/* Modern */
.card {
  padding: 1.5rem;

  &:hover {
    transform: translateY(-4px);
  }

  & .title {
    font-size: 1.25rem;
  }
}
```

## 3. Removal of Obsolete Vendor Prefixes
Modern evergreen browsers (Chrome, Firefox, Safari, Edge) natively support standard properties. Remove unnecessary vendor prefixes:
- `-webkit-border-radius`, `-moz-border-radius` $\rightarrow$ `border-radius`
- `-webkit-box-shadow`, `-moz-box-shadow` $\rightarrow$ `box-shadow`
- `-webkit-transition`, `-moz-transition` $\rightarrow$ `transition`
- `-webkit-transform`, `-ms-transform` $\rightarrow$ `transform`
- `display: -webkit-box; display: -ms-flexbox;` $\rightarrow$ `display: flex;`

## 4. Modern Layout: Flexbox & Grid
- Use `gap` instead of complex margin offsets on child elements:
```css
.container {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
```
- Use `place-items: center` for two-dimensional grid centering:
```css
.center-box {
  display: grid;
  place-items: center;
}
```

## 5. Logical Properties & Modern Units
- Use modern viewport units: `dvh`, `dvw` for reliable mobile layout.
- Use logical properties where appropriate: `padding-inline`, `margin-block`.
- Modern color functions: `hsl()`, `oklch()`, and `color-mix()`.
