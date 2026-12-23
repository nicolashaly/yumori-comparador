import { ApiError, basket } from '../../../lib/api';
export async function GET(request: Request) {
  const params = new URL(request.url).searchParams;
  const ids = params.get('ids') || '', zone = params.get('zona') || '';
  if ([...params.keys()].sort().join() !== 'ids,zona' || !/^(rm|regiones)$/.test(zone) || !/^[0-9a-f]{10}(,[0-9a-f]{10}){0,29}$/.test(ids)) return Response.json({ error: 'Parámetros inválidos' }, { status: 400 });
  try { return Response.json(await basket(ids.split(','), zone), { headers: { 'Cache-Control': 'no-store' } }); }
  catch (error) { return Response.json({ error: 'No se pudo calcular la compra' }, { status: error instanceof ApiError ? error.status : 503 }); }
}
