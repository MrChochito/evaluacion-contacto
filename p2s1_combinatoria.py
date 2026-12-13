import csv
import json
from itertools import combinations, product
from pathlib import Path

FACTORES = {
    "producto": ["Espresso", "Americano", "Capuchino", "Latte", "Chocolate"],
    "cantidad": [1, 2, 3, 4, 5],
    "retiro": ["09:00", "09:30", "10:00", "10:30", "11:00"],
    "tarjeta": ["credito", "debito"],
    "fidelizacion": ["activa", "inactiva"],
}
PAREJAS = tuple(combinations(range(len(FACTORES)), 2))

def pares(caso):
    return {(i, caso[i], j, caso[j]) for i, j in PAREJAS}

def generar_pairwise():
    candidatos = [(c, pares(c)) for c in product(*FACTORES.values())]
    pendientes = set().union(*(p for _, p in candidatos))
    total = len(pendientes)
    seleccion = []
    while pendientes:
        caso, cobertura = max(candidatos, key=lambda par: len(par[1] & pendientes))
        seleccion.append(dict(zip(FACTORES, caso)))
        pendientes -= cobertura
    return seleccion, total

def riesgo(caso):
    return (1 + 2 * (caso["cantidad"] == 5) + (caso["retiro"] == "11:00")
            + 2 * (caso["tarjeta"] == "credito") + (caso["fidelizacion"] == "activa"))

def cargar_historial(ruta):
    if not ruta.exists():
        filas = list(product(*FACTORES.values()))
        return [dict(zip(FACTORES, fila), fallo=int(
            (fila[1] == 5 and fila[3] == "credito")
            or (fila[2] == "11:00" and fila[4] == "activa")))
            for fila in filas[::3]], "simulado"
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        historial = list(csv.DictReader(f))
    for fila in historial:
        fila["cantidad"] = int(fila["cantidad"])
        fila["fallo"] = int(fila["fallo"])
        if fila["fallo"] not in (0, 1) or any(fila[k] not in v for k, v in FACTORES.items()):
            raise ValueError("El historial contiene niveles o etiquetas no válidos")
    return historial, "archivo de ejecuciones"

def priorizar(casos, historial):
    # Naive Bayes categórico con suavizado de Laplace.
    from math import exp, log
    grupos = [[h for h in historial if h["fallo"] == y] for y in (0, 1)]
    resultados = []
    for caso in casos:
        puntajes = []
        for grupo in grupos:
            logp = log((len(grupo) + 1) / (len(historial) + 2))
            for k in FACTORES:
                valor = caso[k]
                logp += log((1 + sum(h[k] == valor for h in grupo)) /
                            (len(grupo) + len(FACTORES[k])))
            puntajes.append(logp)
        prob = 1 / (1 + exp(puntajes[0] - puntajes[1]))
        impacto = riesgo(caso)
        resultados.append(dict(caso, impacto=impacto, prob_fallo=round(prob, 4),
                               prioridad=round(impacto * prob, 4)))
    return sorted(resultados, key=lambda c: c["prioridad"], reverse=True)

def validar_priorizacion(historial):
    if len(historial) < 10:
        return {"estado": "Historial insuficiente"}
    punto = int(0.75 * len(historial))
    entrenamiento, reserva = historial[:punto], historial[punto:]
    if len({h["fallo"] for h in entrenamiento}) != 2:
        return {"estado": "El entrenamiento requiere observaciones de ambas clases"}
    filas = [dict(h) for h in reserva]
    orden_manual = sorted(filas, key=lambda h: riesgo({k: h[k] for k in FACTORES}), reverse=True)
    # La etiqueta de la reserva se conserva para evaluar, pero no entra a Naive Bayes.
    candidatos = [{k: h[k] for k in FACTORES} for h in filas]
    for i, caso in enumerate(candidatos):
        caso["_id"] = i
    orden_modelo = priorizar(candidatos, entrenamiento)
    return {
        "entrenamiento": len(entrenamiento), "reserva": len(reserva),
        "fallas_reserva": sum(x["fallo"] for x in reserva),
        "cortes": [
            {"k": k, "riesgo_manual": sum(h["fallo"] for h in orden_manual[:k]),
             "modelo_y_riesgo": sum(reserva[h["_id"]]["fallo"] for h in orden_modelo[:k])}
            for k in (5, 10) if k <= len(reserva)
        ],
    }

if __name__ == "__main__":
    casos, total = generar_pairwise()
    cubiertos = set().union(*(pares(tuple(c.values())) for c in casos))
    assert len(cubiertos) == total
    historial, origen = cargar_historial(Path("historial_combinatoria.csv"))
    salida = dict(origen=origen, ejecuciones=len(historial), pares_cubiertos=len(cubiertos),
                  pares_posibles=total, validacion=validar_priorizacion(historial),
                  casos=priorizar(casos, historial))
    Path("combinatoria.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(casos)} casos, {len(cubiertos)}/{total} pares; historial: {origen}")
    print("Validación:", salida["validacion"])
    for caso in salida["casos"][:5]:
        print(caso)
