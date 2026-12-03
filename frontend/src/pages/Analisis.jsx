
import { useEffect, useMemo, useState } from "react";

import {
  Activity,
  ArrowDownUp,
  BarChart3,
  CalendarDays,
  Factory,
  Gauge,
  Info,
  TrendingDown,
  TrendingUp,
  Wind,
  Zap,
} from "lucide-react";

import Chart from "../components/Charts";
import { Metric, Panel, Status } from "../components/Panel";

import {
  apiGet,
  errorMessage,
  numberES,
  plotPoints,
  timestampES,
} from "../utils";

import {
  buscarIndicador,
  cargarHistorico,
  elegirZona,
  obtenerZonas,
} from "../catalogo";

import "../styles/Analisis.css";


// =====================================================
// CONFIGURACIÓN DE LAS VISTAS
// =====================================================

const VISTAS = [
  {
    id: "precios",
    label: "Precios",
    Icon: Zap,
  },
  {
    id: "demanda",
    label: "Demanda",
    Icon: Activity,
  },
  {
    id: "generacion",
    label: "Generación",
    Icon: Factory,
  },
];

const INDICADORES_GENERACION = [
  10043,
  10037,
  542,
  12,
  14,
  1,
  4,
  9,
];

const TIPOS_GENERACION = {
  10043: "Generación medida",
  10037: "Generación medida",
  542: "Generación prevista",
  12: "Generación programada",
  14: "Generación programada",
  1: "Generación programada",
  4: "Generación programada",
  9: "Generación programada",
};


// =====================================================
// FUNCIONES DE CÁLCULO
// =====================================================

function calcularEstadisticas(puntos) {
  const valores = puntos
    .map((punto) => Number(punto.valor))
    .filter(Number.isFinite);

  if (valores.length === 0) {
    return null;
  }

  const suma = valores.reduce(
    (total, valor) => total + valor,
    0
  );

  const media = suma / valores.length;

  const minimo = Math.min(...valores);
  const maximo = Math.max(...valores);

  return {
    media,
    minimo,
    maximo,
    amplitud: maximo - minimo,
    total: valores.length,
  };
}

function unidadVisible(unidad) {
  const texto = String(unidad || "").trim();
  return !texto || /verificar|validar|original|pendiente/i.test(texto) ? null : texto;
}



// =====================================================
// ELEMENTOS DE INTERFAZ
// =====================================================

function CabeceraSeccion({
  etiqueta,
  titulo,
  descripcion,
}) {
  return (
    <div className="gm-analysis-heading">
      <span className="gm-analysis-eyebrow">
        {etiqueta}
      </span>

      <h3>{titulo}</h3>

      <p>{descripcion}</p>
    </div>
  );
}

function Estadisticas({
  puntos,
  unidad,
  titulo = "Media",
}) {
  const stats = useMemo(
    () => calcularEstadisticas(puntos),
    [puntos]
  );

  const u = unidadVisible(unidad);

  return (
    <div className="gm-grid-4 gm-analysis-metrics">

      <Metric
        label={titulo}
        value={numberES(stats?.media)}
        detail={u || "Media del periodo"}
        Icon={Gauge}
      />

      <Metric
        label="Mínimo"
        value={numberES(stats?.minimo)}
        detail={u || "Valor mínimo"}
        Icon={TrendingDown}
      />

      <Metric
        label="Máximo"
        value={numberES(stats?.maximo)}
        detail={u || "Valor máximo"}
        Icon={TrendingUp}
      />

      <Metric
        label="Observaciones"
        value={stats?.total ?? "—"}
        detail="Registros del periodo"
        Icon={BarChart3}
      />

    </div>
  );
}

function Nota({ children }) {
  return (
    <div className="gm-analysis-note">
      <Info size={18} />
      <p>{children}</p>
    </div>
  );
}


// =====================================================
// CONSULTA REUTILIZABLE DE UN INDICADOR
// =====================================================

function IndicadorHistorico({
  id,
  dias,
  color = "#45cfa9",
  subtitulo,
}) {
  const [estado, setEstado] = useState({
    loading: true,
    error: "",
    result: null,
    zona: null,
  });

  useEffect(() => {
    let activo = true;

    setEstado({
      loading: true,
      error: "",
      result: null,
      zona: null,
    });

    async function consultar() {
      const zonas = await obtenerZonas(
        apiGet,
        id
      );

      let zona = elegirZona(zonas, id);
      if (zona && (id === 10037 || id === 10043)) {
        const respuesta = await apiGet(`/geografia/generacion/zonas?indicador_id=${id}`).catch(() => null);
        const oficial = (respuesta?.zonas || []).find((item) => Number(item.geo_id) === Number(zona.geo_id));
        if (oficial?.nombre) zona = { ...zona, geo_name: oficial.nombre };
      }

      if (!zona) {
        throw new Error(
          "Este indicador no tiene zonas disponibles."
        );
      }

      const fechaFinal = zona.ultimo_dia_utc;

      const fechaInicial = new Date(
        `${fechaFinal}T00:00:00Z`
      );

      fechaInicial.setUTCDate(
        fechaInicial.getUTCDate() - (dias - 1)
      );

      const desde = fechaInicial.toISOString().slice(0, 10);

      const parametros = new URLSearchParams({
        indicador_id: String(id),
        geo_id: String(zona.geo_id),
        desde,
        hasta: fechaFinal,
      });

      const result = await apiGet(
        `/dashboard/serie-horaria?${parametros.toString()}`
      );

      return {
        result,
        zona,
      };
    }

    consultar()
      .then(({ result, zona }) => {
        if (!activo) return;

        setEstado({
          loading: false,
          error: "",
          result,
          zona,
        });
      })
      .catch((error) => {
        if (!activo) return;

        setEstado({
          loading: false,
          error: errorMessage(error),
          result: null,
          zona: null,
        });
      });

    return () => {
      activo = false;
    };
  }, [id, dias]);

  const ficha = buscarIndicador(id);

  const puntos = useMemo(
    () =>
      plotPoints(
        estado.result?.mediciones || [],
        dias === 1
      ),
    [estado.result, dias]
  );

  const unidad = estado.result?.unidad;

  return (
    <section className="gm-analysis-series">

      <Panel
        title={
          ficha?.nombre ||
          `Indicador ${id}`
        }
        subtitle={
          subtitulo ||
          ficha?.descripcion ||
          "Datos históricos"
        }
      >

        {estado.error && (
          <Status error>
            {estado.error}
          </Status>
        )}

        {estado.loading ? (
          <div className="gm-empty">
            Consultando PostgreSQL...
          </div>
        ) : (
          <Chart
            data={puntos}
            unit={unidadVisible(unidad) || " "}
            height={300}
            color={color}
          />
        )}

        {estado.result && (
          <div className="gm-analysis-metadata">
            <span>
              Ámbito:{" "}
              <strong>
                {estado.zona?.geo_name ||
                  (estado.zona?.geo_id === 8741 ? "Península" : `Zona ${estado.zona?.geo_id}`)}
              </strong>
            </span>

            <span>
              Unidad:{" "}
              <strong>
                {unidadVisible(unidad) || "No especificada en los metadatos"}
              </strong>
            </span>

            <span>
              Último registro:{" "}
              <strong>
                {timestampES(
                  estado.zona?.ultima_fecha_utc
                )}
              </strong>
            </span>
          </div>
        )}

      </Panel>

      <Estadisticas
        puntos={puntos}
        unidad={unidad}
      />

      <p className="gm-analysis-footnote">
        {ficha?.lectura}
      </p>

    </section>
  );
}


// =====================================================
// PESTAÑA: PRECIOS
// =====================================================

function AnalisisPrecios({ dias }) {
  const [estado, setEstado] = useState({
    loading: true,
    error: "",
    data: null,
  });

  useEffect(() => {
    let activo = true;

    setEstado({
      loading: true,
      error: "",
      data: null,
    });

    apiGet(
      `/dashboard/resumen?dias=${dias}`
    )
      .then((data) => {
        if (!activo) return;

        setEstado({
          loading: false,
          error: "",
          data,
        });
      })
      .catch((error) => {
        if (!activo) return;

        setEstado({
          loading: false,
          error: errorMessage(error),
          data: null,
        });
      });

    return () => {
      activo = false;
    };
  }, [dias]);

  const puntos = useMemo(
    () =>
      plotPoints(
        estado.data?.serie || [],
        dias === 1
      ),
    [estado.data, dias]
  );

  const diarios = useMemo(
    () =>
      (estado.data?.serie_diaria || []).map(
        (item) => ({
          fecha: item.fecha,
          label: item.fecha.slice(5),
          valor: Number(
            item.precio_medio
          ),
        })
      ),
    [estado.data]
  );

  const stats = useMemo(
    () => calcularEstadisticas(puntos),
    [puntos]
  );

  return (
    <div className="gm-analysis-content">

      <CabeceraSeccion
        etiqueta="MERCADO MAYORISTA"
        titulo="Evolución del precio SPOT"
        descripcion="Consulta precios históricos del mercado eléctrico español."
      />

      {estado.error && (
        <Status error>
          {estado.error}
        </Status>
      )}

      <div className="gm-grid-4 gm-analysis-metrics">

        <Metric
          label="Precio medio"
          value={numberES(stats?.media)}
          detail="€/MWh"
          Icon={Gauge}
        />

        <Metric
          label="Precio mínimo"
          value={numberES(stats?.minimo)}
          detail="€/MWh"
          Icon={TrendingDown}
        />

        <Metric
          label="Precio máximo"
          value={numberES(stats?.maximo)}
          detail="€/MWh"
          Icon={TrendingUp}
        />

        <Metric
          label="Variación del periodo"
          value={numberES(stats?.amplitud)}
          detail="Máximo − mínimo · €/MWh"
          Icon={ArrowDownUp}
        />

      </div>

      <Panel
        title="Curva del precio SPOT"
        subtitle="Valores reales · España, geo 3 · €/MWh · UTC"
      >
        {estado.loading ? (
          <div className="gm-empty">
            Cargando precios...
          </div>
        ) : (
          <Chart
            data={puntos}
            unit="€/MWh"
            height={340}
            color="#56c6fa"
          />
        )}
      </Panel>

      <Panel
        title="Precio medio diario"
        subtitle="Compara los precios medios entre jornadas"
      >
        {estado.loading ? (
          <div className="gm-empty">
            Cargando medias diarias...
          </div>
        ) : (
          <Chart
            data={diarios}
            type="bar"
            unit="€/MWh"
            height={270}
            color="#ae92fb"
          />
        )}
      </Panel>

      <Nota>
        El precio SPOT es una referencia del
        mercado mayorista, no el importe final
        de tu factura. Las medias se calculan
        con las mediciones disponibles y la
        última jornada puede estar incompleta.
      </Nota>

    </div>
  );
}


// =====================================================
// PESTAÑA: DEMANDA
// =====================================================

function AnalisisDemanda({ dias }) {
  return (
    <div className="gm-analysis-content">

      <CabeceraSeccion
        etiqueta="SISTEMA PENINSULAR"
        titulo="Demanda eléctrica"
        descripcion="Observa cuánta electricidad se ha demandado y cuál era la previsión."
      />

      <Nota>
        La demanda real representa valores
        registrados, mientras que la prevista
        es una estimación anterior. Se muestran
        por separado hasta verificar que las
        series tienen unidades, intervalos y
        ámbitos geográficos comparables.
      </Nota>

      <IndicadorHistorico
        id={1293}
        dias={dias}
        color="#45cfa9"
        subtitulo="Demanda registrada en el sistema peninsular"
      />

      <IndicadorHistorico
        id={544}
        dias={dias}
        color="#a78bfa"
        subtitulo="Estimación de la demanda del sistema peninsular"
      />

    </div>
  );
}


// =====================================================
// PESTAÑA: GENERACIÓN
// =====================================================

function AnalisisGeneracion({ dias }) {
  const [indicador, setIndicador] =
    useState("10043");

  const id = Number(indicador);
  const ficha = buscarIndicador(id);

  return (
    <div className="gm-analysis-content">

      <CabeceraSeccion
        etiqueta="SISTEMA DE GENERACIÓN"
        titulo="Producción y programación eléctrica"
        descripcion="Explora las principales tecnologías y su evolución histórica."
      />

      <div className="gm-analysis-generator">

        <label>
          Tecnología o indicador

          <select
            className="gm-input long"
            value={indicador}
            onChange={(event) =>
              setIndicador(event.target.value)
            }
          >
            {INDICADORES_GENERACION.map(
              (item) => (
                <option
                  key={item}
                  value={item}
                >
                  {buscarIndicador(item)?.nombre ||
                    `Indicador ${item}`}
                </option>
              )
            )}
          </select>
        </label>

        <div className="gm-analysis-kind">
          <Wind size={17} />

          {TIPOS_GENERACION[id]}
        </div>

      </div>

      <Nota>
        {ficha?.descripcion} Los datos
        programados, previstos y medidos
        representan conceptos diferentes.
        No se deben sumar ni comparar
        directamente sin verificar antes
        las unidades, zonas y periodos.
      </Nota>

      <IndicadorHistorico
        key={`${id}-${dias}`}
        id={id}
        dias={dias}
        color="#f4b860"
      />

    </div>
  );
}


// =====================================================
// PÁGINA PRINCIPAL DE ANÁLISIS
// =====================================================

export default function Analisis() {
  const [tab, setTab] =
    useState("precios");

  const [dias, setDias] =
    useState(7);

  function cambiarVista(nuevaVista) {
    setTab(nuevaVista);

    // Los históricos de indicadores permiten
    // periodos de hasta 7 días.
    if (
      nuevaVista !== "precios" &&
      dias > 7
    ) {
      setDias(7);
    }
  }

  return (
    <div className="gm-analysis-page">

      <div className="gm-analysis-intro">
        <div>
          <span className="gm-analysis-eyebrow">
            GRIDMIND AI · ANÁLISIS
          </span>

          <h2>
            Comprende el mercado eléctrico
          </h2>

          <p>
            Selecciona una temática para
            estudiar sus datos históricos.
          </p>
        </div>
      </div>

      {/* NAVEGACIÓN INTERNA */}

      <div
        className="gm-analysis-tabs"
        role="group"
        aria-label="Tipo de análisis"
      >
        {VISTAS.map(
          ({ id, label, Icon }) => (
            <button
              type="button"
              key={id}
              className={
                tab === id
                  ? "active"
                  : ""
              }
              onClick={() =>
                cambiarVista(id)
              }
            >
              <Icon size={18} />
              {label}
            </button>
          )
        )}
      </div>

      {/* FILTRO TEMPORAL */}

      <div className="gm-analysis-toolbar">
        <div className="gm-analysis-period-info">
          <CalendarDays size={18} />

          {tab === "precios"
            ? "Histórico de precios"
            : tab === "demanda"
              ? "Histórico de demanda"
              : "Histórico de generación"}
        </div>

        <label>
          Periodo de análisis

          <select
            className="gm-input"
            value={dias}
            onChange={(event) =>
              setDias(
                Number(event.target.value)
              )
            }
          >
            <option value={1}>
              Último día
            </option>

            <option value={7}>
              Últimos 7 días
            </option>

            {tab === "precios" && (
              <option value={30}>
                Últimos 30 días
              </option>
            )}
          </select>
        </label>
      </div>

      {/* CONTENIDO DE LA PESTAÑA */}

      {tab === "precios" && (
        <AnalisisPrecios dias={dias} />
      )}

      {tab === "demanda" && (
        <AnalisisDemanda dias={dias} />
      )}

      {tab === "generacion" && (
        <AnalisisGeneracion dias={dias} />
      )}

    </div>
  );
}
