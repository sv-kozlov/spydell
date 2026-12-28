# React component architecture examples

[Back to the guide](../frontend-architecture-and-component-design.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Vertical feature slice
```
features/
  orders/
    api/         ← fetchers and types
    hooks/       ← useOrderList, useOrderDetail
    components/  ← OrderRow, OrderForm
    index.ts     ← public API of the slice
```
Changes to the Orders feature are contained within one folder.

### Bad — Horizontal technical layer split
```
components/   ← all components from all features
hooks/        ← all hooks
services/     ← all API calls
```
A change to the Orders flow requires editing five folders; import graph becomes a tangle.

### Good — Proportional layering
A three-route internal tool ships with `pages/`, `components/`, `api/`. No feature slices until ≥3 long-lived domains.

### Bad — Premature feature-sliced design
A single-team dashboard with five screens introduces full FSD with layers, slices, and segments. Twelve folders for one change axis.

### Good — Component test by accessible role
```tsx
import { render, screen, fireEvent } from '@testing-library/react';
test('submits order and shows confirmation', async () => {
  render(<OrderForm />);
  fireEvent.change(screen.getByRole('spinbutton', { name: /quantity/i }), {
    target: { value: '2' },
  });
  fireEvent.click(screen.getByRole('button', { name: /place order/i }));
  expect(await screen.findByText(/order placed/i)).toBeInTheDocument();
});
```
Finds elements by their accessibility role — survives style refactors.

### Bad — Query by CSS class
```tsx
const btn = container.querySelector('.btn-primary.submit');
fireEvent.click(btn!);
// Fails when the class name is refactored even if the button still works
```

### Good — Playwright e2e with accessible locators
```ts
test('user completes checkout', async ({ page }) => {
  await page.goto('/cart');
  await page.getByRole('button', { name: 'Proceed to checkout' }).click();
  await page.getByLabel('Card number').fill('4242424242424242');
  await page.getByRole('button', { name: 'Pay now' }).click();
  await expect(page.getByRole('heading', { name: /order confirmed/i })).toBeVisible();
});
```

### Bad — Playwright with CSS selectors
```ts
await page.click('#checkout-btn');
await page.fill('input[data-id="card-input"]', '4242...');
// Breaks on any DOM refactor; does not verify accessibility
```
