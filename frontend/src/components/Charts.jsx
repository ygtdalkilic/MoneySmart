import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { categoryColor } from '../categories.js'
import { money, moneyShort, percentOf } from '../format.js'

// The charts are drawn with Recharts (one of the two libraries this app adds
// to React). It gives hover tooltips, axes and resizing, which would be a lot
// of hand-written SVG to get right. Colours come from the theme's CSS
// variables, so the charts follow light and dark mode by themselves.

const AXIS_TICK = { fill: 'var(--muted)', fontSize: 12 }

// The box that appears when a bar or slice is hovered or tapped.
function MoneyTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tooltip">
      {label && <p className="chart-tooltip-title">{label}</p>}
      {payload.map((entry) => (
        <p key={entry.name} className="chart-tooltip-row">
          <span className="chart-dot" style={{ background: entry.color ?? entry.payload.fill }} />
          {entry.name}
          <strong>{money(entry.value)}</strong>
        </p>
      ))}
    </div>
  )
}

const SERIES = [
  { key: 'income', name: 'Income', color: 'var(--ok)' },
  { key: 'spending', name: 'Spending', color: 'var(--coral)' },
  { key: 'saved', name: 'Saved', color: 'var(--lime-bar)' },
]

// Income, spending and saving side by side for each period.
// `rows` is [{ label, income, spending, saved }], oldest first.
export function TrendChart({ rows, height = 240 }) {
  // A chart is a picture; this sentence carries the same facts for a screen
  // reader, which cannot hover over bars.
  const description = rows
    .map(
      (r) =>
        `${r.label}: income ${money(r.income)}, spending ${money(r.spending)}, saved ${money(r.saved)}`,
    )
    .join('. ')

  return (
    <div>
      <div role="img" aria-label={description} style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} barGap={2} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 3" />
            <XAxis dataKey="label" tickLine={false} axisLine={false} tick={AXIS_TICK} />
            <YAxis
              tickFormatter={moneyShort}
              tickLine={false}
              axisLine={false}
              tick={AXIS_TICK}
              width={62}
            />
            <Tooltip content={<MoneyTooltip />} cursor={{ fill: 'var(--surface-alt)' }} />
            {SERIES.map((s) => (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.name}
                fill={s.color}
                radius={[4, 4, 0, 0]}
                maxBarSize={28}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="chart-legend">
        {SERIES.map((s) => (
          <li key={s.key}>
            <span className="chart-dot" style={{ background: s.color }} />
            {s.name}
          </li>
        ))}
      </ul>
    </div>
  )
}

// Where the money went: a ring, and next to it every category with its
// amount and share. The list is the readable part; the ring is the glance.
// `rows` is [{ category, amount }], biggest first. `onSelect(category)` makes
// each row a button, used to open that category's transactions.
export function CategoryBreakdown({ rows, onSelect }) {
  const total = rows.reduce((sum, r) => sum + r.amount, 0)

  return (
    <div className="breakdown">
      <div className="breakdown-ring" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={rows}
              dataKey="amount"
              nameKey="category"
              innerRadius="62%"
              outerRadius="100%"
              paddingAngle={rows.length > 1 ? 2 : 0}
              stroke="none"
              isAnimationActive={false}
            >
              {rows.map((r) => (
                <Cell key={r.category} fill={categoryColor(r.category)} />
              ))}
            </Pie>
            <Tooltip content={<MoneyTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="breakdown-total">
          <strong>{moneyShort(total)}</strong>
          <span>total</span>
        </div>
      </div>

      <ul className="breakdown-list">
        {rows.map((r) => {
          const row = (
            <>
              <span className="chart-dot" style={{ background: categoryColor(r.category) }} />
              <span className="breakdown-name">{r.category}</span>
              <span className="breakdown-share">{percentOf(r.amount, total)}%</span>
              <strong className="breakdown-amount">{money(r.amount)}</strong>
            </>
          )
          return (
            <li key={r.category}>
              {onSelect ? (
                <button
                  type="button"
                  className="breakdown-row"
                  onClick={() => onSelect(r.category)}
                  title={`See ${r.category} transactions`}
                >
                  {row}
                </button>
              ) : (
                <div className="breakdown-row">{row}</div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
