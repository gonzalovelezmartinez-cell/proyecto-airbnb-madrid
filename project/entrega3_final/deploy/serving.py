"""Servicio de prioridad de revisión de viviendas turísticas sin licencia visible (Madrid, Inside Airbnb).

Un solo sitio para las tres rutas (trabajo mensual por lotes, API y app):

- SETTINGS (justo debajo): nombres de archivos y de la respuesta. Es lo único que se edita.
- El contrato (campos, rangos, alcance, umbral, variables) se lee de `model_card.json`, que escribe
  `project-evaluation.ipynb` §6 al guardar el modelo.
- `predict()` es la función que llaman las tres rutas: valida, construye las variables igual que el
  entrenamiento, puntúa y marca.
- `batch()` es el trabajo mensual:  python deploy/serving.py batch listings.csv.gz salida.csv
- `check()` comprueba que se reproducen las puntuaciones del notebook:  python deploy/serving.py check
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import re
import sys
import warnings
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

# ───────────────────────────── SETTINGS ─────────────────────────────
AQUI = Path(__file__).resolve().parent
CARD_PATH = AQUI / "model_card.json"  # contrato, umbral y versiones (lo escribe el notebook)
LOOKUP_PATH = AQUI / "lookup.parquet"  # anuncios por barrio en el último snapshot
MODEL_PATH = AQUI.parent / "model.joblib"  # el modelo vive en project/ y no se copia
ID_COLUMN = "id"  # opcional en la petición; se devuelve tal cual
ANSWER = "puntuacion"  # nombre de la respuesta: de 0 a 1, ordena los anuncios
ESTADO_OK, ESTADO_FUERA, ESTADO_INVALIDO = "ok", "fuera de alcance", "datos no válidos"
INFO_COLUMNS = ["neighbourhood_cleansed", "neighbourhood_group_cleansed", "room_type"]  # se copian a la salida del lote
# ─────────────────────────────────────────────────────────────────────


@functools.lru_cache(maxsize=1)
def load_card() -> dict:
    return json.loads(CARD_PATH.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def load_model():
    card = load_card()
    esperado = card["modelo"].get("sha256")
    if esperado and hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() != esperado:  # un .joblib es un pickle: solo se carga el que escribió el notebook
        raise RuntimeError("model.joblib no coincide con model_card.json (huella SHA-256 distinta): no se carga. Vuelve a ejecutar project-evaluation.ipynb §6.")
    _check_versions(card.get("versiones", {}))
    return joblib.load(MODEL_PATH)


@functools.lru_cache(maxsize=1)
def load_lookup() -> dict:
    cfg = load_card()["contrato"]["lookup"]
    tabla = pd.read_parquet(LOOKUP_PATH)
    return dict(zip(tabla[cfg["clave"]], tabla[cfg["valor"]]))


@functools.lru_cache(maxsize=1)
def load_distritos() -> dict:
    """Distrito de cada barrio (la petición solo necesita el barrio)."""
    tabla = pd.read_parquet(LOOKUP_PATH)
    return dict(zip(tabla["neighbourhood_cleansed"], tabla["neighbourhood_group_cleansed"])) if "neighbourhood_group_cleansed" in tabla else {}


def _check_versions(esperadas: dict) -> None:
    import platform

    import sklearn

    actuales = {"scikit-learn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__,
                "joblib": joblib.__version__, "python": platform.python_version()}
    for nombre, valor in esperadas.items():
        actual = actuales.get(nombre)
        if actual is None:
            continue
        distinto = actual != valor if nombre == "scikit-learn" else actual.split(".")[:2] != str(valor).split(".")[:2]
        if distinto:
            warnings.warn(f"{nombre}: el modelo se guardó con {valor} y aquí hay {actual}; las puntuaciones podrían cambiar.", stacklevel=2)


# ───────────────────────── validación ─────────────────────────

def _as_frame(requests) -> pd.DataFrame:
    if isinstance(requests, pd.DataFrame):
        return requests.reset_index(drop=True)
    if isinstance(requests, dict):
        return pd.DataFrame([requests])
    return pd.DataFrame(list(requests))


def _precio(valor):
    """Devuelve (precio, problema). Texto como '$1,234.00' se limpia igual que en el entrenamiento; cero o menos se trata como ausente."""
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return np.nan, None
    if isinstance(valor, str):
        limpio = re.sub(r"[^0-9.]", "", valor)
        try:
            x = float(limpio)
        except ValueError:
            return np.nan, None if not valor.strip() else "price: no es un número"
        return (x if x > 0 else np.nan), None
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return np.nan, "price: no es un número"
    return (x, None) if x > 0 else (np.nan, "price: debe ser mayor que 0")


def check_requests(raw: pd.DataFrame, lookup: dict | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Normaliza las peticiones y devuelve, por fila, los problemas encontrados (cadena vacía si no hay ninguno)."""
    card = load_card()
    contrato = card["contrato"]
    lookup = load_lookup() if lookup is None else lookup
    clave_lookup = contrato["lookup"]["clave"]
    df = raw.copy()
    n = len(df)
    problemas: list[list[str]] = [[] for _ in range(n)]

    def marcar(mascara, texto):
        for i in np.flatnonzero(np.asarray(mascara)):
            problemas[i].append(texto)

    for campo, regla in contrato["campos"].items():
        if campo not in df.columns:
            df[campo] = np.nan
        col = df[campo]
        ausente = col.isna() | (col.astype(str).str.strip() == "")
        tipo = regla["tipo"]
        if campo == "price":
            pares = [_precio(v) for v in col]
            df[campo] = [p[0] for p in pares]
            for i, p in enumerate(pares):
                if p[1]:
                    problemas[i].append(p[1])
        elif tipo == "numero":
            num = pd.to_numeric(col, errors="coerce")
            marcar(~ausente & num.isna(), f"{campo}: no es un número")
            marcar(num.notna() & ((num < regla["min"]) | (num > regla["max"])), f"{campo}: fuera de rango ({regla['min']:g} a {regla['max']:g})")
            df[campo] = num
        elif tipo == "fecha":
            fecha = pd.to_datetime(col.where(~ausente, np.nan), errors="coerce", format="ISO8601")
            marcar(~ausente & fecha.isna(), f"{campo}: no es una fecha (AAAA-MM-DD)")
            df[campo] = fecha
        elif tipo == "categoria":
            txt = col.astype(object).where(~ausente, np.nan)
            txt = txt.map(lambda v: v if isinstance(v, float) and np.isnan(v) else str(v).strip())
            permitidos = set(lookup) if campo == clave_lookup else (set(regla["permitidos"]) if regla.get("permitidos") else None)
            if permitidos is not None:
                aviso = "barrio desconocido (no está en la tabla de consulta)" if campo == clave_lookup else "valor no admitido"
                marcar(txt.notna() & ~txt.isin(permitidos), f"{campo}: {aviso}")
            df[campo] = txt.astype(object)

    sin_distrito = df["neighbourhood_group_cleansed"].isna()  # el distrito se deduce del barrio si no viene
    df.loc[sin_distrito, "neighbourhood_group_cleansed"] = df.loc[sin_distrito, "neighbourhood_cleansed"].map(load_distritos())
    for campo in contrato["obligatorios"]:
        marcar(df[campo].isna(), f"{campo}: obligatorio")
    if df["last_scraped"].isna().any():  # una petición suelta sin fecha de captura se entiende de hoy
        df["last_scraped"] = df["last_scraped"].fillna(pd.Timestamp(date.today()))
    return df, ["; ".join(p) for p in problemas]


# ───────────────────────── variables ─────────────────────────

def _contar_servicios(texto):
    if texto is None or (isinstance(texto, float) and np.isnan(texto)):
        return np.nan
    try:
        return len(json.loads(texto))
    except Exception:
        return str(texto).count(",") + 1


def build_features(df: pd.DataFrame, lookup: dict) -> pd.DataFrame:
    """Las mismas variables que en el entrenamiento (project-evaluation.ipynb, §1)."""
    card = load_card()
    num, cat = card["variables"]["numericas"], card["variables"]["categoricas"]
    f = df.copy()
    snap = f["last_scraped"]
    f["dias_desde_ultima_resena"] = (snap - f["last_review"]).dt.days.clip(lower=0)
    f["antiguedad_dias"] = (snap - f["first_review"]).dt.days.clip(lower=0)
    amen = f["amenities"].map(_contar_servicios)
    f["n_amenities"] = f["n_amenities"].where(f["n_amenities"].notna(), amen)
    f["price_per_person"] = f["price"] / f["accommodates"].replace(0, np.nan)
    f["barrio_n_anuncios"] = f["neighbourhood_cleansed"].map(lookup).astype(float)
    X = f[num + cat].copy()
    for c in num:
        X[c] = pd.to_numeric(X[c], errors="coerce").astype(float)
    for c in cat:
        X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    return X


# ───────────────────────── predicción ─────────────────────────

def predict(requests, lookup: dict | None = None) -> pd.DataFrame:
    """La función que llaman el lote, la API y la app.

    Entrada: un diccionario, una lista de diccionarios o un DataFrame con las columnas del contrato.
    Salida: una fila por petición con `estado` (ok / fuera de alcance / datos no válidos), `detalle`,
    `puntuacion` (0 a 1, solo si estado = ok) y `marcado` (True si la puntuación llega al umbral)."""
    card = load_card()
    lookup = load_lookup() if lookup is None else lookup
    df = _as_frame(requests)
    prepared, problemas = check_requests(df, lookup)
    minimo = card["alcance"]["minimo"]
    campo_alcance = card["alcance"]["campo"]
    dias = prepared[campo_alcance].to_numpy(dtype=float)
    fuera = (dias < minimo) & (dias >= card["contrato"]["campos"][campo_alcance]["min"])  # el alcance se mira antes que el resto
    invalido = np.array([bool(p) for p in problemas]) & ~fuera
    estado = np.where(invalido, ESTADO_INVALIDO, np.where(fuera, ESTADO_FUERA, ESTADO_OK))
    detalle = np.where(invalido, problemas, np.where(
        fuera, f"menos de {minimo} días disponibles al año: el modelo no se ha entrenado con estos anuncios", ""))
    puntuacion = np.full(len(df), np.nan)
    ok = estado == ESTADO_OK
    if ok.any():
        X = build_features(prepared[ok], lookup)
        puntuacion[ok] = load_model().predict_proba(X)[:, 1]
    salida = pd.DataFrame({"estado": estado, "detalle": detalle, ANSWER: puntuacion})
    salida["marcado"] = np.where(np.isnan(puntuacion), False, puntuacion >= card["umbral"]["valor"])
    if ID_COLUMN in df.columns:
        salida.insert(0, ID_COLUMN, df[ID_COLUMN].to_numpy())
    return salida


def explain(request: dict, top: int = 5) -> list[dict]:
    """Qué variables empujan la puntuación de un anuncio: cuánto cambia si se sustituye su valor por uno típico."""
    card = load_card()
    prepared, problemas = check_requests(_as_frame(request))
    if problemas[0]:
        raise ValueError(problemas[0])
    X = build_features(prepared, load_lookup())
    modelo = load_model()
    base = float(modelo.predict_proba(X)[0, 1])
    ref = {**card["referencia"]["numericas"], **card["referencia"]["categoricas"]}
    alternativas = pd.concat([X] * len(X.columns), ignore_index=True)
    for i, col in enumerate(X.columns):
        alternativas.loc[i, col] = ref[col]
    nuevas = modelo.predict_proba(alternativas)[:, 1]
    efectos = pd.Series(base - nuevas, index=X.columns).sort_values(key=abs, ascending=False).head(top)
    return [{"variable": c, "valor": (None if pd.isna(X.iloc[0][c]) else X.iloc[0][c]), "efecto_puntos": round(float(e) * 100, 1)}
            for c, e in efectos.items()]


# ───────────────────────── trabajo mensual ─────────────────────────

def build_lookup(raw: pd.DataFrame) -> pd.DataFrame:
    """Anuncios por barrio entre los que están en alcance, igual que en el entrenamiento."""
    card = load_card()
    d = raw.drop_duplicates(subset=ID_COLUMN) if ID_COLUMN in raw.columns else raw
    campo, minimo = card["alcance"]["campo"], card["alcance"]["minimo"]
    d = d[pd.to_numeric(d[campo], errors="coerce").fillna(0) >= minimo]
    cfg = card["contrato"]["lookup"]
    n = d.groupby(cfg["clave"]).size().rename(cfg["valor"])
    distrito = d.groupby(cfg["clave"])["neighbourhood_group_cleansed"].agg(lambda s: s.mode().iloc[0])
    return pd.concat([n, distrito], axis=1).reset_index()


def batch(entrada: str | Path, salida: str | Path, refresh_lookup: bool = False) -> pd.DataFrame:
    """Puntúa un fichero de anuncios (el listings.csv.gz del nuevo snapshot) y escribe la lista ordenada y un resumen de la ejecución."""
    raw = pd.read_csv(entrada, low_memory=False)
    lookup = None
    if refresh_lookup:
        tabla = build_lookup(raw)
        tabla.to_parquet(LOOKUP_PATH, index=False)
        load_lookup.cache_clear()
        load_distritos.cache_clear()
        lookup = load_lookup()
    res = predict(raw, lookup)
    info = raw[[c for c in INFO_COLUMNS if c in raw.columns]].reset_index(drop=True)
    out = pd.concat([res.iloc[:, :1] if ID_COLUMN in res.columns else pd.DataFrame(index=res.index), info,
                     res.drop(columns=[ID_COLUMN], errors="ignore")], axis=1)
    out["prioridad"] = out[ANSWER].rank(ascending=False, method="first")  # 1 = el primero que se revisa
    out = out.sort_values("prioridad", na_position="last").reset_index(drop=True)
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(salida, index=False)
    resumen = {"fecha": date.today().isoformat(), "entrada": str(entrada), "filas": int(len(out)),
               "estados": {k: int(v) for k, v in out["estado"].value_counts().items()},
               "marcados": int(out["marcado"].sum()), "umbral": load_card()["umbral"]["valor"],
               "lookup_refrescado": bool(refresh_lookup), "versiones": load_card().get("versiones", {})}
    salida.with_suffix(".json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def check(tolerancia: float = 1e-9) -> bool:
    """¿Reproduce serving.py las puntuaciones que el notebook guardó en sample_expected.csv?"""
    esperado = pd.read_csv(AQUI / "sample_expected.csv")
    res = predict(pd.read_csv(AQUI / "sample_requests.csv"))
    comp = res.merge(esperado, on=ID_COLUMN, suffixes=("_serving", "_notebook"))
    mismo_estado = bool((comp["estado_serving"] == comp["estado_notebook"]).all())
    dif = (comp[f"{ANSWER}_serving"].fillna(-1) - comp[f"{ANSWER}_notebook"].fillna(-1)).abs().max()
    mismo_marcado = bool((comp["marcado_serving"] == comp["marcado_notebook"]).all())
    ok = mismo_estado and mismo_marcado and dif <= tolerancia and len(comp) == len(esperado)
    print(f"{len(comp)} peticiones · mismo estado: {mismo_estado} · mismo marcado: {mismo_marcado} · diferencia máxima de puntuación: {dif:.2e} → {'OK' if ok else 'NO COINCIDE'}")
    return ok


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if len(argv) == 2 and argv[0] not in ("batch", "check") and not argv[0].startswith("-"):
        argv = ["batch"] + argv  # atajo de la plantilla del curso: python serving.py peticiones.csv respuestas.csv
    p = argparse.ArgumentParser(description="Prioridad de revisión de viviendas turísticas")
    sub = p.add_subparsers(dest="orden", required=True)
    b = sub.add_parser("batch", help="puntúa un fichero de anuncios y escribe la lista ordenada")
    b.add_argument("entrada")
    b.add_argument("salida")
    b.add_argument("--refresh-lookup", action="store_true", help="recalcula los anuncios por barrio con este fichero (úsalo con un snapshot completo)")
    sub.add_parser("check", help="comprueba que se reproducen las puntuaciones del notebook")
    a = p.parse_args(argv)
    if a.orden == "batch":
        out = batch(a.entrada, a.salida, a.refresh_lookup)
        print(f"{len(out)} filas · {out['estado'].value_counts().to_dict()} · marcados: {int(out['marcado'].sum())} · salida: {a.salida}")
        return 0
    return 0 if check() else 1


if __name__ == "__main__":
    sys.exit(main())
