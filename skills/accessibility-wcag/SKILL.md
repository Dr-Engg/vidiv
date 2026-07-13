---
name: accessibility-wcag
description: Web accessibility patterns for WCAG 2.2 compliance including ARIA, keyboard navigation, screen readers, and testing
---

# Accessibility & WCAG

## Semantic HTML and the Accessibility Tree

```html
<header>
  <nav aria-label="Main navigation">
    <ul>
      <li><a href="/" aria-current="page">Home</a></li>
      <li><a href="/products">Products</a></li>
      <li><a href="/about">About</a></li>
    </ul>
  </nav>
</header>

<main>
  <article>
    <h1>Product Details</h1>
    <section aria-labelledby="specs-heading">
      <h2 id="specs-heading">Specifications</h2>
      <dl>
        <dt>Weight</dt>
        <dd>1.2 kg</dd>
        <dt>Dimensions</dt>
        <dd>30 x 20 x 10 cm</dd>
      </dl>
    </section>
  </article>
</main>

<footer>
  <p>&copy; 2024 Company Name</p>
</footer>
```

The browser builds a second tree alongside the DOM — the **accessibility tree** — made of every element's computed role, name, and state, and that's the only tree assistive tech ever sees. `<div>` and `<span>` contribute nothing to it beyond "generic container." `<nav>`, `<main>`, `<article>`, `<section>` (with a label), and `<aside>` each register as a landmark role, which matters for more than semantics: screen readers expose a landmark list a user can jump between directly (NVDA/JAWS "D" key, VoiceOver's rotor), turning "get to `<main>`" into a single lookup instead of tabbing past every nav link first. That's an O(1) jump versus the O(n) cost of linear Tab traversal through n preceding focusable elements — the reason landmark structure is a navigation-speed feature, not just markup hygiene.

## ARIA Patterns

A dialog needs more than a role and a label — it needs to *own* focus while it's open, or a screen reader user tabs straight through it into the page behind it:

```tsx
function Modal({ isOpen, onClose, title, children }: ModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    triggerRef.current = document.activeElement as HTMLElement; // remember what opened it
    dialogRef.current?.focus();                                  // move focus in
    return () => triggerRef.current?.focus();                    // return focus on close
  }, [isOpen]);

  if (!isOpen) return null;

  function trapTab(e: React.KeyboardEvent) {
    if (e.key === 'Escape') return onClose();
    if (e.key !== 'Tab' || !dialogRef.current) return;
    const focusable = dialogRef.current.querySelectorAll<HTMLElement>(
      'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    const [first, last] = [focusable[0], focusable[focusable.length - 1]];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  return (
    <div
      ref={dialogRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby="modal-title"
      tabIndex={-1}
      onKeyDown={trapTab}
    >
      <h2 id="modal-title">{title}</h2>
      <div>{children}</div>
      <button onClick={onClose} aria-label="Close dialog">
        <XIcon aria-hidden="true" />
      </button>
    </div>
  );
}
```

`aria-modal="true"` tells assistive tech to treat everything outside the dialog as hidden, but that's a hint for AT — it doesn't stop *keyboard* focus from leaving the dialog in a plain DOM. The `trapTab` handler is what actually keeps Tab/Shift+Tab cycling within the dialog's focusable elements, and the effect above is what moves focus in on open and restores it to the triggering element on close (without that, focus silently resets to `<body>`, and the keyboard user has to re-navigate from the top of the page).

Tabs use a different mechanism — a single tab stop for the whole group, with arrow keys moving focus inside it (the "roving tabindex" pattern):

```tsx
function Tabs({ tabs, activeIndex, onChange }: TabsProps) {
  return (
    <div>
      <div role="tablist" aria-label="Settings sections">
        {tabs.map((tab, i) => (
          <button
            key={tab.id}
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={i === activeIndex}
            aria-controls={`panel-${tab.id}`}
            tabIndex={i === activeIndex ? 0 : -1}
            onClick={() => onChange(i)}
            onKeyDown={(e) => handleArrowKeys(e, i, tabs.length, onChange)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs.map((tab, i) => (
        <div
          key={tab.id}
          role="tabpanel"
          id={`panel-${tab.id}`}
          aria-labelledby={`tab-${tab.id}`}
          hidden={i !== activeIndex}
          tabIndex={0}
        >
          {tab.content}
        </div>
      ))}
    </div>
  );
}
```

Only the active tab has `tabIndex={0}`; every other tab is `-1` (focusable programmatically, skipped by Tab). This keeps the whole tablist a single stop in the page's Tab order — Tab moves *past* the widget, arrow keys move *within* it — matching how a native `<select>` behaves and matching what the ARIA Authoring Practices Guide specifies for the tabs pattern.

## Keyboard Navigation

```tsx
function handleArrowKeys(
  event: React.KeyboardEvent,
  currentIndex: number,
  totalItems: number,
  onSelect: (index: number) => void
) {
  let newIndex = currentIndex;

  switch (event.key) {
    case "ArrowRight":
    case "ArrowDown":
      newIndex = (currentIndex + 1) % totalItems; // wraps last -> first
      break;
    case "ArrowLeft":
    case "ArrowUp":
      newIndex = (currentIndex - 1 + totalItems) % totalItems; // wraps first -> last
      break;
    case "Home":
      newIndex = 0;
      break;
    case "End":
      newIndex = totalItems - 1;
      break;
    default:
      return; // let any other key (e.g. Tab) behave normally
  }

  event.preventDefault();
  onSelect(newIndex);
}
```

Every interactive control needs a keyboard path with no mouse involved at any point: Tab/Shift+Tab move focus between stops, Enter/Space activate whatever has focus, and Escape/arrow keys handle behavior specific to that widget (closing a dialog, moving within a composite widget like the tablist above).

## Form Accessibility

```tsx
function SignupForm() {
  return (
    <form aria-labelledby="form-title" noValidate>
      <h2 id="form-title">Create Account</h2>

      <div>
        <label htmlFor="email">Email address</label>
        <input
          id="email"
          type="email"
          required
          aria-required="true"
          aria-describedby="email-hint email-error"
          aria-invalid={hasError ? "true" : undefined}
        />
        <p id="email-hint">We will never share your email.</p>
        {hasError && (
          <p id="email-error" role="alert">
            Please enter a valid email address.
          </p>
        )}
      </div>

      <button type="submit">Create Account</button>
    </form>
  );
}
```

`aria-describedby` can reference more than one id (space-separated) — a screen reader announces both the hint and the error, in that order, whenever the field receives focus. `role="alert"` on the error message is what makes it announced *proactively* the moment it appears (an ARIA live region with assertive politeness), rather than requiring the user to have already focused that element.

## Color and Contrast

```css
:root {
  --text-primary: #1a1a1a;      /* ~17.4:1 against white */
  --text-secondary: #595959;    /* ~7.0:1 against white */
  --text-on-primary: #ffffff;   /* verify 4.5:1 against whatever brand color this sits on */
  --border-focus: #0066cc;      /* must itself be visible against the page background */
}

*:focus-visible {
  outline: 3px solid var(--border-focus);
  outline-offset: 2px;
}

.error-message {
  color: #d32f2f;
  /* Never rely on color alone to convey the meaning */
}
.error-message::before {
  content: "Error: ";
  font-weight: bold;
}
```

WCAG's contrast ratio formula is `(L1 + 0.05) / (L2 + 0.05)`, where L is relative luminance and L1 is the lighter of the two colors — pure black on white gives the maximum 21:1, pure white on white gives 1:1. WCAG AA requires **4.5:1** for normal text and **3:1** for large text (≥24px regular weight, or ≥18.66px bold). Don't eyeball hex codes — run them through a calculator (browser DevTools' contrast checker, WebAIM) rather than assuming a dark-looking gray clears the bar.

## Anti-Patterns

- Using `div`/`span` with a click handler instead of `<button>`/`<a>` — you inherit none of the keyboard behavior, focusability, or role semantics for free, and have to hand-reimplement all of it
- Removing `outline: none` on focus without substituting a visible alternative — keyboard users lose all ability to see where they are
- Conveying information with color alone (red text for "error", green for "success") — color-blind users and anyone on a grayscale or low-contrast display lose the signal entirely
- Adding `aria-label` on an element that already has visible text as its accessible name — it silently overrides (not supplements) that text for AT users, so if the two drift apart, screen reader users hear something sighted users don't see
- Autoplaying audio/video with no visible pause control
- No skip-navigation link, forcing keyboard users to tab through the entire nav on every single page load just to reach the main content

## Checklist

- [ ] Every interactive element reachable and operable by keyboard alone (Tab, Enter, Escape, Arrows where applicable)
- [ ] Semantic landmarks used (`nav`, `main`, `article`, labeled `section`) so AT users can jump directly to regions
- [ ] Images have descriptive `alt` text, or `alt=""` when purely decorative
- [ ] Text contrast meets WCAG AA (4.5:1 normal, 3:1 large) — verified with a calculator, not assumed
- [ ] Focus indicator visible on every focusable element, including custom components
- [ ] Every form input has a programmatically associated `<label>`
- [ ] Errors are both visually distinct (not color-only) and announced via `role="alert"` or a live region
- [ ] Tested with a screen reader (VoiceOver, NVDA) and with the mouse unplugged
