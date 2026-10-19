export default function Stat({ label, value, subtext, tone = 'neutral', icon = null }) {
  return (
    <div className={`stat-card ${tone}`}>
      <div className="stat-card-header">
        <span className="stat-card-label">{label}</span>
        {icon && <span className="stat-card-icon">{icon}</span>}
      </div>
      <div className="stat-card-value">{value}</div>
      {subtext && <div className="stat-card-subtext">{subtext}</div>}
    </div>
  )
}

