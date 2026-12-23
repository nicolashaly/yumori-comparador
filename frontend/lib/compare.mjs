export const MAX_COMPARE = 3;

// Ids de la URL (?producto=a&producto=b): sin repetir, solo los que tienen forma de id y hasta 3.
export function compareIds(value) {
  return [...new Set([value ?? []].flat().filter(id => /^[0-9a-f]{10}$/.test(id)))].slice(0, MAX_COMPARE);
}
// Cuáles tienen el valor más bajo. Con un solo dato, o si todos empatan, no hay ganador que marcar.
export function best(values) {
  const known = values.filter(value => value != null), low = Math.min(...known);
  return values.map(value => known.length > 1 && value === low && known.some(other => other > low));
}
