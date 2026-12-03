import { useEffect, useState } from 'react';
import { ArrowRight, Clock3, Gauge, TrendingDown, TrendingUp, Zap } from 'lucide-react';
import Chart from '../components/Charts';
import { Metric, Panel, Status } from '../components/Panel';
import { apiGet, errorMessage, numberES, plotPoints, timestampES } from '../utils';
import '../styles/Inicio.css';

export default function Inicio({ onNavigate }) {
  const [days, setDays] = useState(7);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    apiGet(`/dashboard/resumen?dias=${days}`)
      .then(result => { if (active) setData(result); })
      .catch(err => { if (active) { setData(null); setError(errorMessage(err)); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [days]);

  const kpis = data?.kpis;
  const prices = plotPoints(data?.serie || []);
  return <div className="gm-home gm-section-stack">
    <div className="gm-home-hero">
      <div><span className="gm-eyebrow">GRIDMIND AI / RESUMEN</span><h1>El mercado eléctrico, de un vistazo.</h1><p>Lo esencial de los últimos datos disponibles en España.</p></div>
      <span className="gm-home-chip"><span className="gm-home-chip-dot" /> Histórico · e·sios</span>
    </div>

    <div className="gm-home-freshness"><Clock3 size={17} /> Último SPOT almacenado: <strong>{timestampES(data?.ultima_medicion_utc)}</strong></div>
    {error && <Status error>{error}</Status>}

    <div className="gm-grid-4">
      <Metric label="Precio medio" value={`${numberES(kpis?.precio_medio)} €/MWh`} detail={`Periodo seleccionado · ${days} día(s)`} Icon={Gauge} />
      <Metric label="Precio mínimo" value={`${numberES(kpis?.precio_minimo)} €/MWh`} detail="Mínimo del periodo" Icon={TrendingDown} />
      <Metric label="Precio máximo" value={`${numberES(kpis?.precio_maximo)} €/MWh`} detail="Máximo del periodo" Icon={TrendingUp} />
      <Metric label="Mediciones SPOT" value={kpis?.numero_mediciones ?? '—'} detail="Registros observados · no predicciones" Icon={Zap} />
    </div>

    <Panel title="Evolución del precio SPOT" subtitle="Precio mayorista · Geo 3 · Hora UTC" className="gm-home-primary-chart"
      extra={<div className="gm-segment" aria-label="Periodo del gráfico">{[1, 7, 30].map(n => <button key={n} type="button" className={n === days ? 'active' : ''} onClick={() => setDays(n)}>{n === 1 ? '24 h' : `${n} días`}</button>)}</div>}>
      {loading ? <div className="gm-empty">Cargando histórico...</div> : <Chart data={prices} height={345} />}
      <p className="gm-info-line">El precio SPOT es una referencia del mercado mayorista, no el importe final de tu factura. Los días más recientes pueden estar incompletos.</p>
    </Panel>

    <div className="gm-home-next">
      <div><strong>¿Quieres analizar algo en detalle?</strong><span>Gráficos por tema y doce indicadores explicados, sin recargar la portada.</span></div>
      <div className="gm-home-next-actions"><button className="gm-button" onClick={() => onNavigate('analisis')}>Ver análisis <ArrowRight size={16} /></button><button className="gm-button primary" onClick={() => onNavigate('datos')}>Explorar datos <ArrowRight size={16} /></button></div>
    </div>
  </div>;
}
