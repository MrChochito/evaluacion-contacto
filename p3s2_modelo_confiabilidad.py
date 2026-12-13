import csv
import json
from math import exp
from pathlib import Path
import numpy as np
from scipy.optimize import curve_fit

DEMO = {
    "pedidos": {"fallas": [2, 4, 6, 7, 8, 9, 9, 10], "complejidad": 5, "uso": 0.50},
    "busqueda": {"fallas": [2, 3, 4, 5, 5, 6, 6, 6], "complejidad": 4, "uso": 0.35},
    "fidelizacion": {"fallas": [1, 2, 2, 3, 3, 4, 4, 4], "complejidad": 3, "uso": 0.15},
}

def modelo_estocastico(t, a, b):
    # Goel-Okumoto: número esperado acumulado de fallas de un NHPP.
    return a * (-np.expm1(-b * t))

def modelo_logaritmico(t, a, b):
    # Media logarítmica de Musa-Okumoto.
    return a * np.log1p(b * t)

MODELOS = (modelo_estocastico, modelo_logaritmico)

def incrementos(y):
    t = np.arange(1, len(y) + 1, dtype=float)
    resultados = []
    for modelo in MODELOS:
        pars, _ = curve_fit(modelo, t, y, p0=(max(1, y[-1]), 0.2),
                            bounds=([0, 1e-8], [1e6, 100]), maxfev=30000)
        resultados.append(float(modelo(len(y) + 1, *pars) - modelo(len(y), *pars)))
    return np.asarray(resultados)

def ponderar(errores):
    pesos = 1 / (1 + np.asarray(errores))
    return pesos / pesos.sum()

def predecir(nombre, datos):
    y = np.asarray(datos["fallas"], dtype=float)
    if len(y) < 6 or np.any(y < 0) or not np.all(np.diff(y) >= 0):
        raise ValueError(f"Se requieren seis semanas acumuladas válidas para {nombre}")
    factor_exposicion = (1 + 0.05 * (datos["complejidad"] - 1)) * datos["uso"]
    errores = {k: [] for k in ("exponencial", "logaritmico", "combinado", "combinado_ajustado", "ultimo_incremento")}
    for semana in range(4, len(y)):
        # Solo las ventanas anteriores influyen en los pesos de la semana evaluada.
        previos = [np.mean(errores[k]) if errores[k] else 0 for k in ("exponencial", "logaritmico")]
        proyectados = incrementos(y[:semana])
        combinado = float(np.dot(ponderar(previos), proyectados))
        observado = y[semana] - y[semana - 1]
        valores = [*proyectados, combinado, combinado * factor_exposicion,
                   y[semana - 1] - y[semana - 2]]
        for k, prediccion in zip(errores, valores):
            errores[k].append(abs(float(prediccion) - observado))
    mae = {k: float(np.mean(v)) for k, v in errores.items()}
    pesos = ponderar([mae["exponencial"], mae["logaritmico"]])
    proyecciones = incrementos(y)
    tasa = float(np.dot(pesos, proyecciones)) * factor_exposicion
    return dict(modulo=nombre, complejidad=datos["complejidad"], uso=datos["uso"],
                ventanas=len(errores["combinado"]), mae_temporal=mae,
                pesos=pesos.tolist(), incrementos=proyecciones.tolist(),
                fallas_previstas=tasa, prob_sin_falla=exp(-tasa))

def cargar():
    ruta = Path("historial_confiabilidad.csv")
    if not ruta.exists():
        return DEMO, "simulado"
    modulos = {}
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        filas = sorted(csv.DictReader(f), key=lambda r: (r["modulo"], int(r["semana"])))
    for r in filas:
        d = modulos.setdefault(r["modulo"], dict(fallas=[], complejidad=int(r["complejidad"]), uso=float(r["uso"])))
        if int(r["semana"]) != len(d["fallas"]) + 1 or not 0 <= d["uso"] <= 1 or d["complejidad"] < 1:
            raise ValueError("Semanas discontinuas o métricas no válidas")
        d["fallas"].append(int(r["fallas_acumuladas"]))
    return modulos, "historial CSV"

if __name__ == "__main__":
    modulos, origen = cargar()
    informe = json.dumps(dict(origen=origen, modulos=[predecir(n, d) for n, d in modulos.items()]),
                         ensure_ascii=False, indent=2, allow_nan=False)
    Path("modelo.json").write_text(informe, encoding="utf-8")
    print(informe)
