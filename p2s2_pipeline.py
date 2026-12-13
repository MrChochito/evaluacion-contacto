import csv
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent
MODULOS = Path(os.environ.get("TESTING_NODE_MODULES", BASE / "node_modules")).resolve()
ENTORNO = dict(os.environ, NODE_PATH=str(MODULOS), PYTHONIOENCODING="utf-8")

def cli(paquete, archivo):
    return ["node", str(MODULOS / paquete / "bin" / archivo)]

def cli_desde_paquete(paquete, nombre):
    directorio = MODULOS / paquete
    ruta = directorio / "package.json"
    if not ruta.exists():
        raise RuntimeError(f"{paquete} no está instalado; ejecuta npm install")
    binarios = json.loads(ruta.read_text(encoding="utf-8"))["bin"]
    return ["node", str(directorio / (binarios if isinstance(binarios, str) else binarios[nombre]))]

def comando(args, **opciones):
    return subprocess.run(args, cwd=opciones.pop("cwd", BASE), env=ENTORNO, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=opciones.pop("timeout", 180),
                          **opciones)

def casos_csv():
    with (BASE / "casos_sin_codigo.csv").open(encoding="utf-8-sig", newline="") as f:
        casos = [dict(descripcion=r["descripcion"], lista=list(map(int, r["lista"].split())),
                      valor=int(r["valor"]), esperado=int(r["esperado"]))
                 for r in csv.DictReader(f, delimiter=";")]
    if not casos:
        raise ValueError("La tabla debe contener al menos un caso")
    return comando(["node", "ejecutar_casos_csv.js", "--csv"], input=json.dumps(casos))

def mutantes_controlados(jasmine, cobertura):
    archivo = BASE / "busqueda_binaria.js"
    original = archivo.read_text(encoding="utf-8-sig")
    cambios = [
        ("excluir último índice viable", "izquierda <= derecha", "izquierda < derecha"),
        ("omitir último elemento", "lista.length - 1;", "lista.length - 2;"),
        ("devolver la posición siguiente", "return medio;", "return medio + 1;"),
        ("devolver cero si no se encuentra", "return -1;", "return 0;"),
    ]
    resultados = []
    with TemporaryDirectory(prefix="mutacion-evaluacion-") as tmp:
        mutado = Path(tmp) / archivo.name
        spec = Path(tmp) / "p1s2_busqueda_avanzada.spec.js"
        spec.write_bytes((BASE / spec.name).read_bytes())
        inicial = Path(tmp) / "inicial.cjs"
        inicial.write_text(
            "const assert = require('node:assert/strict');"
            "const {busquedaBinaria} = require('./busqueda_binaria');"
            "assert.equal(busquedaBinaria([1,3,5,7,9], 5), 2);",
            encoding="utf-8")
        mutado.write_text(original, encoding="utf-8")
        base = comando([*jasmine, str(spec)], cwd=tmp)
        if base.returncode:
            raise RuntimeError("La suite base de mutación falló: " + base.stdout + base.stderr)
        medida = comando([*cobertura, "--reporter=json-summary", "--reports-dir=inicial-cobertura",
                          "node", str(inicial)], cwd=tmp)
        if medida.returncode:
            raise RuntimeError("Falló la cobertura del conjunto inicial: " + medida.stderr)
        total = json.loads((Path(tmp) / "inicial-cobertura/coverage-summary.json").read_text())
        ramas_inicial = next(m["branches"]["pct"] for k, m in total.items() if k.endswith(archivo.name))
        for nombre, antes, despues in cambios:
            assert antes in original
            mutado.write_text(original.replace(antes, despues, 1), encoding="utf-8")
            a = comando(["node", str(inicial)], cwd=tmp, timeout=30)
            b = comando([*jasmine, str(spec)], cwd=tmp, timeout=30)
            estado = "Survived" if b.returncode == 0 else "Killed" if "Failures:" in b.stdout else "Error"
            inicial_estado = "Survived" if a.returncode == 0 else "Killed" if "AssertionError" in a.stderr else "Error"
            resultados.append(dict(nombre=nombre, status=estado, inicial=inicial_estado))
    evidencia = dict(mutantes=resultados, ramas_inicial_pct=ramas_inicial)
    (BASE / "mutacion_respaldo.json").write_text(json.dumps(evidencia, indent=2), encoding="utf-8")
    return resultados


def ejecutar():
    jasmine = cli("jasmine", "jasmine.js")
    cobertura = cli("c8", "c8.js")
    eslint = cli("eslint", "eslint.js")
    resultados = []
    for archivo in ("metricas.json", "combinatoria.json", "comparacion.json", "modelo.json",
                    "coverage/coverage-summary.json"):
        (BASE / archivo).unlink(missing_ok=True)

    def etapa(nombre, ejecutar_etapa):
        inicio = time.perf_counter()
        try:
            r = ejecutar_etapa()
            detalle = (r.stdout + r.stderr).strip()
            ok = r.returncode == 0
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as e:
            detalle, ok = str(e), False
        resultado = dict(etapa=nombre, ok=ok, segundos=round(time.perf_counter() - inicio, 2), detalle=detalle)
        resultados.append(resultado)
        print(f"{'✓' if ok else '✗'} {nombre} ({resultado['segundos']} s)", flush=True)
        if not ok:
            print(detalle[-1200:], flush=True)
        return ok

    etapa("Análisis estático (ESLint)", lambda: comando([*eslint, "--no-config-lookup",
          "--rule", "complexity: [warn, 5]", "p1s1_framework_hibrido.spec.js", "p1s2_busqueda_avanzada.spec.js"]))
    etapa("Unitarias y cobertura (Jasmine + c8)", lambda: comando([*cobertura, "--reporter=text",
          "--reporter=json-summary", *jasmine, "--config=jasmine.json"]))
    (BASE / "mutacion_respaldo.json").unlink(missing_ok=True)
    (BASE / "reports/mutation/mutation.json").unlink(missing_ok=True)
    etapa("Mutación (Stryker)", lambda: comando([*cli_desde_paquete("@stryker-mutator/core", "stryker"), "run"]))

    def respaldo():
        m = mutantes_controlados(jasmine, cobertura)
        return subprocess.CompletedProcess([], int(any("Error" in (x["status"], x["inicial"]) for x in m)),
                                           json.dumps(m, ensure_ascii=False), "")
    etapa("Comparación con mutantes controlados", respaldo)
    etapa("Métricas avanzadas", lambda: comando(["node", "p1s3_metricas.js"]))
    etapa("Combinatorias", lambda: comando([sys.executable, "p2s1_combinatoria.py"]))
    etapa("Casos sin código (CSV)", casos_csv)
    etapa("Modelo de confiabilidad", lambda: comando([sys.executable, "p3s2_modelo_confiabilidad.py"]))
    etapa("Comparación estadística", lambda: comando([sys.executable, "p3s1_comparacion.py"]))
    return resultados

def dashboard(resultados):
    escapar = html.escape
    filas = []
    for r in resultados:
        estado = "Correcta" if r["ok"] else "Fallida"
        filas.append(f'<tr data-estado="{estado}"><td>{escapar(r["etapa"])}</td><td>{estado}</td>'
                     f'<td>{r["segundos"]}</td><td><details><summary>Ver salida</summary>'
                     f'<pre>{escapar(r["detalle"])}</pre></details></td></tr>')
    paneles = []
    ruta_metricas = BASE / "metricas.json"
    if ruta_metricas.exists():
        datos = json.loads(ruta_metricas.read_text(encoding="utf-8"))
        filas_metricas = []
        for x in datos["ejecucion"]:
            nombre = escapar(x["prueba"])
            estado = "Sí" if x["inestable"] else "No"
            filas_metricas.append(f"<tr><td>{nombre}</td><td>{len(x['estados'])}</td>"
                                  f"<td>{x['ciclomatica']}</td><td>{x['fallas']}</td>"
                                  f"<td>{estado}</td><td>{x['tiempo_promedio_ms']:.3f}</td></tr>")
        paneles.append("<h3>Métricas por prueba</h3><table><thead><tr><th>Prueba</th><th>Rondas</th>"
                       "<th>Ciclomática</th><th>Fallos</th><th>Inestable</th><th>Media (ms)</th></tr>"
                       "</thead><tbody>" + "".join(filas_metricas) + "</tbody></table>")
    for titulo, nombre in (("Métricas avanzadas", "metricas.json"), ("Casos por riesgo", "combinatoria.json"),
                           ("Confiabilidad por módulo", "modelo.json"), ("Comparación", "comparacion.json")):
        p = BASE / nombre
        if p.exists():
            paneles.append(f"<details><summary>{titulo}</summary><pre>{escapar(p.read_text(encoding='utf-8'))}</pre></details>")
    pagina = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard de pruebas</title>
<style>
body{font:16px system-ui;color:#142638;background:#edf3f7;max-width:1050px;margin:40px auto;padding:0 20px}
header,section{background:white;padding:22px;margin:16px 0;border:1px solid #cddce7;border-radius:12px}
table{border-collapse:collapse;width:100%;table-layout:fixed}th,td{text-align:left;border-bottom:1px solid #cddce7;padding:10px}
th:first-child{width:34%}th:nth-child(2),th:nth-child(3){width:13%}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f8;padding:12px;max-height:350px;overflow:auto}
details{margin:8px 0}[data-estado=Fallida] td:nth-child(2){color:#a02020}
</style><header><h1>Dashboard de pruebas</h1><p>Evaluación en Contacto con el Docente</p></header>
<section><h2>Etapas del pipeline</h2><label>Estado <select id="estado"><option>Todas</option>
<option>Correcta</option><option>Fallida</option></select></label>
<table><thead><tr><th>Etapa</th><th>Estado</th><th>Segundos</th><th>Evidencia</th></tr></thead><tbody>"""
    pagina += "".join(filas) + "</tbody></table></section><section><h2>Resultados por sección</h2>"
    pagina += "".join(paneles) + """</section><script>
document.querySelector('#estado').addEventListener('change', (evento) => {
  document.querySelectorAll('tr[data-estado]').forEach(fila => {
    fila.hidden = evento.target.value !== 'Todas' && fila.dataset.estado !== evento.target.value;
  });
});
</script></html>"""
    (BASE / "dashboard.html").write_text(pagina, encoding="utf-8")
    (BASE / "pipeline.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Dashboard generado: dashboard.html")

if __name__ == "__main__":
    resultados = ejecutar()
    dashboard(resultados)
    sys.exit(0 if all(r["ok"] for r in resultados) else 1)
