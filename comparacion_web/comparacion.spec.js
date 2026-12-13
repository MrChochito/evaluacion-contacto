const fs = require('node:fs');
const path = require('node:path');
const { busquedaBinaria } = require('../busqueda_binaria');

const archivo = path.join(__dirname, '..', 'casos_sin_codigo.csv');
const casos = fs.readFileSync(archivo, 'utf8').trim().split(/\r?\n/).slice(1);
describe('Comparación · seis escenarios equivalentes', () => {
  for (const fila of casos) {
    const [descripcion, lista, valor, esperado] = fila.split(';');
    it(descripcion, () => {
      const numeros = lista ? lista.split(/\s+/).map(Number) : [];
      expect(busquedaBinaria(numeros, Number(valor))).toBe(Number(esperado));
    });
  }
});
