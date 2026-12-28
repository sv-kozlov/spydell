# TypeScript types and boundaries examples

[Back to the guide](../typescript-and-quality.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Strict tsconfig
```json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "isolatedModules": true
  }
}
```

### Good — Discriminated union for async state
```typescript
type AsyncState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; error: Error };
// TypeScript narrows — state.data only accessible in 'success' case
```

### Bad — Boolean flags soup
```typescript
{ loading: boolean; error: string | null; data: Order | null }
// Permits loading=true + data={…} simultaneously — invalid state
```

### Good — Layer boundary types
```typescript
// types/api-dto.ts — wire shape (generated from OpenAPI)
export interface OrderDto { id: string; total_cents: number; status: 'placed' | 'confirmed' | 'cancelled'; }

// domain/order.ts — business entity
export interface Order { id: string; totalCents: number; status: OrderStatus; }

// mappers/order.mapper.ts — single place to update when the API evolves
export const toDomain = (dto: OrderDto): Order => ({
  id: dto.id, totalCents: dto.total_cents, status: dto.status as OrderStatus,
});
```

### Bad — Raw DTO throughout the codebase
```typescript
const order = await fetchOrder(id); // type: any
order.total_cents; // in components
order.total_cents * 2; // in business calculations
// Backend renames to totalCents → runtime crash in three places
```

### Good — Shared types in monorepo
```typescript
// packages/types/src/order.ts
export interface Order { id: string; totalCents: number; status: OrderStatus; }
// Both apps/frontend and apps/backend import from @packages/types
```
Removing a field causes compile errors on both sides simultaneously.

### Bad — Manual type sync
Two separate `interface Order` in frontend and backend diverge silently after three months.

### Good — Zod at HTTP boundary
```typescript
const CreateOrderSchema = z.object({
  userId: z.string().uuid(),
  items: z.array(z.object({ productId: z.string(), qty: z.number().int().positive() })),
});
app.post('/orders', (req, res) => {
  const body = CreateOrderSchema.parse(req.body); // ZodError → 400 with details
  return orderService.create(body);
});
```
