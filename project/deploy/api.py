"""API REST de la prioridad de revisión: la misma función `serving.predict` que el lote y la app.

Arranque:   PROJECT_API_KEY=<tu clave> uvicorn api:app   (desde la carpeta deploy/)
Documentación interactiva: http://localhost:8000/docs
Rutas:      GET /health (sin clave) · POST /predict (un anuncio) · POST /predict/batch (hasta 1.000 anuncios)
La clave llega en la cabecera X-API-Key y se compara con la variable de entorno PROJECT_API_KEY; no hay ninguna clave en el repositorio.
"""
from __future__ import annotations

import os
import secrets
from typing import Any, List, Optional, Union

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import ConfigDict, create_model

import serving

API_KEY_ENV = "PROJECT_API_KEY"
MAX_BATCH = 1000
LECTURA = "Un valor alto es un indicio para revisar el anuncio, no una infracción probada."

_TIPOS = {"numero": float, "categoria": str, "fecha": str, "texto": str}


def _modelo_peticion():
    """El esquema de la petición se construye con el contrato de model_card.json."""
    contrato = serving.load_card()["contrato"]
    campos = {}
    for nombre, regla in contrato["campos"].items():
        base = Union[float, str] if nombre == "price" else _TIPOS[regla["tipo"]]
        campos[nombre] = (base, ...) if nombre in contrato["obligatorios"] else (Optional[base], None)
    campos[serving.ID_COLUMN] = (Optional[Union[int, str]], None)
    return create_model("Anuncio", __config__=ConfigDict(extra="forbid"), **campos)


Anuncio = _modelo_peticion()
app = FastAPI(title="Prioridad de revisión de viviendas turísticas", version="1.0",
              description="Puntúa anuncios de Inside Airbnb Madrid según lo parecidos que son a los que no muestran licencia. " + LECTURA)


def comprobar_clave(x_api_key: Optional[str] = Header(default=None)) -> None:
    esperada = os.environ.get(API_KEY_ENV)
    if not esperada:
        raise HTTPException(status_code=503, detail=f"El servicio no tiene configurada la variable de entorno {API_KEY_ENV}.")
    if not x_api_key or not secrets.compare_digest(x_api_key.encode(), esperada.encode()):
        raise HTTPException(status_code=401, detail="Clave de API ausente o no válida (cabecera X-API-Key).")


def _fila(res_fila) -> dict[str, Any]:
    puntuacion = res_fila[serving.ANSWER]
    respuesta = {"estado": res_fila["estado"], "detalle": res_fila["detalle"] or None,
                 serving.ANSWER: None if puntuacion != puntuacion else float(puntuacion),
                 "marcado": bool(res_fila["marcado"])}
    if serving.ID_COLUMN in res_fila.index:
        respuesta = {serving.ID_COLUMN: res_fila[serving.ID_COLUMN].item() if hasattr(res_fila[serving.ID_COLUMN], "item") else res_fila[serving.ID_COLUMN], **respuesta}
    return respuesta


@app.get("/health")
def health() -> dict[str, Any]:
    card = serving.load_card()
    return {"estado": "ok", "modelo": card["modelo"]["familia"], "snapshot": card["modelo"]["snapshot"], "umbral": card["umbral"]["valor"]}


@app.post("/predict", dependencies=[Depends(comprobar_clave)])
def predict(anuncio: Anuncio, explicar: bool = Query(False, description="Añade las variables que más empujan la puntuación")) -> dict[str, Any]:
    peticion = anuncio.model_dump(exclude_none=True)
    res = serving.predict(peticion).iloc[0]
    if res["estado"] != serving.ESTADO_OK:
        raise HTTPException(status_code=422, detail=f"{res['estado']}: {res['detalle']}")
    respuesta = {**_fila(res), "umbral": serving.load_card()["umbral"]["valor"], "lectura": LECTURA}
    if explicar:
        respuesta["factores"] = [{**f, "valor": (f["valor"].item() if hasattr(f["valor"], "item") else f["valor"])} for f in serving.explain(peticion)]
    return respuesta


@app.post("/predict/batch", dependencies=[Depends(comprobar_clave)])
def predict_batch(anuncios: List[Anuncio]) -> dict[str, Any]:
    if not 1 <= len(anuncios) <= MAX_BATCH:
        raise HTTPException(status_code=422, detail=f"Envía entre 1 y {MAX_BATCH} anuncios por petición.")
    res = serving.predict([a.model_dump(exclude_none=True) for a in anuncios])
    return {"umbral": serving.load_card()["umbral"]["valor"], "resultados": [_fila(f) for _, f in res.iterrows()], "lectura": LECTURA}
