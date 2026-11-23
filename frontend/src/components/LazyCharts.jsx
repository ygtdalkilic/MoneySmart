import { lazy, Suspense } from 'react'

// The chart library is the largest thing the app downloads. Loading it only
// when a chart is about to be shown means the first screen (the numbers, the
// budgets, the bills) appears without waiting for it. Until the charts
// arrive, a quiet placeholder holds their space so the page does not jump.
const Charts = {
  Trend: lazy(() => import('./Charts.jsx').then((m) => ({ default: m.TrendChart }))),
  Breakdown: lazy(() => import('./Charts.jsx').then((m) => ({ default: m.CategoryBreakdown }))),
}

function Placeholder({ height }) {
  return (
    <div className="chart-placeholder" style={{ height }} role="status">
      Loading chart…
    </div>
  )
}

export function TrendChart(props) {
  return (
    <Suspense fallback={<Placeholder height={props.height ?? 240} />}>
      <Charts.Trend {...props} />
    </Suspense>
  )
}

export function CategoryBreakdown(props) {
  return (
    <Suspense fallback={<Placeholder height={170} />}>
      <Charts.Breakdown {...props} />
    </Suspense>
  )
}
