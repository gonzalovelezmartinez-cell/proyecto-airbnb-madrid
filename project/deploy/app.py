"""App de Streamlit para el responsable de inspección.

Arranque:  streamlit run deploy/app.py
Dos usos: puntuar un anuncio suelto (con las variables que más pesan) y puntuar la lista mensual completa (CSV de Inside Airbnb).
Los campos del formulario se construyen con el contrato de model_card.json, igual que la API."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

import serving

st.set_page_config(page_title="Prioridad de revisión de viviendas turísticas", layout="wide")
card = serving.load_card()
contrato = card["contrato"]
umbral = card["umbral"]["valor"]

st.title("Prioridad de revisión de viviendas turísticas")
st.caption(f"Madrid · Inside Airbnb, snapshot {card['modelo']['snapshot']} · modelo: {card['modelo']['familia']}. "
           "La puntuación ordena los anuncios según lo parecidos que son a los que no muestran licencia: es un indicio para revisar, no una infracción probada.")

tab_uno, tab_lista = st.tabs(["Un anuncio", "Lista mensual"])

with tab_uno:
    barrios = sorted(serving.load_lookup())
    col1, col2, col3 = st.columns(3)
    barrio = col1.selectbox("Barrio", barrios, index=None, placeholder="Elige un barrio")
    tipos = contrato["campos"]["room_type"]["permitidos"]
    tipo = col2.selectbox("Tipo de alojamiento", tipos, index=None, placeholder="Elige un tipo")
    disponibles = col3.number_input("Días disponibles en los próximos 365", min_value=0, max_value=365, value=None, step=1)
    peticion: dict = {}
    with st.expander("Más datos del anuncio (opcionales: cuantos más se den, más fiable es la puntuación)"):
        columnas = st.columns(3)
        for i, (campo, regla) in enumerate(contrato["campos"].items()):
            if campo in contrato["obligatorios"] or campo in ("neighbourhood_group_cleansed", "amenities"):
                continue
            destino = columnas[i % 3]
            if regla["tipo"] == "numero":
                valor = destino.number_input(campo, min_value=regla["min"], max_value=regla["max"], value=None)
            elif regla["tipo"] == "fecha":
                f = destino.date_input(campo, value=None)
                valor = f.isoformat() if f else None
            else:
                opciones = regla.get("permitidos")
                valor = destino.selectbox(campo, opciones, index=None) if opciones else destino.text_input(campo) or None
            if valor is not None:
                peticion[campo] = valor
    if st.button("Puntuar anuncio", type="primary"):
        peticion.update({"neighbourhood_cleansed": barrio, "room_type": tipo, "availability_365": disponibles})
        peticion = {k: v for k, v in peticion.items() if v is not None}
        res = serving.predict(peticion).iloc[0]
        if res["estado"] == serving.ESTADO_OK:
            puntuacion = float(res[serving.ANSWER])
            c1, c2 = st.columns(2)
            c1.metric("Puntuación (0 a 1)", f"{puntuacion:.2f}", help="Sirve para ordenar; no es una probabilidad exacta.")
            c2.metric("Umbral de revisión", f"{umbral:.2f}")
            if res["marcado"]:
                st.error("Entra en la lista de revisión: se parece a los anuncios que no muestran licencia.")
            else:
                st.success("No entra en la lista de revisión este mes.")
            st.subheader("Qué empuja la puntuación")
            factores = pd.DataFrame(serving.explain(peticion)).rename(columns={"variable": "Variable", "valor": "Valor en el anuncio", "efecto_puntos": "Efecto (puntos de puntuación)"})
            st.dataframe(factores.astype({"Valor en el anuncio": str}), hide_index=True)
            st.caption("Efecto = cuánto baja o sube la puntuación si esa variable tuviera un valor típico. Con pocos datos aportados, el resto se rellena con valores típicos.")
        elif res["estado"] == serving.ESTADO_FUERA:
            st.warning(f"Fuera del alcance del modelo: {res['detalle']}.")
        else:
            st.error(f"Faltan datos o no son válidos: {res['detalle']}")

with tab_lista:
    st.write("Sube el `listings.csv` o `listings.csv.gz` del nuevo snapshot de Inside Airbnb. Se devuelve la lista ordenada: el primero de la lista es el primero que se revisa.")
    fichero = st.file_uploader("Fichero de anuncios", type=["csv", "gz"])
    if fichero is not None and st.button("Puntuar lista", type="primary"):
        raw = pd.read_csv(fichero, low_memory=False, compression="gzip" if fichero.name.endswith(".gz") else None)
        res = serving.predict(raw)
        info = raw[[c for c in serving.INFO_COLUMNS if c in raw.columns]].reset_index(drop=True)
        salida = pd.concat([res.iloc[:, :1], info, res.drop(columns=[serving.ID_COLUMN], errors="ignore")], axis=1) if serving.ID_COLUMN in res.columns else pd.concat([info, res], axis=1)
        salida["prioridad"] = salida[serving.ANSWER].rank(ascending=False, method="first")
        salida = salida.sort_values("prioridad", na_position="last").reset_index(drop=True)
        n_ok = int((salida["estado"] == serving.ESTADO_OK).sum())
        c1, c2, c3 = st.columns(3)
        c1.metric("Anuncios puntuados", f"{n_ok:,}")
        c2.metric("Marcados para revisión", f"{int(salida['marcado'].sum()):,}")
        c3.metric("Fuera de alcance o no válidos", f"{len(salida) - n_ok:,}")
        st.dataframe(salida.head(200), hide_index=True)
        fig = px.histogram(salida.dropna(subset=[serving.ANSWER]), x=serving.ANSWER, nbins=40,
                           title="Puntuaciones de la lista", labels={serving.ANSWER: "Puntuación (0 a 1)", "count": "Anuncios (nº)"})
        fig.add_vline(x=umbral, line_dash="dash", annotation_text="umbral")
        fig.update_layout(yaxis_title="Anuncios (nº)")
        st.plotly_chart(fig, use_container_width=True)
        st.download_button("Descargar la lista ordenada (CSV)", salida.to_csv(index=False).encode("utf-8"), file_name="lista_revision.csv", mime="text/csv")
