// Instante UTC de la API ("2026-10-30T00:41:00+00:00") -> día en Chile ("29 oct 2026"). Si no se puede leer, el texto tal cual.
const fmt = new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'America/Santiago' });
export const seenDay = (ts) => { const d = new Date(ts); return Number.isNaN(d.valueOf()) ? ts : fmt.format(d); };
