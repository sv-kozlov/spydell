# Производительность веб-интерфейса. Примеры

[К справочнику](../web-performance-and-bundling.md) · [Лицензия](../LICENSE.txt)

Фрагменты из исходного руководства на английском. Пометки Good и Bad передают оценку автора примера. Это материал для разбора, включая намеренные ошибки. Код не проверен на вашем проекте. Выбор библиотек, сроки и числа в примерах не задают требований.

### Good — Route-level lazy loading
```tsx
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const ReportsPage   = lazy(() => import('./pages/ReportsPage'));

export function AppRoutes() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Routes>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/reports"   element={<ReportsPage />} />
      </Routes>
    </Suspense>
  );
}
```
Each route loads its JS only when the user navigates to it.

### Bad — All routes imported eagerly
```tsx
import DashboardPage from './pages/DashboardPage';
import ReportsPage   from './pages/ReportsPage';
// All JS loads on first visit regardless of which route the user needs
```

### Good — Measured memoization
```tsx
// React Profiler shows ProductCard re-renders 800× because parent passes new callback each render
const handleSelect = useCallback((id: string) => onSelect(id), [onSelect]);
const MemoProductCard = React.memo(ProductCard);
```
Profiler evidence precedes the optimization.

### Bad — Preemptive `useMemo` everywhere
```tsx
const title = useMemo(() => item.name.trim(), [item.name]);
// String operation <0.01 ms; useMemo overhead is comparable
```

### Good — Image with explicit dimensions
```tsx
<img src="/hero.webp" width={1200} height={600} alt="Product hero" loading="lazy" />
```
Browser reserves space before the image loads; CLS is zero for this element.

### Bad — Image without dimensions
```tsx
<img src="/hero.webp" alt="Product hero" />
// Height unknown until image loads; surrounding content shifts → CLS penalty
```

### Good — Bundlesize CI gate
```json
{
  "files": [
    { "path": "./dist/assets/index-*.js", "maxSize": "150 kB" },
    { "path": "./dist/assets/vendor-*.js", "maxSize": "300 kB" }
  ]
}
```
Build fails if a dependency update inflates the bundle beyond budget.
