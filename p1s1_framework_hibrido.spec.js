// Parte 1 · Sección 1: mini-framework híbrido sobre Jasmine.
// Agrega a Jasmine: espías personalizados, pruebas de integración automáticas y datos generados según el tipo.
// Ejecutar: npx jasmine p1s1_framework_hibrido.spec.js

// ---------------- Sistema bajo prueba: una tienda pequeña (puedes usar el tuyo) ----------------
const subtotal = (items) => items.reduce((suma, i) => suma + i.precio * i.cantidad, 0); // suma precio × cantidad
const conIva = (valor) => valor * 1.15;                                // agrega el IVA del 15 %
const redondear = (valor) => Math.round(valor * 100) / 100;            // deja 2 decimales
function procesarPedido(items, notificar) {                            // calcula el total y avisa al cliente
  const total = redondear(conIva(subtotal(items)));                    // integra los tres módulos
  notificar(`Total a pagar: ${total}`);                                // dependencia externa (correo, SMS…)
  return total;                                                        // devuelve el total
}

// ---------------- 1. Espía personalizado ----------------
function espia(implementacion = () => undefined) {                     // crea un doble de prueba
  // Devuelve una función que guarde cada llamada (argumentos y resultado) y que tenga
  //       métodos propios, por ejemplo veces() y llamadaCon(...args). Comenta cada línea.
  const llamadas = []; // Guarda el historial de invocaciones.
  function doble(...args) {
    const resultado = implementacion.apply(this, args); // Conserva el contexto y devuelve el resultado original.
    llamadas.push({ args, resultado }); // Registra los argumentos y el valor devuelto.
    return resultado;
  }
  doble.veces = () => llamadas.length; // Cuenta cuántas veces se invocó el doble.
  doble.llamadaCon = (...args) => llamadas.some(({ args: registrados }) =>
    args.length === registrados.length && args.every((arg, i) => Object.is(arg, registrados[i])));
  doble.historial = () => llamadas.map(({ args, resultado }) => ({ args: [...args], resultado }));
  return doble;
}

// ---------------- 2. Generación automática de datos según el tipo ----------------
function generar(tipo, cantidad = 100) {                               // genera «cantidad» valores del tipo
  // Según el tipo ('entero', 'decimal', 'item'…) devuelve una lista de valores al azar.
  const entero = (maximo) => Math.floor(Math.random() * (maximo + 1));
  const generadores = {
    entero: () => entero(100),
    decimal: () => entero(10000) / 100,
    item: () => ({ precio: entero(10000) / 100, cantidad: entero(9) + 1 }),
  };
  if (!Object.hasOwn(generadores, tipo)) {
    throw new TypeError(`Tipo desconocido: ${tipo}`);
  }
  if (!Number.isSafeInteger(cantidad) || cantidad < 0) {
    throw new RangeError('La cantidad debe ser un entero no negativo');
  }
  return Array.from({ length: cantidad }, generadores[tipo]);
}

// ---------------- 3. Integración automática ----------------
function integracionAutomatica(nombre, modulos, casos) {               // prueba una cadena de módulos
  // Crea un describe() con un it() por cada caso [entrada, esperado], pasando la salida
  //       de cada módulo como entrada del siguiente.
  describe(nombre, () => {
    casos.forEach(([entrada, esperado], indice) => {
      it(`caso de integración ${indice + 1}`, () => {
        const obtenido = modulos.reduce((valor, modulo) => modulo(valor), entrada);
        expect(obtenido).toEqual(esperado);
      });
    });
  });
}

// ---------------- Pruebas (agrega las tuyas) ----------------
describe('Framework híbrido', () => {
  it('el espía registra la notificación del pedido', () => {
    const notificar = espia();                                         // reemplaza el envío real
    const total = procesarPedido([{ precio: 10, cantidad: 2 }], notificar);
    expect(total).toBe(23);
    expect(notificar.llamadaCon('Total a pagar: 23')).toBeTrue();
    expect(notificar.veces()).toBe(1);                                 // se notificó una sola vez
  });
  it('genera 100 valores del tipo decimal', () => {
    expect(generar('decimal').length).toBe(100);
  });
  it('conserva el resultado y guarda el historial del espía', () => {
    const duplicar = espia((valor) => valor * 2);
    expect(duplicar(4)).toBe(8);
    expect(duplicar.historial()).toEqual([{ args: [4], resultado: 8 }]);
    expect(duplicar.llamadaCon(5)).toBeFalse();
  });

  it('genera valores válidos de cada tipo', () => {
    expect(generar('entero').every((n) => Number.isInteger(n) && n >= 0 && n <= 100)).toBeTrue();
    expect(generar('decimal').every((n) => Number.isFinite(n) && n >= 0 && n <= 100)).toBeTrue();
    expect(generar('item').every(({ precio, cantidad }) =>
      precio >= 0 && precio <= 100 && Number.isInteger(cantidad) && cantidad >= 1 && cantidad <= 10)).toBeTrue();
  });

  it('rechaza un tipo o una cantidad inválidos', () => {
    expect(() => generar('texto')).toThrowError(TypeError);
    expect(() => generar('item', -1)).toThrowError(RangeError);
  });

  integracionAutomatica('Subtotal, IVA y redondeo', [subtotal, conIva, redondear], [
    [[], 0],
    [[{ precio: 10, cantidad: 2 }], 23],
    [[{ precio: 2.55, cantidad: 1 }, { precio: 1.1, cantidad: 2 }], 5.46],
  ]);
});
