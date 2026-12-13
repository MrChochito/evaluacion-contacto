// Parte 1 · Sección 2: la búsqueda binaria del Autónomo 1 con pruebas basadas en propiedades,
// de contrato y de mutación.
// Ejecutar: npx jasmine p1s2_busqueda_avanzada.spec.js   ·   mutación: npx stryker run

const { busquedaBinaria } = require('./busqueda_binaria');

// ---------------- Contrato: precondiciones y postcondiciones ----------------
function conContrato(lista, valor) {
  if (!Array.isArray(lista) || !Number.isFinite(valor)) {
    throw new TypeError('Se requiere un arreglo y un número finito');
  }
  for (let i = 0; i < lista.length; i++) {
    if (!Number.isFinite(lista[i])) {
      throw new TypeError('Cada elemento debe ser un número finito');
    }
    if (i > 0 && lista[i - 1] > lista[i]) {
      throw new RangeError('El arreglo debe estar ordenado');
    }
  }

  const resultado = busquedaBinaria(lista, valor);
  const valido = resultado === -1
    ? !lista.includes(valor)
    : Number.isInteger(resultado) && resultado >= 0
      && resultado < lista.length && lista[resultado] === valor;
  if (!valido) {
    throw new Error('La búsqueda incumplió la postcondición');
  }
  return resultado;
}

// Genera casos reproducibles con tamaño, valores y posición de búsqueda variables.
function generarCasos(semilla, cantidad) {
  let estado = semilla >>> 0;
  function entero(limite) {
    estado = (Math.imul(1664525, estado) + 1013904223) >>> 0;
    return Math.floor((estado / 4294967296) * limite);
  }
  return Array.from({ length: cantidad }, () => {
    const lista = Array.from({ length: entero(42) }, () => entero(101) - 50)
      .sort((a, b) => a - b);
    return { lista, valor: entero(121) - 60 };
  });
}

describe('Búsqueda binaria · pruebas basadas en propiedades', () => {
  const casos = generarCasos(4217, 300);

  it('coincide con la búsqueda lineal sobre la presencia del valor', () => {
    casos.forEach(({ lista, valor }, i) => {
      const indice = busquedaBinaria(lista, valor);
      expect(indice !== -1).withContext('Caso generado ' + i)
        .toBe(lista.indexOf(valor) !== -1);
      if (indice !== -1) {
        expect(Number.isInteger(indice) && indice >= 0 && indice < lista.length)
          .withContext('Caso generado ' + i).toBeTrue();
        expect(lista[indice]).withContext('Caso generado ' + i).toBe(valor);
      }
    });
  });

  it('encuentra cada valor presente y conserva el arreglo de entrada', () => {
    casos.forEach(({ lista }) => {
      const original = [...lista];
      original.forEach((valor) => {
        const indice = busquedaBinaria(lista, valor);
        expect(lista[indice]).toBe(valor);
      });
      expect(lista).toEqual(original);
    });
  });
});

describe('Búsqueda binaria · pruebas de contrato', () => {
  it('acepta listas válidas y admite cualquiera de los índices duplicados', () => {
    expect(conContrato([1, 3, 5, 7, 9], 9)).toBe(4);
    expect([1, 2]).toContain(conContrato([1, 3, 3, 9], 3));
    expect(conContrato([], 4)).toBe(-1);
    expect(conContrato([1, 3, 5], 2)).toBe(-1);
  });

  it('rechaza entradas inválidas', () => {
    expect(() => conContrato(null, 3)).toThrowError(TypeError);
    expect(() => conContrato([1, , 3], 3)).toThrowError(TypeError);
    expect(() => conContrato([1, 3], Infinity)).toThrowError(TypeError);
    expect(() => conContrato([3, 1], 3)).toThrowError(RangeError);
  });
});

