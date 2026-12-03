export function Panel({ title, subtitle, extra, children, className = '' }) {
  return (
    <section className={`gm-panel ${className}`}>
      {(title || extra) && (
        <div className="gm-panel-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p>{subtitle}</p>}
          </div>
          {extra && <div className="gm-panel-action">{extra}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Status({ children, error = false, warning = false }) {
  return <div role={error ? 'alert' : 'status'} className={`gm-status ${error ? 'gm-status-error' : ''} ${warning ? 'gm-status-warning' : ''}`}>{children}</div>;
}

export function Metric({ label, value, detail, Icon }) {
  return <div className="gm-metric">
    <div className="gm-metric-top"><span>{label}</span>{Icon && <Icon size={19} aria-hidden="true" />}</div>
    <strong>{value}</strong>
    <small>{detail}</small>
  </div>;
}
