
import { useEffect, useRef, useState } from "react";

import {
  BrainCircuit,
  CalendarDays,
  CalendarRange,
  Clock3,
  Database,
  RefreshCw,
  ShieldAlert,
  TrendingDown,
  TrendingUp,
} from "lucide-react";

import Chart from "../components/Charts";
import { Metric, Panel, Status } from "../components/Panel";

import {
  apiGet,
  dateShort,
  errorMessage,
  fechaHoraMadrid,
  etiquetaHoraMadrid,
  nextDayMadrid,
  numberES,
  timestampES,
} from "../utils";

import "../styles/Predicciones.css";

// =====================================================
// UTILIDADES DE PREDICCIÓN
// =====================================================

function puntosPrediccion(items = []) {
  return items
    .filter(
      (item) =>
        item.fecha_hora_utc &&
        item.precio_estimado_eur_mwh !== null &&
        item.precio_estimado_eur_mwh !== undefined &&
        Number.isFinite(
          Number(item.precio_estimado_eur_mwh)
        )
    )
    .map((item) => ({
      fecha: item.fecha_hora_utc,
      label: etiquetaHoraMadrid(item.fecha_hora_utc),
      valor: Number(item.precio_estimado_eur_mwh),
    }))
    .sort(
      (a, b) =>
        new Date(a.fecha).getTime() -
        new Date(b.fecha).getTime()
    );
}

function extremosPrediccion(puntos) {
  if (!puntos.length) {
    return {
      minimo: null,
      maximo: null,
    };
  }

  return puntos.reduce(
    (resultado, punto) => ({
      minimo:
        !resultado.minimo ||
        punto.valor < resultado.minimo.valor
          ? punto
          : resultado.minimo,
      maximo:
        !resultado.maximo ||
        punto.valor > resultado.maximo.valor
          ? punto
          : resultado.maximo,
    }),
    { minimo: null, maximo: null }
  );
}

function mediaPrediccion(puntos) {
  if (!puntos.length) return null;

  return (
    puntos.reduce(
      (total, punto) => total + punto.valor,
      0
    ) / puntos.length
  );
}

function detalleHora(punto) {
  return punto
    ? `${fechaHoraMadrid(punto.fecha)} · España`
    : "Sin datos";
}

// =====================================================
// PREDICCIÓN DIARIA
// =====================================================

function PrevisionManana() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const fechaObjetivo = nextDayMadrid();

  const antigua =
    result &&
    result.fecha_objetivo_utc !== fechaObjetivo;

  async function load() {
    setError("");
    setResult(null);
    setLoading(true);

    try {
      const respuesta = await apiGet(
        `/predicciones?fecha=${fechaObjetivo}`
      );

      setResult(respuesta);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  const datos = puntosPrediccion(
    result?.predicciones
  );

  const extremos = extremosPrediccion(datos);

  const horasEconomicas =
  datos.length === 24 && !antigua
    ? [...datos]
        .sort(
          (a, b) =>
            a.valor - b.valor ||
            new Date(a.fecha).getTime() -
              new Date(b.fecha).getTime()
        )
        .slice(0, 3)
    : [];

  return (
    <Panel
      className="gm-predict-block"
      title="Mañana · 24 horas UTC"
      subtitle="Modelo Ridge Regression · precio SPOT estimado en €/MWh"
      extra={
        <span className="gm-badge">
          <BrainCircuit size={14} />
          Ridge diario
        </span>
      }
    >
      <div className="gm-predict-control">
        <div className="gm-predict-target">
          <CalendarDays size={20} />

          <div>
            <small>Fecha objetivo del modelo</small>

            <strong>
              {dateShort(fechaObjetivo)} · UTC
            </strong>
          </div>
        </div>

        <button
          type="button"
          className="gm-button primary"
          disabled={loading}
          onClick={load}
        >
          {loading
            ? "Calculando..."
            : "Predecir mañana"}
        </button>
      </div>

      {error && (
        <Status error>{error}</Status>
      )}

      {antigua && (
        <Status warning>
          La fecha de esta predicción ya no
          coincide con la fecha solicitada.
          Genera una nueva predicción.
        </Status>
      )}

      {result ? (
        <>
          <div className="gm-predict-metrics">
            <Metric
              label="Precio medio estimado"
              value={`${numberES(
                mediaPrediccion(datos)
              )} €`}
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Precio mínimo"
              value={`${numberES(
                extremos.minimo?.valor
              )} €`}
              detail={detalleHora(extremos.minimo)}
              Icon={TrendingDown}
            />

            <Metric
              label="Precio máximo"
              value={`${numberES(
                extremos.maximo?.valor
              )} €`}
              detail={detalleHora(extremos.maximo)}
              Icon={TrendingUp}
            />
          </div>

          <div className="gm-predict-chart-title">
            Precio estimado por hora · horario
            peninsular español
          </div>

          <Chart
            type="line"
            data={datos}
            height={290}
            unit="€/MWh"
          />

          {horasEconomicas.length === 3 && (
            <section className="gm-cheap-section">
              <div className="gm-cheap-heading">
                <Clock3 size={24} />

                <div>
                  <h3>¿Cuándo conviene consumir electricidad?</h3>
                  <p>
                    Las tres horas con menor precio previsto
                    por Ridge para el bloque de mañana.
                  </p>
                </div>
              </div>

              <div className="gm-cheap-cards">
                {horasEconomicas.map((punto, index) => (
                  <div
                    className={`gm-cheap-card ${
                      index === 0 ? "gm-cheap-best" : ""
                    }`}
                    key={punto.fecha}
                  >
                    <span>
                      {index === 0
                        ? "MEJOR HORA"
                        : `TOP ${index + 1}`}
                    </span>

                    <strong>
                      {etiquetaHoraMadrid(punto.fecha)}
                    </strong>

                    <small>
                      {numberES(punto.valor)} €/MWh
                    </small>

                    <em>
                      {fechaHoraMadrid(punto.fecha)}
                    </em>
                  </div>
                ))}
              </div>

              <div className="gm-predict-chart-title">
                Comparación de las 24 horas previstas · €/MWh
              </div>

              <Chart
                type="bar"
                data={datos}
                height={260}
                color="#49c8bc"
                unit="€/MWh"
              />

              <p className="gm-info-line">
                Recomendación basada en precios SPOT
                estimados. Se muestran las horas de España
                peninsular correspondientes al bloque
                de 24 horas UTC del modelo.
                No representa un ahorro garantizado
                en la factura eléctrica.
              </p>
            </section>
          )}

          <p className="gm-info-line">
            Las horas del gráfico están convertidas
            a España peninsular (Europe/Madrid).
            El modelo genera un bloque de 24 horas
            UTC, que puede abarcar partes de dos
            fechas locales.
          </p>

          {datos.length !== 24 && (
            <Status warning>
              El resultado contiene {datos.length}
              valores válidos, en lugar de los
              24 esperados.
            </Status>
          )}

          <p className="gm-info-line">
            {result.advertencia ||
              "Previsión experimental. Los precios reales pueden diferir de los estimados."}
          </p>
        </>
      ) : (
        !error &&
        !loading && (
          <div className="gm-predict-placeholder">
            Solicita la predicción del próximo día.
            Las horas se mostrarán en horario
            peninsular español.
          </div>
        )
      )}
    </Panel>
  );
}

// =====================================================
// PREDICCIÓN SEMANAL
// =====================================================

function PrevisionSemana() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(1);

  const esperado = nextDayMadrid();

  async function load() {
    setError("");
    setResult(null);
    setLoading(true);

    try {
      const respuesta = await apiGet(
        "/predicciones/semana"
      );

      setResult(respuesta);
      setSelected(1);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  const items = result?.predicciones || [];

  const dias = Array.from(
    { length: 7 },
    (_, index) => {
      const n = index + 1;

      const originales = items.filter(
        (item) =>
          Number(item.dia_horizonte) === n
      );

      const puntos = puntosPrediccion(originales);

      return {
        n,
        fecha:
          originales[0]?.fecha_hora_utc?.slice(
            0,
            10
          ) || null,
        puntos,
        media: mediaPrediccion(puntos),
        horas: puntos.length,
      };
    }
  );

  const medias = dias
    .filter((dia) => dia.horas)
    .map((dia) => ({
      label: dateShort(dia.fecha),
      fecha: dia.fecha,
      valor: dia.media,
    }));

  const elegido = dias.find(
    (dia) => dia.n === selected
  );

  const curva = elegido?.puntos || [];

  const extremos = extremosPrediccion(curva);

  const todosLosPuntos = puntosPrediccion(items);

  const mediaTotal = mediaPrediccion(
    todosLosPuntos
  );

  const caducada =
    Boolean(result) &&
    result.primer_dia_utc !== esperado;

  const incompleto =
    Boolean(result) &&
    (
      items.length !== 168 ||
      dias.some((dia) => dia.horas !== 24)
    );

  return (
    <Panel
      className="gm-predict-block"
      title="Próximos 7 días · 168 horas UTC"
      subtitle="Siete modelos Ridge independientes · uno por horizonte"
      extra={
        <span className="gm-badge">
          <BrainCircuit size={14} />
          Ridge multihorizonte
        </span>
      }
    >
      <div className="gm-predict-control">
        <div className="gm-predict-target">
          <CalendarRange size={20} />

          <div>
            <small>Periodo de predicción</small>

            <strong>
              {result
                ? `${dateShort(
                    result.primer_dia_utc
                  )} – ${dateShort(
                    result.ultimo_dia_utc
                  )} · fechas UTC`
                : "7 bloques de 24 horas UTC"}
            </strong>
          </div>
        </div>

        <button
          type="button"
          className="gm-button primary"
          disabled={loading}
          onClick={load}
        >
          {loading
            ? "Generando / cargando..."
            : "Predecir 7 días"}
        </button>
      </div>

      {error && (
        <Status error>{error}</Status>
      )}

      {caducada && (
        <Status warning>
          Esta previsión comienza el{" "}
          {result.primer_dia_utc}, no en la
          fecha UTC esperada ({esperado}).
          Actualiza y vuelve a generar.
        </Status>
      )}

      {incompleto && (
        <Status warning>
          La predicción no contiene exactamente
          24 valores válidos por horizonte.
          Revisa el backend.
        </Status>
      )}

      {result ? (
        <>
          <div className="gm-predict-metrics">
            <Metric
              label="Media semanal"
              value={`${numberES(mediaTotal)} €`}
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Horizonte"
              value="7 días"
              detail="168 valores esperados"
              Icon={CalendarRange}
            />

            <Metric
              label="Modelo"
              value="Ridge"
              detail="Siete regresiones independientes"
              Icon={BrainCircuit}
            />
          </div>

          <div className="gm-predict-chart-title">
            Precio medio por bloque diario UTC · €/MWh
          </div>

          <Chart
            type="bar"
            data={medias}
            height={245}
            color="#a993ff"
            unit="€/MWh"
          />

          <div className="gm-predict-days">
            <span>
              Selecciona un bloque de predicción
              para consultar sus horas en España:
            </span>

            <div>
              {dias
                .filter((dia) => dia.horas)
                .map((dia) => (
                  <button
                    type="button"
                    key={dia.n}
                    className={selected === dia.n ? "active" : ""}
                    onClick={() => setSelected(dia.n)}
                  >
                    {dateShort(dia.fecha)}
                  </button>
                ))}
            </div>
          </div>

          <div className="gm-predict-chart-title">
            Curva horaria · bloque UTC{" "}
            {dateShort(elegido?.fecha)}
            {" · "}
            horas de España peninsular
          </div>

          <Chart
            type="line"
            color="#a993ff"
            data={curva}
            height={290}
            unit="€/MWh"
          />

          <div className="gm-predict-metrics">
            <Metric
              label="Mínimo del bloque"
              value={`${numberES(
                extremos.minimo?.valor
              )} €`}
              detail={detalleHora(extremos.minimo)}
              Icon={TrendingDown}
            />

            <Metric
              label="Máximo del bloque"
              value={`${numberES(
                extremos.maximo?.valor
              )} €`}
              detail={detalleHora(extremos.maximo)}
              Icon={TrendingUp}
            />

            <Metric
              label="Media del bloque"
              value={`${numberES(
                elegido?.media
              )} €`}
              detail="por MWh"
              Icon={Clock3}
            />
          </div>

          <p className="gm-info-line">
            Los botones identifican los bloques
            diarios UTC del modelo. Las horas y
            fechas de la curva y de los extremos
            se muestran en horario peninsular
            español. Un bloque puede incluir
            horas de dos fechas locales.
          </p>

          {result.fecha_emision_simulada_utc && (
            <p className="gm-info-line">
              Emisión simulada:{" "}
              {timestampES(
                result.fecha_emision_simulada_utc
              )}
            </p>
          )}

          <p className="gm-info-line">
            {result.advertencia ||
              "Predicción experimental. El error puede aumentar con el horizonte temporal."}
          </p>
        </>
      ) : (
        !error &&
        !loading && (
          <div className="gm-predict-placeholder">
            Selecciona «Predecir 7 días»
            para consultar las medias y
            curvas horarias estimadas.
          </div>
        )
      )}
    </Panel>
  );
}

function EvaluacionHistorica() {
  const [fecha, setFecha] = useState("2026-05-29");
  const [resultado, setResultado] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let activo = true;

    async function cargarEvaluacion() {
      setCargando(true);
      setError("");
      setResultado(null);

      try {
        const datos = await apiGet(
          `/predicciones/evaluacion?fecha=${fecha}`
        );

        if (activo) {
          setResultado(datos);
        }
      } catch (e) {
        if (activo) {
          setError(errorMessage(e));
        }
      } finally {
        if (activo) {
          setCargando(false);
        }
      }
    }

    cargarEvaluacion();

    return () => {
      activo = false;
    };
  }, [fecha]);

  const puntos = (resultado?.comparacion || []).map(
    (item) => {
      const fechaLocal = new Intl.DateTimeFormat(
        "es-ES",
        {
          timeZone: "Europe/Madrid",
          day: "2-digit",
          month: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hourCycle: "h23",
        }
      ).format(new Date(item.fecha_hora_utc));

      return {
        label: fechaLocal,
        fecha: `${fechaLocal} · España peninsular`,
        real: Number(item.precio_real_eur_mwh),
        estimado: Number(item.precio_estimado_eur_mwh),
      };
    }
  );

  const metricas = resultado?.metricas;

  return (
    <Panel
      className="gm-predict-block"
      title="Evaluación histórica · Precio real vs. Ridge"
      subtitle="Comparación de las estimaciones del modelo con los precios SPOT observados"
      extra={
        <span className="gm-badge">
          <BrainCircuit size={14} />
          Evaluación del modelo
        </span>
      }
    >
      <div className="gm-predict-control">
        <div className="gm-predict-target">
          <CalendarDays size={20} />

          <div>
            <small>Jornada histórica</small>
            <strong>
              {fecha === "2026-05-29"
                ? "29/05/2026 · Día habitual"
                : "05/04/2026 · Precios negativos"}
            </strong>
          </div>
        </div>

        <select
          className="gm-button"
          value={fecha}
          onChange={(e) => setFecha(e.target.value)}
          aria-label="Seleccionar jornada histórica"
        >
          <option value="2026-05-29">
            29/05/2026 · Día habitual
          </option>

          <option value="2026-04-05">
            05/04/2026 · Precios negativos
          </option>
        </select>
      </div>

      {cargando && (
        <div className="gm-predict-placeholder">
          Cargando evaluación histórica...
        </div>
      )}

      {error && <Status error>{error}</Status>}

      {resultado && !cargando && (
        <>
          <div className="gm-predict-metrics">
            <Metric
              label="Error medio (MAE)"
              value={`${numberES(metricas.mae)} €`}
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Error RMSE"
              value={`${numberES(metricas.rmse)} €`}
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Horas comparadas"
              value={String(resultado.total_horas)}
              detail="valores reales y estimados"
              Icon={Clock3}
            />
          </div>

          <div className="gm-predict-chart-title">
            Precio real frente a predicción Ridge · €/MWh
          </div>

          <Chart
            type="comparison"
            data={puntos}
            height={340}
            unit="€/MWh"
          />

          <p className="gm-info-line">
            Azul: precio real observado.
            {" "}
            Morado: estimación del modelo Ridge.
            {" "}
            Horas mostradas en horario peninsular español.
          </p>

          <div className="gm-predict-metrics">
            <Metric
              label="Media real"
              value={`${numberES(
                metricas.precio_medio_real
              )} €`}
              detail="por MWh"
              Icon={Database}
            />

            <Metric
              label="Media estimada"
              value={`${numberES(
                metricas.precio_medio_estimado
              )} €`}
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Horas negativas"
              value={`${metricas.horas_negativas_reales} reales`}
              detail={`${metricas.horas_negativas_estimadas} estimadas por Ridge`}
              Icon={ShieldAlert}
            />
          </div>

          <Status warning>
            {resultado.advertencia}
          </Status>
        </>
      )}
    </Panel>
  );
}


function SeguimientoDiario() {
  const [resultado, setResultado] = useState(null);
  const [fecha, setFecha] = useState("");
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let activo = true;

    async function cargar() {
      setCargando(true);
      setError("");

      try {
        const consulta = fecha
          ? `/predicciones/seguimiento?fecha=${fecha}`
          : "/predicciones/seguimiento";

        const datos = await apiGet(consulta);

        if (activo) {
          setResultado(datos);
        }
      } catch (e) {
        if (activo) {
          setError(errorMessage(e));
        }
      } finally {
        if (activo) {
          setCargando(false);
        }
      }
    }

    cargar();

    return () => {
      activo = false;
    };
  }, [fecha]);

  const registros = resultado?.registros_disponibles || [];

  const puntos = (resultado?.comparacion || []).map((item) => {
    const instante = new Date(item.fecha_hora_utc);

    const etiqueta = new Intl.DateTimeFormat("es-ES", {
      timeZone: "Europe/Madrid",
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    }).format(instante);

    return {
      label: etiqueta,
      fecha: `${etiqueta} · España peninsular`,
      real:
        item.precio_real_eur_mwh === null
          ? null
          : Number(item.precio_real_eur_mwh),
      estimado: Number(item.precio_estimado_eur_mwh),
    };
  });

  const metricas = resultado?.metricas;
  const horas = resultado?.horas_comparadas ?? 0;

  return (
    <Panel
      className="gm-predict-block"
      title="Seguimiento diario · Predicción vs. realidad"
      subtitle="Comprobación de las estimaciones Ridge guardadas previamente"
      extra={
        <span className="gm-badge">
          <Clock3 size={14} />
          Últimos 7 días
        </span>
      }
    >
      <div className="gm-predict-control">
        <div className="gm-predict-target">
          <CalendarDays size={20} />

          <div>
            <small>Jornada registrada</small>
            <strong>
              {resultado?.fecha_objetivo_utc
                ? dateShort(resultado.fecha_objetivo_utc)
                : "Sin selección"}
            </strong>
          </div>
        </div>

        <select
          className="gm-button"
          value={fecha}
          onChange={(e) => setFecha(e.target.value)}
          aria-label="Seleccionar predicción registrada"
        >
          <option value="">Última predicción</option>

          {registros.map((registro) => (
            <option
              key={registro.fecha_objetivo_utc}
              value={registro.fecha_objetivo_utc}
            >
              {dateShort(registro.fecha_objetivo_utc)}
            </option>
          ))}
        </select>
      </div>

      {cargando && (
        <div className="gm-predict-placeholder">
          Consultando predicciones guardadas...
        </div>
      )}

      {error && <Status error>{error}</Status>}

      {!cargando && !error && resultado?.estado === "sin_registros" && (
        <div className="gm-predict-placeholder">
          Todavía no hay predicciones registradas en los últimos
          siete días. Entra en «Predecir» y genera una predicción
          de mañana.
        </div>
      )}
      {!cargando &&
        !error &&
        resultado?.estado === "sin_registro_hoy" && (
          <Status warning>
            <ShieldAlert size={18} />
            {resultado.mensaje}
            {" "}
            Ya puedes seleccionar otra jornada registrada
            desde el desplegable para consultar su predicción.
          </Status>
        )}

      {!cargando &&
        !error &&
        resultado &&
        resultado.estado !== "sin_registros" &&
        resultado.estado !== "sin_registro_hoy" && (
        <>
          <div className="gm-predict-metrics">
            <Metric
              label="Horas comparadas"
              value={`${horas}/24`}
              detail={
                resultado.estado === "completa"
                  ? "Evaluación completa"
                  : resultado.estado === "parcial"
                  ? "Evaluación parcial"
                  : "Pendiente de datos reales"
              }
              Icon={Clock3}
            />

            <Metric
              label="Error medio (MAE)"
              value={
                metricas
                  ? `${numberES(metricas.mae)} €`
                  : "—"
              }
              detail="por MWh"
              Icon={BrainCircuit}
            />

            <Metric
              label="Error RMSE"
              value={
                metricas
                  ? `${numberES(metricas.rmse)} €`
                  : "—"
              }
              detail="por MWh"
              Icon={ShieldAlert}
            />
          </div>

          <div className="gm-predict-chart-title">
            Predicción guardada frente al precio SPOT real · €/MWh
          </div>

          <Chart
            type="comparison"
            data={puntos}
            height={340}
            unit="€/MWh"
          />

          <p className="gm-info-line">
            Azul: precio real observado. Morado: predicción Ridge
            guardada el {timestampES(resultado.fecha_registro_utc)}.
            Horas mostradas en horario peninsular español.
          </p>

          {resultado.estado === "pendiente" && (
            <Status warning>
              Todavía no hay horas reales completas para esta
              jornada. La curva de Ridge ya está disponible
              y la comparación se completará cuando PostgreSQL
              tenga los precios observados.
            </Status>
          )}

          {resultado.estado === "parcial" && (
            <Status warning>
              {resultado.mensaje} Las métricas se calculan
              únicamente con las horas reales disponibles.
            </Status>
          )}

          {resultado.estado === "completa" && (
            <p className="gm-info-line">
              Evaluación completada: se han comparado las
              24 horas de esta predicción.
            </p>
          )}

          <p className="gm-info-line">
            {resultado.advertencia}
          </p>
        </>
      )}
    </Panel>
  );
}


// =====================================================
// ESTADO DE ACTUALIZACIÓN DEL PIPELINE
// =====================================================

function EstadoPipeline() {
  const [pipeline, setPipeline] = useState(null);
  const [error, setError] = useState("");
  const [ultimoSpot, setUltimoSpot] = useState(null);
  const [cargando, setCargando] = useState(false);

  const anterior = useRef(false);

  async function fetchSpot() {
    try {
      const data = await apiGet(
        "/dashboard/resumen?dias=1"
      );

      setUltimoSpot(
        data.ultima_medicion_utc
      );
    } catch {
      setUltimoSpot(null);
    }
  }

  useEffect(() => {
    let active = true;

    async function poll() {
      try {
        const estado = await apiGet(
          "/sistema/pipeline/estado"
        );

        if (!active) return;

        setPipeline(estado);
        setError("");

        if (
          anterior.current &&
          !estado.ejecutando
        ) {
          fetchSpot();
        }

        anterior.current = Boolean(
          estado.ejecutando
        );
      } catch (e) {
        if (active) {
          setError(errorMessage(e));
        }
      }
    }

    poll();
    fetchSpot();

    const interval = setInterval(
      poll,
      3500
    );

    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  async function ejecutar() {
    setError("");
    setCargando(true);

    try {
      const estado = await apiGet(
        "/sistema/pipeline",
        { method: "POST" }
      );

      setPipeline(estado);
      anterior.current = true;
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setCargando(false);
    }
  }

  return (
    <section className="gm-pipeline-bar">
      <div className="gm-pipeline-icon">
        <Database size={22} />
      </div>

      <div className="gm-pipeline-text">
        <strong>Datos y actualización</strong>

        <span>
          Último SPOT:{" "}
          {timestampES(ultimoSpot)}
        </span>

        <span>
          Última ejecución desde la API:{" "}
          {pipeline?.fin_utc
            ? timestampES(pipeline.fin_utc)
            : "Sin registro en esta sesión del servidor"}
        </span>

        <small>
          {pipeline?.mensaje ||
            "Consultando estado del pipeline..."}
        </small>
      </div>

      <button
        type="button"
        className="gm-button primary"
        disabled={
          !pipeline ||
          pipeline.ejecutando ||
          cargando
        }
        onClick={ejecutar}
      >
        <RefreshCw
          size={17}
          className={
            pipeline?.ejecutando
              ? "gm-spin"
              : ""
          }
        />

        {pipeline?.ejecutando
          ? "Actualizando..."
          : "Actualizar datos"}
      </button>

      {error && (
        <Status error>{error}</Status>
      )}
    </section>
  );
}

// =====================================================
// PÁGINA PRINCIPAL
// =====================================================

export default function Predicciones() {
  const [apartado, setApartado] = useState("predecir");

  const apartados = [
    {
      id: "predecir",
      titulo: "Predecir",
      descripcion: "Día y semana",
    },
    {
      id: "seguimiento",
      titulo: "Seguimiento diario",
      descripcion: "Predicción vs. realidad",
    },
    {
      id: "historica",
      titulo: "Evaluación histórica",
      descripcion: "Casos de estudio",
    },
  ];

  return (
    <div className="gm-predictions gm-section-stack">
      <div className="gm-prediction-intro">
        <span className="gm-prediction-eyebrow">
          GRIDMIND AI · MODELOS PREDICTIVOS
        </span>

        <h2>Modelos de predicción SPOT</h2>

        <p>
          Consulta previsiones del precio eléctrico, comprueba
          sus resultados y analiza el comportamiento de Ridge.
        </p>
      </div>

      {/* NAVEGACIÓN INTERNA */}
      {/* NAVEGACIÓN INTERNA */}
      <div className="gm-prediction-tabs">
        {apartados.map((item) => (
          <button
            type="button"
            key={item.id}
            className={apartado === item.id ? "active" : ""}
            onClick={() => setApartado(item.id)}
          >
            {item.id === "predecir" && (
              <BrainCircuit size={18} />
            )}

            {item.id === "seguimiento" && (
              <Clock3 size={18} />
            )}

            {item.id === "historica" && (
              <CalendarRange size={18} />
            )}

            {item.titulo}
          </button>
        ))}
      </div>

      {/* APARTADO 1: PREDICCIONES */}
      {apartado === "predecir" && (
        <>
          <EstadoPipeline />

          <div className="gm-predict-intro">
            <div>
              <CalendarDays size={24} />
              <strong>Mañana</strong>
              <span>Ridge Regression · 24 h UTC</span>
            </div>

            <div>
              <CalendarRange size={24} />
              <strong>Semana</strong>
              <span>7 modelos Ridge · 168 h UTC</span>
            </div>

            <div>
              <Clock3 size={24} />
              <strong>Horario</strong>
              <span>Horas de España peninsular</span>
            </div>
          </div>

          <PrevisionManana />
          <PrevisionSemana />

          <Status warning>
            <ShieldAlert size={18} />
            Las predicciones son experimentales.
            Actualizar los datos no reentrena los modelos.
          </Status>
        </>
      )}

      {/* APARTADO 2: EVALUACIÓN HISTÓRICA */}
      {apartado === "historica" && (
        <>
          <EvaluacionHistorica />
        </>
      )}

      {/* APARTADO 3: SEGUIMIENTO DIARIO */}
      {apartado === "seguimiento" && (
        <SeguimientoDiario />
      )}
    </div>
  );
}
