
import {
  BarChart3,
  CalendarRange,
  Database,
  Globe2,
  Home,
  Zap,
} from "lucide-react";

import "../styles/Sidebar.css";

const ITEMS = [
  {
    id: "inicio",
    title: "Inicio",
    Icon: Home,
  },
  {
    id: "analisis",
    title: "Análisis energético",
    Icon: BarChart3,
  },
  {
    id: "datos",
    title: "Explorar datos",
    Icon: Database,
  },
  {
    id: "geografia",
    title: "Geografía energética",
    Icon: Globe2,
  },
  {
    id: "predicciones",
    title: "Predicciones",
    Icon: CalendarRange,
  },
];

export default function Sidebar({
  page,
  onPageChange,
}) {
  return (
    <aside className="gm-sidebar">
      <div className="gm-brand">
        <span className="gm-brand-icon">
          <Zap size={24} />
        </span>

        <div>
          <strong>
            GridMind <em>AI</em>
          </strong>
          <small>Energy Intelligence</small>
        </div>
      </div>

      <span className="gm-nav-label">
        PLATAFORMA
      </span>

      <nav
        className="gm-nav"
        aria-label="Navegación principal"
      >
        {ITEMS.map(({ id, title, Icon }) => (
          <button
            key={id}
            type="button"
            className={`gm-nav-item ${
              id === page ? "active" : ""
            }`}
            onClick={() => onPageChange(id)}
            aria-current={
              id === page ? "page" : undefined
            }
          >
            <Icon size={19} />
            <span>{title}</span>
          </button>
        ))}
      </nav>

      <div className="gm-sidebar-foot">
        <span className="gm-local-dot" />
        Plataforma local
        <small>
          TFM · Mercado eléctrico español
        </small>
      </div>
    </aside>
  );
}
