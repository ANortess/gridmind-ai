
import { useEffect, useMemo, useState } from "react";

import {
  Activity,
  ArrowDownUp,
  Factory,
  Globe2,
  Info,
  MapPin,
  RefreshCw,
} from "lucide-react";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import GeneracionTerritorial from "./GeneracionTerritorial";
import { Panel, Status } from "../components/Panel";
import { apiGet, errorMessage } from "../utils";

import "../styles/Geografia.css";


// =====================================================
// CONFIGURACIÓN DE PAÍSES
// =====================================================

const PAISES = [
  { id: 3, nombre: "España", color: "#56c6fa" },
  { id: 1, nombre: "Portugal", color: "#a78bfa" },
  { id: 2, nombre: "Francia", color: "#f6b85f" },
  { id: 8826, nombre: "Alemania", color: "#4ed8aa" },
  { id: 8827, nombre: "Bélgica", color: "#fa83a9" },
  { id: 8828, nombre: "Países Bajos", color: "#d8d978" },
];


// =====================================================
// UTILIDADES
// =====================================================

function formatoPrecio(valor) {
  if (
    valor == null ||
    !Number.isFinite(Number(valor))
  ) {
    return "—";
  }

  return new Intl.NumberFormat("es-ES", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(valor));
}

function fechaCorta(valor) {
  if (!valor) return "—";

  return valor
    .replace("T", " ")
    .slice(5, 16);
}

function fechaLarga(valor) {
  if (!valor) return "Sin datos";

  const fecha = new Date(valor);

  if (Number.isNaN(fecha.getTime())) {
    return valor;
  }

  return fecha.toLocaleString("es-ES", {
    timeZone: "Europe/Madrid",
    dateStyle: "short",
    timeStyle: "short",
  });
}


// =====================================================
// PESTAÑA: PRECIOS POR PAÍSES
// =====================================================

function PreciosPaises() {
  const [seleccion, setSeleccion] = useState([3, 1, 2]);
  const [dias, setDias] = useState(7);

  const [datos, setDatos] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [recarga, setRecarga] = useState(0);

  const seleccionados = PAISES.filter((pais) =>
    seleccion.includes(pais.id)
  );

  function alternarPais(id) {
    setSeleccion((actual) => {
      if (actual.includes(id)) {
        return actual.length === 1
          ? actual
          : actual.filter((elemento) => elemento !== id);
      }

      return [...actual, id];
    });
  }

  useEffect(() => {
    let activo = true;

    setLoading(true);
    setError("");
    setDatos(null);

    async function consultar() {
      const params = new URLSearchParams({
        dias: String(dias),
      });

      seleccion.forEach((id) => {
        params.append("geo_ids", String(id));
      });

      return apiGet(
        `/geografia/comparacion?${params.toString()}`
      );
    }

    consultar()
      .then((respuesta) => {
        if (activo) {
          setDatos(respuesta);
        }
      })
      .catch((err) => {
        if (activo) {
          setError(errorMessage(err));
        }
      })
      .finally(() => {
        if (activo) {
          setLoading(false);
        }
      });

    return () => {
      activo = false;
    };
  }, [seleccion, dias, recarga]);

  const series = useMemo(
    () =>
      (datos?.serie || []).map((punto) => ({
        ...punto,
        etiqueta: fechaCorta(punto.fecha_utc),
      })),
    [datos]
  );

  const resultados = datos?.resumen || [];

  const referenciaEspana = resultados.find(
    (item) => item.geo_id === 3
  );

  return (
    <div className="gm-geo-prices">

      {/* FILTROS */}

      <Panel
        title="Configura tu comparación"
        subtitle="Selecciona uno o varios países y el periodo de análisis."
      >
        <div className="gm-geo-filters">

          <div className="gm-geo-country-group">
            <span className="gm-geo-label">
              Países
            </span>

            <div className="gm-geo-countries">
              {PAISES.map((pais) => {
                const activo = seleccion.includes(pais.id);

                return (
                  <button
                    key={pais.id}
                    type="button"
                    className={`gm-geo-country ${
                      activo ? "selected" : ""
                    }`}
                    onClick={() =>
                      alternarPais(pais.id)
                    }
                    aria-pressed={activo}
                  >
                    <span
                      className="gm-geo-dot"
                      style={{
                        backgroundColor: pais.color,
                      }}
                    />

                    {pais.nombre}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="gm-geo-period">
            Periodo

            <select
              className="gm-input"
              value={dias}
              onChange={(e) =>
                setDias(Number(e.target.value))
              }
            >
              <option value={1}>1 día</option>
              <option value={7}>7 días</option>
              <option value={30}>30 días</option>
            </select>
          </label>

          <button
            type="button"
            className="gm-geo-refresh"
            onClick={() =>
              setRecarga((n) => n + 1)
            }
            disabled={loading}
            title="Actualizar comparación"
          >
            <RefreshCw size={17} />
            Actualizar
          </button>

        </div>
      </Panel>

      {/* ESTADOS */}

      {error && (
        <Status error>{error}</Status>
      )}

      {loading && (
        <div className="gm-geo-loading">
          Consultando precios en PostgreSQL...
        </div>
      )}

      {/* RESULTADOS */}

      {!loading && datos && (
        <>

          {/* KPIs */}

          <div className="gm-geo-stats">

            <div className="gm-geo-stat">
              <Globe2 size={20} />
              <span>Países comparados</span>
              <strong>{resultados.length}</strong>
              <small>Con datos comunes</small>
            </div>

            <div className="gm-geo-stat">
              <Activity size={20} />
              <span>Horas comparables</span>
              <strong>
                {datos.total_horas_comunes}
              </strong>
              <small>Mismas horas UTC</small>
            </div>

            <div className="gm-geo-stat">
              <MapPin size={20} />
              <span>Último dato comparable</span>
              <strong className="gm-geo-stat-date">
                {fechaLarga(datos.hasta_utc)}
              </strong>
              <small>Hora española</small>
            </div>

            <div className="gm-geo-stat">
              <ArrowDownUp size={20} />
              <span>Unidad</span>
              <strong>€/MWh</strong>
              <small>Precio mayorista SPOT</small>
            </div>

          </div>

          {/* GRÁFICO */}

          <Panel
            title="Evolución del precio SPOT"
            subtitle="Mismas horas UTC para todos los países seleccionados"
          >
            {series.length > 0 ? (
              <div className="gm-geo-chart">
                <ResponsiveContainer
                  width="100%"
                  height={370}
                >
                  <LineChart
                    data={series}
                    margin={{
                      top: 12,
                      right: 12,
                      bottom: 8,
                      left: 0,
                    }}
                  >
                    <CartesianGrid
                      stroke="#263b54"
                      strokeDasharray="3 5"
                    />

                    <XAxis
                      dataKey="etiqueta"
                      stroke="#8da7c3"
                      fontSize={11}
                      minTickGap={45}
                    />

                    <YAxis
                      stroke="#8da7c3"
                      fontSize={11}
                      width={65}
                      tickFormatter={(n) =>
                        `${Math.round(n)}`
                      }
                    />

                    <Tooltip
                      contentStyle={{
                        background: "#142238",
                        border:
                          "1px solid #35516d",
                        borderRadius: 12,
                        color: "#eaf4ff",
                      }}
                      formatter={(valor, nombre) => [
                        `${formatoPrecio(valor)} €/MWh`,
                        nombre,
                      ]}
                      labelFormatter={(_, payload) =>
                        payload?.[0]?.payload
                          ?.fecha_utc || "Hora UTC"
                      }
                    />

                    <Legend
                      verticalAlign="bottom"
                      height={35}
                    />

                    {seleccionados.map((pais) => (
                      <Line
                        key={pais.id}
                        type="monotone"
                        dataKey={String(pais.id)}
                        name={pais.nombre}
                        stroke={pais.color}
                        strokeWidth={2.2}
                        dot={false}
                        activeDot={{ r: 4 }}
                        isAnimationActive={false}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="gm-empty">
                No hay horas comunes para
                esta selección.
              </div>
            )}

            <p className="gm-geo-help">
              Cuando falta una hora en alguno
              de los países, se excluye
              de la comparación.
            </p>
          </Panel>

          {/* TABLA */}

          <Panel
            title="Comparación de precios"
            subtitle="Resumen calculado sobre las mismas horas en todos los países"
          >
            <div className="gm-geo-table-wrap">
              <table className="gm-geo-table">

                <thead>
                  <tr>
                    <th>País</th>
                    <th>Media</th>
                    <th>Mínimo</th>
                    <th>Máximo</th>
                    <th>Vs. España</th>
                  </tr>
                </thead>

                <tbody>
                  {resultados.map((item) => {
                    const pais = PAISES.find(
                      (p) => p.id === item.geo_id
                    );

                    const diferencia =
                      referenciaEspana
                        ? item.precio_medio -
                          referenciaEspana.precio_medio
                        : null;

                    return (
                      <tr key={item.geo_id}>

                        <td>
                          <span className="gm-geo-table-country">
                            <span
                              className="gm-geo-dot"
                              style={{
                                backgroundColor:
                                  pais?.color ||
                                  "#56c6fa",
                              }}
                            />

                            {pais?.nombre ||
                              `Geo ${item.geo_id}`}
                          </span>
                        </td>

                        <td>
                          {formatoPrecio(
                            item.precio_medio
                          )}
                        </td>

                        <td>
                          {formatoPrecio(
                            item.precio_minimo
                          )}
                        </td>

                        <td>
                          {formatoPrecio(
                            item.precio_maximo
                          )}
                        </td>

                        <td>
                          {diferencia === null
                            ? "—"
                            : item.geo_id === 3
                              ? "Referencia"
                              : `${
                                  diferencia > 0
                                    ? "+"
                                    : ""
                                }${formatoPrecio(
                                  diferencia
                                )}`}
                        </td>

                      </tr>
                    );
                  })}
                </tbody>

              </table>
            </div>

            <p className="gm-geo-help">
              La diferencia indica los €/MWh
              por encima o por debajo de España.
              Si España no está seleccionada,
              no se calcula.
            </p>
          </Panel>

          {/* NOTA */}

          <div className="gm-geo-info">
            <Info size={19} />

            <p>
              <strong>
                Cómo interpretar esta comparación:
              </strong>{" "}
              son precios del mercado mayorista,
              no tarifas domésticas. Las medias
              se calculan sobre horas comunes.
              Son datos históricos, no predicciones.
            </p>
          </div>

        </>
      )}
    </div>
  );
}


// =====================================================
// PÁGINA PRINCIPAL: GEOGRAFÍA ENERGÉTICA
// =====================================================

export default function Geografia() {
  const [vista, setVista] = useState("precios");

  return (
    <div className="gm-geografia">

      {/* CABECERA GENERAL */}

      <div className="gm-geo-intro">
        <div>
          <span className="gm-geo-eyebrow">
            EXPLORADOR TERRITORIAL
          </span>

          <h2>Geografía energética</h2>

          <p>
            Compara precios eléctricos entre países
            y generación medida entre territorios.
          </p>
        </div>

        <div className="gm-geo-intro-icon">
          <Globe2 size={26} />
        </div>
      </div>

      {/* PESTAÑAS */}

      <div
        className="gm-geo-tabs"
        role="group"
        aria-label="Tipo de comparación geográfica"
      >
        <button
          type="button"
          className={
            vista === "precios"
              ? "active"
              : ""
          }
          onClick={() =>
            setVista("precios")
          }
        >
          <Globe2 size={18} />
          Precios por países
        </button>

        <button
          type="button"
          className={
            vista === "generacion"
              ? "active"
              : ""
          }
          onClick={() =>
            setVista("generacion")
          }
        >
          <Factory size={18} />
          Generación por territorios
        </button>
      </div>

      {/* CONTENIDO */}

      {vista === "precios" && (
        <PreciosPaises />
      )}

      {vista === "generacion" && (
        <GeneracionTerritorial />
      )}

    </div>
  );
}
