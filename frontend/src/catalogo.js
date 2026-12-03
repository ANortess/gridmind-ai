export const INDICADORES = [
  { id: 600, nombre: 'Precio SPOT', categoria: 'Precios', descripcion: 'Precio de referencia de la electricidad en el mercado mayorista.', lectura: 'Se expresa en €/MWh. No es el importe final de una factura doméstica.' },
  { id: 544, nombre: 'Demanda prevista', categoria: 'Demanda', descripcion: 'Estimación de la demanda eléctrica peninsular.', lectura: 'Puede contrastarse con la demanda real si fechas, geografía y unidades coinciden.' },
  { id: 1293, nombre: 'Demanda real', categoria: 'Demanda', descripcion: 'Demanda eléctrica registrada en el sistema peninsular.', lectura: 'Permite identificar periodos de mayor y menor demanda.' },
  { id: 542, nombre: 'Solar fotovoltaica prevista', categoria: 'Generación', descripcion: 'Previsión de la producción eléctrica solar fotovoltaica.', lectura: 'Es una estimación; puede diferir de la generación finalmente medida.' },
  { id: 12, nombre: 'Eólica programada', categoria: 'Generación', descripcion: 'Energía eólica incluida en la programación del sistema.', lectura: 'La programación no es igual a la producción medida.' },
  { id: 14, nombre: 'Solar programada', categoria: 'Generación', descripcion: 'Energía solar fotovoltaica incluida en la programación.', lectura: 'No debe confundirse con previsión o medición final.' },
  { id: 1, nombre: 'Hidráulica programada', categoria: 'Generación', descripcion: 'Energía hidráulica UGH programada.', lectura: 'Representa energía programada, no necesariamente medida.' },
  { id: 4, nombre: 'Nuclear programada', categoria: 'Generación', descripcion: 'Energía nuclear incluida en la programación.', lectura: 'La lectura corresponde a una programación.' },
  { id: 9, nombre: 'Ciclo combinado programado', categoria: 'Generación', descripcion: 'Energía programada de centrales de ciclo combinado.', lectura: 'Estas instalaciones suelen utilizar gas natural para generar electricidad.' },
  { id: 25, nombre: 'Bombeo programado', categoria: 'Consumo', descripcion: 'Electricidad programada para bombeo de agua.', lectura: 'El bombeo consume energía para almacenar potencial hidráulico.' },
  { id: 10037, nombre: 'Eólica medida', categoria: 'Generación', descripcion: 'Generación eólica registrada mediante mediciones.', lectura: 'Puede diferir de la eólica programada.' },
  { id: 10043, nombre: 'Generación total medida', categoria: 'Generación', descripcion: 'Energía total generada registrada en el sistema.', lectura: 'No representa por sí sola el reparto entre tecnologías.' },
];

export const buscarIndicador = id => INDICADORES.find(x => x.id === Number(id));

export function elegirZona(zonas, indicadorId) {
  return zonas.find(x => Number(indicadorId) === 600 && Number(x.geo_id) === 3) || zonas[0];
}

export async function obtenerZonas(apiGet, indicadorId) {
  const data = await apiGet(`/indicadores/${indicadorId}/zonas`);
  return data.zonas || [];
}

export async function cargarHistorico(apiGet, indicadorId, geo, diaFinal, dias = 1) {
  const fin = diaFinal;
  const desdeDate = new Date(`${fin}T00:00:00Z`);
  desdeDate.setUTCDate(desdeDate.getUTCDate() - (dias - 1));
  const desde = desdeDate.toISOString().slice(0, 10);
  const params = new URLSearchParams({ desde, hasta: fin, geo_id: String(geo) });
  return apiGet(`/indicadores/${indicadorId}/historico?${params}`);
}

export function nombreZona(geoId, geoName = null) {
  const codigo = `Geo ${geoId}`;

  if (geoName && String(geoName).trim()) {
    const nombre = String(geoName).trim();

    if (nombre.includes(codigo)) {
      return nombre;
    }

    return `${nombre} (${codigo})`;
  }

  const ZONAS_VERIFICADAS = {
    8741: "Península",
  };

  const nombre = ZONAS_VERIFICADAS[Number(geoId)];

  return nombre
    ? `${nombre} (${codigo})`
    : `Zona ${geoId} · nombre pendiente de verificar`;
}