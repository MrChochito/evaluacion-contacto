const { busquedaBinaria } = require('./busqueda_binaria');

if (process.argv[2] !== '--csv') throw new Error('Indica --csv');
const casos = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
let fallos = 0;
for (const caso of casos) {
  const obtenido = busquedaBinaria(caso.lista, caso.valor);
  const pasa = obtenido === caso.esperado;
  if (!pasa) fallos++;
  console.log(`${pasa ? '✓' : '✗'} ${caso.descripcion}: esperado ${caso.esperado}, obtenido ${obtenido}`);
}
process.exitCode = fallos ? 1 : 0;
