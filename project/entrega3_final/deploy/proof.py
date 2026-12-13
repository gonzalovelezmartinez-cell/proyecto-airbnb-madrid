"""Prueba de que todo funciona: lote y API dan las puntuaciones del notebook, y la API rechaza peticiones erróneas.

Uso:  python deploy/proof.py        (escribe también deploy/proof_output.txt)
No necesita red ni claves reales: usa el cliente de pruebas de FastAPI y una clave temporal que solo existe durante la ejecución."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import warnings
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
os.environ["PROJECT_API_KEY"] = "clave-temporal-de-prueba"  # solo vive en este proceso

import serving  # noqa: E402
from api import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

warnings.filterwarnings("ignore")
buffer = io.StringIO()


def say(texto=""):
    print(texto)
    buffer.write(texto + "\n")


peticiones = pd.read_csv(AQUI / "sample_requests.csv")
esperado = pd.read_csv(AQUI / "sample_expected.csv")
cliente = TestClient(app)
CLAVE = {"X-API-Key": os.environ["PROJECT_API_KEY"]}

say("1. Trabajo por lotes frente al notebook")
with tempfile.TemporaryDirectory() as tmp:
    lote = serving.batch(AQUI / "sample_requests.csv", Path(tmp) / "salida.csv")  # el trabajo mensual, sobre las peticiones de ejemplo
    comp = lote.merge(esperado, on="id", suffixes=("_lote", "_notebook"))
    dif_lote = (comp["puntuacion_lote"].fillna(-1) - comp["puntuacion_notebook"].fillna(-1)).abs().max()
    ok_lote = bool((comp["estado_lote"] == comp["estado_notebook"]).all() and (comp["marcado_lote"] == comp["marcado_notebook"]).all() and dif_lote <= 1e-9 and len(comp) == len(esperado))
say(f"   {len(comp)} peticiones · mismo estado y mismo marcado que el notebook · diferencia máxima de puntuación: {dif_lote:.2e} · {'OK' if ok_lote else 'NO COINCIDE'}")

say("\n2. API frente al notebook (POST /predict con clave)")
dif_max, estados = 0.0, []
for _, fila in peticiones.iterrows():
    cuerpo = json.loads(fila.dropna().to_json())
    r = cliente.post("/predict", json=cuerpo, headers=CLAVE)
    esp = esperado[esperado["id"] == fila["id"]].iloc[0]
    if esp["estado"] == "ok":
        dif_max = max(dif_max, abs(r.json()["puntuacion"] - esp["puntuacion"]))
        estados.append(r.status_code == 200 and r.json()["marcado"] == bool(esp["marcado"]))
    else:
        estados.append(r.status_code == 422)
say(f"   {sum(estados)} de {len(estados)} respuestas esperadas · diferencia máxima de puntuación: {dif_max:.2e}")

say("\n3. Peticiones erróneas y cómo las rechaza la API")
buena = json.loads(peticiones[esperado["estado"] == "ok"].iloc[0].dropna().to_json())
casos = [
    ("sin clave de API", dict(json=buena, headers={})),
    ("clave de API incorrecta", dict(json=buena, headers={"X-API-Key": "otra"})),
    ("barrio que no existe", dict(json={**buena, "neighbourhood_cleansed": "Barrio Inventado"}, headers=CLAVE)),
    ("días disponibles fuera de rango (400)", dict(json={**buena, "availability_365": 400}, headers=CLAVE)),
    ("campo que no existe en el contrato", dict(json={**buena, "nombre_del_anfitrion": "X"}, headers=CLAVE)),
    ("texto en un campo numérico", dict(json={**buena, "accommodates": "muchos"}, headers=CLAVE)),
    ("anuncio fuera de alcance (3 días disponibles)", dict(json={**buena, "availability_365": 3}, headers=CLAVE)),
    ("falta un campo obligatorio", dict(json={k: v for k, v in buena.items() if k != "room_type"}, headers=CLAVE)),
]
say("   | Petición | Código | Respuesta de la API |\n   |---|---|---|")
for nombre, kw in casos:
    r = cliente.post("/predict", **kw)
    detalle = r.json().get("detail")
    if isinstance(detalle, list):
        detalle = "; ".join(f"{'.'.join(map(str, d['loc'][1:]))}: {d['msg']}" for d in detalle)
    say(f"   | {nombre} | {r.status_code} | {str(detalle)[:110]} |")

(AQUI / "proof_output.txt").write_text(buffer.getvalue(), encoding="utf-8")
sys.exit(0 if ok_lote and all(estados) else 1)
