
import { useEffect, useState } from "react";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Info,
} from "lucide-react";

import Chart from "../components/Charts";
import { Panel, Status } from "../components/Panel";

import {
  INDICADORES,
  buscarIndicador,
  cargarHistorico,
  elegirZona,
  obtenerZonas,
  nombreZona as nombreZonaCatalogo,
} from "../catalogo";

import {
  apiGet,
  errorMessage,
  plotPoints,
  timestampES,
} from "../utils";

import "../styles/Datos.css";


// =====================================================
// CATEGORÍAS
// =====================================================

function unidadVisible(unidad) {
  const texto = String(unidad || "").trim();
  return !texto || /verificar|validar|original|pendiente/i.test(texto) ? null : texto;
}

const CATEGORIAS = [
  "Todos",
  "Precios",
  "Demanda",
  "Generación",
  "Consumo",
];


// =====================================================
// UTILIDADES
// =====================================================

function calcularFechaInicial(fechaFinal, dias) {
  const fecha = new Date(`${fechaFinal}T00:00:00Z`);

  fecha.setUTCDate(
    fecha.getUTCDate() - (dias - 1)
  );

  return fecha.toISOString().slice(0, 10);
}


// =====================================================
// PÁGINA EXPLORAR DATOS
// =====================================================

export default function Datos() {
  const [categoria, setCategoria] = useState("Todos");
  const [id, setId] = useState("600");

  const PAISES_SPOT = {
    1: "Portugal",
    2: "Francia",
    3: "España",
    8826: "Alemania",
    8827: "Bélgica",
    8828: "Países Bajos",
  };

  function nombreZona(geoId, geoName) {
    if (Number(id) === 600 && PAISES_SPOT[Number(geoId)]) {
      return PAISES_SPOT[Number(geoId)];
    }
    return nombreZonaCatalogo(geoId, geoName);
  }


  const [zones, setZones] = useState([]);
  const [geo, setGeo] = useState("");

  const [endDate, setEndDate] = useState("");
  const [dias, setDias] = useState(1);

  const [history, setHistory] = useState(null);

  const [zonesLoading, setZonesLoading] = useState(true);
  const [loading, setLoading] = useState(false);

  const [error, setError] = useState("");
  const [zonesError, setZonesError] = useState("");

  const info = buscarIndicador(id);

  const zone = zones.find(
    (x) => String(x.geo_id) === geo
  );

  const visible =
    categoria === "Todos"
      ? INDICADORES
      : INDICADORES.filter(
          (item) => item.categoria === categoria
        );

  const points = plotPoints(
    history?.mediciones || [],
    dias === 1
  );


  // ===================================================
  // CARGAR ZONAS CUANDO CAMBIA EL INDICADOR
  // ===================================================

  useEffect(() => {
    let alive = true;

    setZones([]);
    setGeo("");
    setEndDate("");
    setHistory(null);

    setZonesLoading(true);
    setZonesError("");
    setError("");

    obtenerZonas(apiGet, id)
      .then(async (items) => {
        if (id === "10037" || id === "10043") {
          const respuesta = await apiGet(`/geografia/generacion/zonas?indicador_id=${id}`).catch(() => null);
          const nombres = new Map((respuesta?.zonas || []).map((z) => [Number(z.geo_id), z.nombre]));
          items = items.map((zona) => ({ ...zona, geo_name: nombres.get(Number(zona.geo_id)) || zona.geo_name }));
        }
        if (!alive) return;

        setZones(items);

        const preferred = elegirZona(items, id);

        if (preferred) {
          setGeo(String(preferred.geo_id));
          setEndDate(preferred.ultimo_dia_utc);
        }
      })
      .catch((e) => {
        if (alive) {
          setZonesError(errorMessage(e));
        }
      })
      .finally(() => {
        if (alive) {
          setZonesLoading(false);
        }
      });

    return () => {
      alive = false;
    };
  }, [id]);


  // ===================================================
  // CONSULTAR HISTÓRICO
  // ===================================================

  async function consultar() {
    if (!geo || !endDate) return;

    setError("");
    setHistory(null);
    setLoading(true);

    try {
      let result;

      if (dias === 1) {
        // Un solo día:
        // consultamos las observaciones originales.

        result = await cargarHistorico(
          apiGet,
          id,
          geo,
          endDate,
          1
        );

        result = {
          ...result,
          agregacion: "original",
        };
      } else {
        // Siete días:
        // consultamos medias horarias para evitar
        // el límite de 2.000 mediciones.

        const desde = calcularFechaInicial(
          endDate,
          dias
        );

        const parametros = new URLSearchParams({
          indicador_id: String(id),
          geo_id: String(geo),
          desde,
          hasta: endDate,
        });

        result = await apiGet(
          `/dashboard/serie-horaria?${parametros.toString()}`
        );
      }

      setHistory(result);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }


  // ===================================================
  // CAMBIAR CATEGORÍA
  // ===================================================

  function cambiarCategoria(nuevaCategoria) {
    setCategoria(nuevaCategoria);

    const siguiente =
      nuevaCategoria === "Todos"
        ? INDICADORES[0]
        : INDICADORES.find(
            (item) => item.categoria === nuevaCategoria
          );

    if (siguiente) {
      setId(String(siguiente.id));
    }

    setHistory(null);
    setError("");
  }


  // ===================================================
  // CAMBIAR INDICADOR
  // ===================================================

  function cambiarIndicador(nuevoId) {
    setId(String(nuevoId));
    setHistory(null);
    setError("");
  }


  // ===================================================
  // CAMBIAR ZONA
  // ===================================================

  function cambiarZona(nuevoGeo) {
    setGeo(nuevoGeo);
    setHistory(null);
    setError("");

    const encontrada = zones.find(
      (item) =>
        String(item.geo_id) === nuevoGeo
    );

    if (encontrada) {
      setEndDate(encontrada.ultimo_dia_utc);
    }
  }


  // ===================================================
  // INTERFAZ
  // ===================================================

  return (
    <div className="gm-data gm-section-stack">

      {/* CABECERA */}

      <div className="gm-section-top">
        <div>
          <h2>Los datos, con contexto</h2>

          <p>
            12 indicadores de e·sios.
            Elige uno y descubre qué mide.
          </p>
        </div>

        <span className="gm-badge">
          <BookOpen size={14} />
          12 indicadores
        </span>
      </div>


      {/* CATEGORÍAS E INDICADORES */}

      <Panel
        title="Elige una categoría"
        subtitle="Organizamos el catálogo para que no tengas que memorizar los códigos."
      >

        <div
          className="gm-data-categories"
          role="group"
          aria-label="Categorías de indicadores"
        >

          {CATEGORIAS.map((cat) => (
            <button
              key={cat}
              type="button"
              className={
                cat === categoria
                  ? "active"
                  : ""
              }
              onClick={() =>
                cambiarCategoria(cat)
              }
            >
              {cat}
            </button>
          ))}

        </div>

        <div
          className="gm-data-list"
          role="group"
          aria-label="Indicadores"
        >

          {visible.map((item) => (
            <button
              type="button"
              key={item.id}
              className={
                String(item.id) === id
                  ? "selected"
                  : ""
              }
              onClick={() =>
                cambiarIndicador(item.id)
              }
            >
              <span>{item.nombre}</span>
              <small>#{item.id}</small>
            </button>
          ))}

        </div>

      </Panel>


      {/* EXPLICACIÓN DEL INDICADOR */}

      <div className="gm-grid-2 gm-data-explain-grid">

        <Panel className="gm-data-explanation">

          <span className="gm-badge">
            {info?.categoria}
          </span>

          <h2>{info?.nombre}</h2>

          <p>{info?.descripcion}</p>

          <div className="gm-data-how">

            <strong>
              <Info size={15} />
              Cómo interpretarlo
            </strong>

            <p>{info?.lectura}</p>

          </div>

        </Panel>


        {/* EXPLICACIÓN GEO ID */}

        <Panel className="gm-data-geo">

          <span className="gm-badge">
            Ayuda rápida
          </span>

          <h2>¿Qué significa Geo ID?</h2>

          <p>
            Es el identificador de un
            <strong> ámbito geográfico </strong>
            dentro de e·sios.
            No equivale necesariamente
            a una provincia.
          </p>

          <p>
            La API muestra los códigos existentes
            en PostgreSQL. Cuando conocemos el
            nombre del ámbito, lo mostramos
            junto a su identificador.
          </p>

          <p className="gm-data-selected">
            Zona seleccionada:{" "}

            <strong>
              {geo
                ? nombreZona(
                    geo,
                    zone?.geo_name
                  )
                : "Sin selección"}
            </strong>
          </p>

        </Panel>

      </div>


      {/* CONSULTAR HISTÓRICO */}

      <Panel
        title="Consultar histórico"
        subtitle="Datos almacenados en PostgreSQL · eje temporal UTC"
      >

        <div className="gm-filters">

          {/* SELECTOR DE ZONA */}

          <label>
            Ámbito geográfico

            <select
              className="gm-input"
              value={geo}
              disabled={
                zonesLoading ||
                !zones.length
              }
              onChange={(e) =>
                cambiarZona(e.target.value)
              }
            >

              {zones.map((zonaItem) => (
                <option
                  key={zonaItem.geo_id}
                  value={zonaItem.geo_id}
                >
                  {nombreZona(
                    zonaItem.geo_id,
                    zonaItem.geo_name
                  )}
                </option>
              ))}

            </select>
          </label>


          {/* SELECTOR DE FECHA */}

          <label>
            Fecha final

            <input
              className="gm-input"
              type="date"
              value={endDate}
              max={
                zone?.ultimo_dia_utc ||
                undefined
              }
              onChange={(e) => {
                setEndDate(e.target.value);
                setHistory(null);
                setError("");
              }}
            />
          </label>


          {/* SELECTOR DE PERIODO */}

          <label>
            Periodo

            <select
              className="gm-input"
              value={dias}
              onChange={(e) => {
                setDias(
                  Number(e.target.value)
                );
                setHistory(null);
                setError("");
              }}
            >
              <option value={1}>
                1 día
              </option>

              <option value={7}>
                7 días
              </option>
            </select>
          </label>


          {/* BOTÓN DE CONSULTA */}

          <button
            type="button"
            className="gm-button primary"
            disabled={
              !geo ||
              !endDate ||
              loading ||
              zonesLoading
            }
            onClick={consultar}
          >
            {loading
              ? "Consultando..."
              : "Ver histórico"}

            <ArrowRight size={16} />
          </button>

        </div>


        {/* FECHA DEL ÚLTIMO REGISTRO */}

        {zone && (
          <p className="gm-data-latest">
            <CheckCircle2 size={16} />

            Última medición almacenada:{" "}

            <strong>
              {timestampES(
                zone.ultima_fecha_utc
              )}
            </strong>
          </p>
        )}


        {/* ESTADOS */}

        {zonesLoading && (
          <p className="gm-muted">
            Buscando zonas disponibles...
          </p>
        )}

        {zonesError && (
          <Status error>
            {zonesError}
          </Status>
        )}

        {error && (
          <Status error>
            {error}
          </Status>
        )}


        {/* GRÁFICO */}

        {history && (
          <div className="gm-data-chart">

            <div className="gm-data-chart-head">
              <div>

                <h3>
                  {history.nombre ||
                    info?.nombre}
                </h3>

                <span>
                  {history.total_mediciones ??
                    points.length}{" "}
                  puntos ·{" "}

                  {nombreZona(
                    geo,
                    zone?.geo_name
                  )}{" "}
                  ·{" "}

                   {unidadVisible(history.unidad) || "Unidad no especificada"}
                </span>

              </div>
            </div>

            <Chart
              data={points}
              height={345}
              unit={unidadVisible(history.unidad) || " "}
            />

            <p className="gm-info-line">
              {history.agregacion === "media_horaria"
                ? "Cada punto representa una media horaria de observaciones disponibles."
                : "Se muestran observaciones originales almacenadas en PostgreSQL."}
              {" "}
              La última jornada puede
              estar incompleta.
            </p>

          </div>
        )}


        {/* ESTADO INICIAL */}

        {!history &&
          !error &&
          !zonesError &&
          !loading && (
            <div className="gm-empty">
              Selecciona una zona y un periodo
              y pulsa «Ver histórico».
            </div>
          )}

      </Panel>

    </div>
  );
}
