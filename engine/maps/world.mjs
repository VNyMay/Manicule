import { feature, mesh } from 'topojson-client';
import SHAPES from './levant-shapes.mjs';
import { countryByName } from './places.mjs';

const ISRAEL = '376';
const SYRIA = '760';
const PALESTINE = '275';

const between = (a, b, x, y) => (a.id === x && b.id === y) || (a.id === y && b.id === x);

export function buildWorld(topology, detail, palestine = false) {
  const shapes = SHAPES[detail];
  const collection = feature(topology, topology.objects.countries);
  const countries = collection.features
    .map((item) => {
      if (shapes && item.id === ISRAEL) item.geometry = shapes.israel;
      if (shapes && item.id === SYRIA) item.geometry = shapes.syria;
      if (shapes && palestine && item.id === PALESTINE) item.geometry = shapes.palestine;
      const entry = countryByName(item.properties.name);
      return Object.assign(item, { entry, name: entry ? entry.label : item.properties.name });
    })
    .filter((item) => !(palestine && item.id === ISRAEL));
  const borders = mesh(topology, topology.objects.countries, (a, b) => a !== b && !(shapes && between(a, b, ISRAEL, SYRIA)) && !(palestine && between(a, b, ISRAEL, PALESTINE)));
  if (shapes) borders.coordinates.push(...shapes.line);
  const coast = mesh(topology, topology.objects.countries, (a, b) => a === b);
  return { countries, borders, coast };
}
