function busquedaBinaria(lista, valor) {
  // Recibe una lista ordenada y el valor que se desea buscar.
  let izquierda = 0; // Define el primer índice de la lista.
  let derecha = lista.length - 1; // Define el último índice de la lista.

  while (izquierda <= derecha) {
    // Repite la búsqueda mientras exista un intervalo válido.
    const medio = Math.floor((izquierda + derecha) / 2); // Calcula el índice central del intervalo.

    if (lista[medio] === valor) {
      // Comprueba si el elemento central es el valor buscado.
      return medio; // Devuelve la posición donde se encontró el valor.
    }

    if (lista[medio] < valor) {
      // Comprueba si el valor buscado es mayor que el elemento central.
      izquierda = medio + 1; // Descarta la mitad izquierda y continúa por la derecha.
    } else {
      // Se ejecuta cuando el valor buscado es menor que el elemento central.
      derecha = medio - 1; // Descarta la mitad derecha y continúa por la izquierda.
    }
  }

  return -1; // Devuelve -1 cuando el valor no se encuentra en la lista.
}

module.exports = { busquedaBinaria };
