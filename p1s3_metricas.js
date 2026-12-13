// Complejidad de los cuerpos de prueba, repeticiones y evidencia de mutación.
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');
const { performance } = require('node:perf_hooks');
const Jasmine = require('jasmine');
const espree = require('espree');

const archivos = ['p1s1_framework_hibrido.spec.js', 'p1s2_busqueda_avanzada.spec.js'];
const decisiones = new Set(['IfStatement', 'ForStatement', 'ForOfStatement', 'ForInStatement',
  'WhileStatement', 'DoWhileStatement', 'CatchClause', 'ConditionalExpression', 'LogicalExpression']);

function recorrer(nodo, visitar) {
  if (!nodo || typeof nodo.type !== 'string') return;
  visitar(nodo);
  for (const valor of Object.values(nodo)) {
    if (Array.isArray(valor)) valor.forEach((hijo) => recorrer(hijo, visitar));
    else recorrer(valor, visitar);
  }
}

function complejidadPorPrueba(archivo) {
  const pruebas = [];
  const ast = espree.parse(fs.readFileSync(archivo, 'utf8'), { ecmaVersion: 'latest' });
  recorrer(ast, (nodo) => {
    if (nodo.type !== 'CallExpression' || nodo.callee.name !== 'it') return;
    const [titulo, callback] = nodo.arguments;
    if (!callback?.body) return;
    let ciclomatica = 1;
    recorrer(callback.body, (n) => {
      if (decisiones.has(n.type) || (n.type === 'SwitchCase' && n.test)) ciclomatica++;
    });
    pruebas.push({ archivo, prueba: titulo.value ?? '(generada dinámicamente)', ciclomatica });
  });
  return pruebas;
}

async function ejecutarRonda(semilla) {
  const runner = new Jasmine();
  runner.loadConfig({ spec_dir: '.', spec_files: archivos, env: { random: true, seed: semilla } });
  runner.exitOnCompletion = false;
  runner.env.clearReporters();
  const resultados = [];
  let inicio;
  runner.env.addReporter({
    specStarted() { inicio = performance.now(); },
    specDone(r) {
      resultados.push({ prueba: r.fullName, descripcion: r.description, estado: r.status,
        tiempo_ms: performance.now() - inicio });
    },
  });
  await runner.execute();
  console.log(JSON.stringify(resultados));
}

function ejecutarVarias(complejidad) {
  const historial = new Map();
  for (let i = 0; i < 5; i++) {
    const semilla = String(4217 + i);
    const proceso = spawnSync(process.execPath, [__filename, '--ronda', semilla], {
      encoding: 'utf8', timeout: 30000,
    });
    if (proceso.error || proceso.status !== 0) {
      throw new Error(proceso.error?.message ?? proceso.stderr ?? 'La ronda no terminó');
    }
    const ronda = JSON.parse(proceso.stdout);
    const ids = new Set(ronda.map((x) => x.prueba));
    if (!ronda.length || ids.size !== ronda.length ||
        (i && (ids.size !== historial.size || [...ids].some((id) => !historial.has(id))))) {
      throw new Error('El conjunto de pruebas cambió entre rondas');
    }
    for (const x of ronda) {
      const fila = historial.get(x.prueba) ?? { descripcion: x.descripcion, rondas: [] };
      fila.rondas.push({ semilla, estado: x.estado, tiempo_ms: x.tiempo_ms });
      historial.set(x.prueba, fila);
    }
  }
  return Array.from(historial, ([prueba, h]) => {
    const estados = h.rondas.map((r) => r.estado);
    const medida = complejidad.find((c) => c.prueba === h.descripcion) ??
      (/^caso de integración \d+$/.test(h.descripcion)
        ? complejidad.find((c) => c.prueba === '(generada dinámicamente)') : undefined);
    if (!medida || estados.length !== 5) throw new Error('Medición incompleta: ' + prueba);
    return { prueba, estados, rondas: h.rondas, ciclomatica: medida.ciclomatica,
      inestable: estados.includes('passed') && estados.includes('failed'),
      fallas: estados.filter((e) => e === 'failed').length,
      tiempo_promedio_ms: h.rondas.reduce((a, b) => a + b.tiempo_ms, 0) / estados.length };
  });
}

function leer(ruta) {
  return fs.existsSync(ruta) ? JSON.parse(fs.readFileSync(ruta, 'utf8')) : null;
}

async function main() {
  const cobertura = leer('coverage/coverage-summary.json');
  const informe = leer('reports/mutation/mutation.json');
  const respaldo = leer('mutacion_respaldo.json');
  const mutantes = informe ? Object.values(informe.files).flatMap((f) => f.mutants) : respaldo?.mutantes;
  const estados = {};
  for (const m of mutantes ?? []) estados[m.status] = (estados[m.status] ?? 0) + 1;
  const complejidad = archivos.flatMap(complejidadPorPrueba);
  const metricas = {
    complejidad,
    ejecucion: ejecutarVarias(complejidad),
    cobertura_vs_defectos: {
      ramas_pct: Object.entries(cobertura ?? {})
        .find(([nombre]) => nombre.endsWith('busqueda_binaria.js'))?.[1].branches.pct ?? null,
      mutacion: informe ? 'Stryker' : respaldo ? 'Mutantes controlados' : 'Sin medición',
      estados,
      comparacion_controlada: respaldo ? {
        ramas_inicial_pct: respaldo.ramas_inicial_pct,
        detectados_inicial: respaldo.mutantes.filter((m) => m.inicial === 'Killed').length,
        detectados_ampliada: respaldo.mutantes.filter((m) => m.status === 'Killed').length,
        total: respaldo.mutantes.length,
      } : null,
      alcance: 'Cobertura de busqueda_binaria.js, separado de las pruebas.',
    },
  };
  fs.writeFileSync('metricas.json', JSON.stringify(metricas, null, 2));
  console.log(`${metricas.ejecucion.length} pruebas, cinco repeticiones por prueba.`);
  console.log(`${metricas.ejecucion.filter((r) => r.inestable).length} pruebas inestables observadas.`);
  console.log(metricas.cobertura_vs_defectos);
  if (!metricas.ejecucion.length || metricas.ejecucion.some((r) => r.fallas > 0)) process.exitCode = 1;
}

const tarea = process.argv[2] === '--ronda' ? ejecutarRonda(process.argv[3]) : main();
tarea.catch((error) => { console.error(error); process.exitCode = 1; });
