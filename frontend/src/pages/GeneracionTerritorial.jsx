
import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CalendarDays, Info, MapPin, Wind } from "lucide-react";
import {
  CartesianGrid, Legend, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Panel, Status } from "../components/Panel";
import { apiGet, errorMessage, numberES } from "../utils";

const COLORES = ["#56c6fa", "#a78bfa", "#f4b860"];
const INDICADORES = [
  { id: 10037, nombre: "Generación eólica medida" },
  { id: 10043, nombre: "Generación total medida" },
];

function fechaLegible(valor) {
  if (!valor) return "Sin datos";
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) return valor;
  return fecha.toLocaleString("es-ES", {
    timeZone: "Europe/Madrid",
    dateStyle: "short",
    timeStyle: "short",
  });
}

function fechaAntigua(valor) {
  if (!valor) return false;
  const fecha = new Date(valor);
  return Number.isFinite(fecha.getTime()) &&
    Date.now() - fecha.getTime() > 7 * 86400000;
}

function normalizarZona(zona) {
  return {
    geo_id: Number(zona.geo_id),
    nombre: zona.nombre || zona.geo_name || null,
    ultima_medicion_utc:
      zona.ultima_medicion_utc || zona.ultima_fecha_utc || null,
  };
}

export default function GeneracionTerritorial() {
  const [indicador, setIndicador] = useState(10037);
  const [dias, setDias] = useState(7);
  const [zonas, setZonas] = useState([]);
  const [seleccion, setSeleccion] = useState([]);
  const [datos, setDatos] = useState(null);
  const [loadingZonas, setLoadingZonas] = useState(true);
  const [loading, setLoading] = useState(false);
  const [errorZonas, setErrorZonas] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let activo = true;
    setZonas([]);
    setSeleccion([]);
    setDatos(null);
    setErrorZonas("");
    setLoadingZonas(true);

    apiGet(`/geografia/generacion/zonas?indicador_id=${indicador}`)
      .then((respuesta) => {
        if (!activo) return;
        const disponibles = (respuesta.zonas || [])
          .map(normalizarZona)
          .filter((zona) => Number.isInteger(zona.geo_id));
        setZonas(disponibles);
        setSeleccion(disponibles.slice(0, 2).map((z) => z.geo_id));
      })
      .catch((err) => {
        if (activo) setErrorZonas(errorMessage(err));
      })
      .finally(() => {
        if (activo) setLoadingZonas(false);
      });

    return () => { activo = false; };
  }, [indicador]);

  useEffect(() => {
    if (loadingZonas || seleccion.length < 2) {
      setDatos(null);
      return;
    }

    let activo = true;
    setLoading(true);
    setError("");
    setDatos(null);

    const params = new URLSearchParams({
      indicador_id: String(indicador),
      dias: String(dias),
    });
    seleccion.forEach((id) => params.append("geo_ids", String(id)));

    apiGet(`/geografia/generacion/comparacion?${params}`)
      .then((respuesta) => {
        if (activo) setDatos(respuesta);
      })
      .catch((err) => {
        if (activo) setError(errorMessage(err));
      })
      .finally(() => {
        if (activo) setLoading(false);
      });

    return () => { activo = false; };
  }, [indicador, dias, seleccion, loadingZonas]);

  function alternarZona(id) {
    setSeleccion((actual) => {
      if (actual.includes(id)) return actual.filter((x) => x !== id);
      if (actual.length >= 3) return actual;
      return [...actual, id];
    });
  }

  const zonaPorId = useMemo(
    () => new Map(zonas.map((z) => [z.geo_id, z])),
    [zonas]
  );

  function nombreZona(id) {
    return zonaPorId.get(Number(id))?.nombre || `Zona ${id}`;
  }

  const puntos = useMemo(
    () => (datos?.serie || []).map((p) => ({
      ...p,
      etiqueta: p.fecha_utc.slice(5, 16).replace("T", " "),
    })),
    [datos]
  );

  const desactualizados = zonas.filter(
    (z) => seleccion.includes(z.geo_id) &&
      fechaAntigua(z.ultima_medicion_utc)
  );

  const sinNombre = zonas.some((z) => !z.nombre);
  const unidad = datos?.unidad || "";
  const sufijoUnidad = unidad ? ` ${unidad}` : "";

  return (
    <div className="gm-gt">
      <div className="gm-gt-heading">
        <Wind size={24} />
        <div>
          <h2>Generación por territorios</h2>
          <p>Compara mediciones históricas entre zonas de e·sios.</p>
        </div>
      </div>

      <Panel
        title="Configura tu comparación"
        subtitle="Elige el indicador, el periodo y entre dos y tres zonas."
      >
        <div className="gm-gt-controls">
          <label>
            Tipo de generación
            <select
              className="gm-input"
              value={indicador}
              onChange={(e) => setIndicador(Number(e.target.value))}
            >
              {INDICADORES.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.nombre}
                </option>
              ))}
            </select>
          </label>

          <label>
            Periodo
            <select
              className="gm-input"
              value={dias}
              onChange={(e) => setDias(Number(e.target.value))}
            >
              <option value={1}>1 día</option>
              <option value={7}>7 días</option>
              <option value={30}>30 días</option>
            </select>
          </label>
        </div>

        <div className="gm-gt-section-label">
          <MapPin size={16} />
          Zonas disponibles · seleccionadas {seleccion.length}/3
        </div>

        {loadingZonas && (
          <p className="gm-muted">Cargando zonas disponibles...</p>
        )}
        {errorZonas && <Status error>{errorZonas}</Status>}

        <div className="gm-gt-zones">
          {zonas.map((zona) => {
            const activa = seleccion.includes(zona.geo_id);
            const bloqueada = !activa && seleccion.length >= 3;

            return (
              <button
                key={zona.geo_id}
                type="button"
                disabled={bloqueada}
                className={`gm-gt-zone ${activa ? "active" : ""}`}
                onClick={() => alternarZona(zona.geo_id)}
                aria-pressed={activa}
                title={`${nombreZona(zona.geo_id)} · ID ${zona.geo_id}`}
              >
                <span>{nombreZona(zona.geo_id)}</span>
                <small>
                  {zona.nombre ? `ID ${zona.geo_id} · ` : "ID e·sios · "}
                  {fechaLegible(zona.ultima_medicion_utc)}
                </small>
              </button>
            );
          })}
        </div>

        {!loadingZonas && seleccion.length < 2 && (
          <p className="gm-gt-hint">
            Selecciona al menos dos zonas para ver la comparación.
          </p>
        )}
        {sinNombre && !loadingZonas && (
          <p className="gm-gt-hint">
            Algunas zonas aparecen por su identificador porque todavía
            no tenemos sus nombres oficiales asociados en la base de datos.
          </p>
        )}
      </Panel>

      {desactualizados.length > 0 && (
        <div className="gm-gt-warning">
          <AlertTriangle size={19} />
          <div>
            <strong>Datos históricos con publicación diferida</strong>
            <p>
              Las mediciones de generación pueden publicarse con retraso.
              Última fecha de las zonas seleccionadas:
            </p>
            <div className="gm-gt-warning-dates">
              {desactualizados.map((zona) => (
                <span key={zona.geo_id}>
                  {nombreZona(zona.geo_id)}:{" "}
                  {fechaLegible(zona.ultima_medicion_utc)}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {error && <Status error>{error}</Status>}
      {loading && (
        <div className="gm-geo-loading">
          Comparando las horas disponibles...
        </div>
      )}

      {!loading && datos && (
        <>
          <div className="gm-gt-summary">
            <div className="gm-gt-summary-item">
              <MapPin size={19} />
              <span>Zonas comparadas</span>
              <strong>{seleccion.length}</strong>
            </div>
            <div className="gm-gt-summary-item">
              <CalendarDays size={19} />
              <span>Horas comunes</span>
              <strong>{datos.total_horas_comunes}</strong>
            </div>
            <div className="gm-gt-summary-item">
              <Info size={19} />
              <span>Último dato comparable</span>
              <strong className="gm-gt-date">
                {fechaLegible(datos.hasta_utc)}
              </strong>
            </div>
          </div>

          <Panel
            title={datos.nombre_indicador || "Generación medida"}
            subtitle="Comparación sobre los mismos instantes UTC"
          >
            {puntos.length > 0 ? (
              <ResponsiveContainer width="100%" height={355}>
                <LineChart
                  data={puntos}
                  margin={{ top: 10, right: 12, bottom: 8, left: 0 }}
                >
                  <CartesianGrid stroke="#263b54" strokeDasharray="3 5" />
                  <XAxis
                    dataKey="etiqueta"
                    fontSize={11}
                    stroke="#8da7c3"
                    minTickGap={45}
                  />
                  <YAxis fontSize={11} stroke="#8da7c3" width={70} />
                  <Tooltip
                    contentStyle={{
                      background: "#142238",
                      border: "1px solid #35516d",
                      borderRadius: 12,
                      color: "#eaf4ff",
                    }}
                    formatter={(valor, nombre) => [
                      `${numberES(valor)}${sufijoUnidad}`,
                      nombre,
                    ]}
                  />
                  <Legend verticalAlign="bottom" height={35} />
                  {seleccion.map((id, index) => (
                    <Line
                      key={id}
                      type="monotone"
                      dataKey={String(id)}
                      name={nombreZona(id)}
                      stroke={COLORES[index]}
                      strokeWidth={2}
                      dot={false}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="gm-empty">
                No hay horas comunes entre las zonas elegidas.
                Prueba otras zonas o un periodo más amplio.
              </div>
            )}
            <p className="gm-geo-help">
              Cada punto representa la media de las observaciones
              disponibles dentro de una hora UTC.
              {!unidad && " La unidad original aún no está identificada en la API local."}
            </p>
          </Panel>

          <Panel
            title="Comparativa territorial"
            subtitle="Resumen calculado sobre las mismas horas"
          >
            <div className="gm-geo-table-wrap">
              <table className="gm-geo-table">
                <thead>
                  <tr>
                    <th>Territorio</th>
                    <th>Media</th>
                    <th>Mínimo</th>
                    <th>Máximo</th>
                    <th>Horas</th>
                  </tr>
                </thead>
                <tbody>
                  {(datos.resumen || []).map((item) => (
                    <tr key={item.geo_id}>
                      <td>{nombreZona(item.geo_id)}</td>
                      <td>{numberES(item.valor_medio)}{sufijoUnidad}</td>
                      <td>{numberES(item.valor_minimo)}{sufijoUnidad}</td>
                      <td>{numberES(item.valor_maximo)}{sufijoUnidad}</td>
                      <td>{item.horas_comparadas}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="gm-geo-help">
              Valores horarios comparables. No se suman los registros
              ni se presentan como generación acumulada.
            </p>
          </Panel>
        </>
      )}

      <div className="gm-geo-info">
        <Info size={19} />
        <p>
          Estas cifras son mediciones históricas de e·sios, no datos
          de generación en tiempo real. Los nombres territoriales
          y las unidades se muestran únicamente cuando están
          identificados en los datos de origen.
        </p>
      </div>
    </div>
  );
}
