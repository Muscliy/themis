interface Props {
  title: string
  description: string
  phase: string
  features: string[]
}

export default function PagePlaceholder({ title, description, phase, features }: Props) {
  return (
    <div className="page">
      <h1 className="page__title">{title}</h1>
      <p className="page__desc">{description}</p>
      <div className="page__badge">规划阶段 · {phase}</div>
      <div className="page__features">
        {features.map((f) => (
          <div key={f} className="feature-card">
            <div className="feature-card__title">{f}</div>
            <div className="feature-card__desc">待开发</div>
          </div>
        ))}
      </div>
    </div>
  )
}
