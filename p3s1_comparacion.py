import csv
import json
from pathlib import Path
from statistics import mean, variance
from scipy import stats

HERRAMIENTAS = ("Selenium IDE", "Jasmine", "Selenium WebDriver")
ESCENARIOS = ("centro", "izquierda", "derecha", "ausente", "vacia", "duplicados")
# Escenario de referencia para comprobar el análisis sin atribuirlo a ejecuciones reales.
DEMO = {
    "Selenium IDE": [(7, 3, 1), (10, 4, 2), (9, 4, 1), (11, 5, 2), (8, 2, 1), (12, 5, 2)],
    "Jasmine": [(5, 2, 1), (7, 2, 2), (6, 2, 1), (8, 3, 2), (4, 1, 1), (9, 3, 2)],
    "Selenium WebDriver": [(11, 4, 1), (14, 5, 2), (12, 4, 1), (15, 7, 2), (10, 3, 1), (16, 6, 2)],
}
METRICAS = ("desarrollo_min", "mantenimiento_min_mes", "defectos")

def cargar():
    ruta = Path("mediciones_comparacion.csv")
    if not ruta.exists():
        return DEMO, "simulado; sin mediciones de Selenium IDE o WebDriver"
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    datos = {}
    for fila in filas:
        clave = fila["herramienta"], fila["escenario"]
        if clave in datos:
            raise ValueError(f"Medición repetida: {clave}")
        datos[clave] = tuple(float(fila[k]) for k in METRICAS)
    return {h: [datos[h, e] for e in ESCENARIOS] for h in HERRAMIENTAS}, "mediciones CSV"

def resumir(datos, origen):
    resumen = {}
    for herramienta, filas in datos.items():
        tiempos, mantenimiento, defectos = zip(*filas)
        # Supuesto por caso: USD 12/h y 4 ejecuciones mensuales que ahorran 5 minutos cada una.
        costo = (sum(tiempos) + 6 * sum(mantenimiento)) * 12 / 60
        beneficio = len(filas) * 6 * 4 * 5 * 12 / 60
        resumen[herramienta] = dict(media_desarrollo=mean(tiempos), varianza_desarrollo=variance(tiempos),
                                    media_mantenimiento=mean(mantenimiento), defectos=sum(defectos),
                                    costo_usd=costo, beneficio_usd=beneficio,
                                    roi_6_meses=(beneficio - costo) / costo)
    grupos = [[fila[0] for fila in datos[h]] for h in HERRAMIENTAS]
    prueba = stats.friedmanchisquare(*grupos)
    correlaciones = {}
    for h, filas in datos.items():
        a, b, _ = zip(*filas)
        r = stats.spearmanr(a, b) if len(set(a)) > 1 and len(set(b)) > 1 else None
        correlaciones[h] = None if r is None else dict(rho=float(r.statistic), p=float(r.pvalue))
    return dict(origen=origen, herramientas=resumen,
                friedman=dict(estadistico=float(prueba.statistic), p=float(prueba.pvalue), alfa=0.05),
                spearman_desarrollo_mantenimiento=correlaciones)

if __name__ == "__main__":
    resultado = resumir(*cargar())
    informe = json.dumps(resultado, ensure_ascii=False, indent=2, allow_nan=False)
    Path("comparacion.json").write_text(informe, encoding="utf-8")
    print(informe)
