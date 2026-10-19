export default function Stat({ label, value }) {
  return (
    <div className="stat">
      <span className="mono-tag" style={{ color: 'var(--muted)', fontSize: '10px' }}>{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  )
}
