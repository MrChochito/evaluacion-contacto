import csv
import os
from pathlib import Path
from time import perf_counter

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

RAIZ = Path(__file__).resolve().parent
with (RAIZ.parent / "casos_sin_codigo.csv").open(encoding="utf-8-sig", newline="") as f:
    casos = list(csv.DictReader(f, delimiter=";"))

url = os.environ.get("EVALUACION_WEB_URL", "http://127.0.0.1:8765/")
fallos = 0
with webdriver.Chrome() as navegador:
    for caso in casos:
        inicio = perf_counter()
        navegador.get(url)
        navegador.find_element(By.ID, "lista").send_keys(caso["lista"])
        navegador.find_element(By.ID, "valor").send_keys(caso["valor"])
        navegador.find_element(By.ID, "buscar").click()
        salida = WebDriverWait(navegador, 5).until(
            lambda driver: driver.find_element(By.ID, "resultado").text or False)
        ok = salida == caso["esperado"]
        fallos += not ok
        print(f"{'PASA' if ok else 'FALLA'} {caso['descripcion']}: {salida}; {(perf_counter()-inicio)*1000:.1f} ms")
raise SystemExit(1 if fallos else 0)
