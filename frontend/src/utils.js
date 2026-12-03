
export const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

const ZONA_ESPANA = "Europe/Madrid";

// =====================================================
// CONSULTAS A FASTAPI
// =====================================================

export async function apiGet(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new Error(
      "No se puede conectar a FastAPI (127.0.0.1:8000)."
    );
  }

  let body;

  try {
    body = await response.json();
  } catch {
    throw new Error(
      `La API no devolvió JSON válido (HTTP ${response.status}).`
    );
  }

  if (!response.ok) {
    const detail = body?.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : `Error HTTP ${response.status}`
    );
  }

  return body;
}

// =====================================================
// FORMATOS NUMÉRICOS
// =====================================================

export function numberES(value, digits = 2) {
  if (
    value === null ||
    value === undefined ||
    !Number.isFinite(Number(value))
  ) {
    return "—";
  }

  return Number(value).toLocaleString("es-ES", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

// =====================================================
// FECHAS Y HORAS DE ESPAÑA
// =====================================================

function fechaValida(value) {
  if (!value) return null;

  const date = new Date(value);

  return Number.isNaN(date.getTime()) ? null : date;
}

export function fechaHoraMadrid(value) {
  const date = fechaValida(value);

  if (!date) return "Sin datos";

  return new Intl.DateTimeFormat("es-ES", {
    timeZone: ZONA_ESPANA,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(date);
}

export function horaMadrid(value) {
  const date = fechaValida(value);

  if (!date) return "—";

  return new Intl.DateTimeFormat("es-ES", {
    timeZone: ZONA_ESPANA,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(date);
}

export function fechaCortaMadrid(value) {
  const date = fechaValida(value);

  if (!date) return "—";

  return new Intl.DateTimeFormat("es-ES", {
    timeZone: ZONA_ESPANA,
    day: "2-digit",
    month: "2-digit",
  }).format(date);
}

export function etiquetaHoraMadrid(value) {
  const date = fechaValida(value);

  if (!date) return "—";

  return new Intl.DateTimeFormat("es-ES", {
    timeZone: ZONA_ESPANA,
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(date);
}

export function timestampES(value) {
  const date = fechaValida(value);

  if (!date) {
    return value ? String(value) : "Sin datos";
  }

  return `${new Intl.DateTimeFormat("es-ES", {
    timeZone: ZONA_ESPANA,
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(date)} (España peninsular)`;
}

// =====================================================
// FECHAS UTC UTILIZADAS POR EL BACKEND
// =====================================================

export function dateShort(iso) {
  if (
    !iso ||
    !/^\d{4}-\d{2}-\d{2}$/.test(iso)
  ) {
    return "—";
  }

  return `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
}

export function nextDayMadrid() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: ZONA_ESPANA,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());

  const values = Object.fromEntries(
    parts.map((part) => [part.type, part.value])
  );

  const date = new Date(
    Date.UTC(
      Number(values.year),
      Number(values.month) - 1,
      Number(values.day) + 1
    )
  );

  return date.toISOString().slice(0, 10);
}

export function daysBefore(iso, count) {
  const date = new Date(`${iso}T00:00:00Z`);

  date.setUTCDate(
    date.getUTCDate() - count
  );

  return date.toISOString().slice(0, 10);
}

// =====================================================
// PREPARACIÓN DE DATOS PARA GRÁFICOS
// =====================================================

export function plotPoints(
  measurements = [],
  compact = false
) {
  return measurements
    .filter(
      (item) =>
        item?.fecha_utc &&
        item.valor !== null &&
        item.valor !== undefined &&
        Number.isFinite(Number(item.valor))
    )
    .map((item) => ({
      fecha: item.fecha_utc,
      label: compact
        ? item.fecha_utc.slice(11, 16)
        : item.fecha_utc
            .slice(5, 16)
            .replace("T", " "),
      valor: Number(item.valor),
    }));
}

// =====================================================
// MENSAJES DE ERROR
// =====================================================

export function errorMessage(err) {
  return err instanceof Error
    ? err.message
    : "Error inesperado.";
}
