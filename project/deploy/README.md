# Deployment of the tourist-rental review-priority model (Madrid)

**Autor:** Gonzalo Velez · **Entrega 3, parte B** · Modelo y evaluación: [`project-evaluation.ipynb`](../project-evaluation.ipynb) · Dataset: Inside Airbnb, Madrid, snapshot del 17/09/2026

## 0. Summary

- **Quién y cómo:** la persona responsable de inspección, con un lote mensual que escribe la lista ordenada de anuncios a revisar; la app y la API son para consultas puntuales.
- **Cuándo:** una vez al mes, con cada snapshot nuevo de Inside Airbnb.
- **Cuánto cuesta:** unos 0,50 € al mes en Google Cloud Run (0 € dentro del nivel gratuito) frente a unos 31 € en AWS Fargate; el mantenimiento humano se estima en 160 € al mes.
- **Límite principal:** la puntuación ordena bien, pero la precisión del 5 % de arriba es incierta (0,60 en la prueba, intervalo del 95 % de 0,41 a 0,97, frente a 0,92 en validación) y el modelo falla en casas enteras y anuncios recientes.

## 1. Who uses it, when, and through which route

| Pregunta | Respuesta |
|---|---|
| ¿Quién usa la predicción? | La persona responsable de inspección (brief §2.1). Abre el panel una vez al mes y reordena rutas; no cambia la normativa. |
| ¿Cuándo la necesita? | Cada mes, cuando hay un snapshot nuevo, para decidir qué anuncios entran en la ronda de inspección. |
| ¿Qué ruta encaja? | **Lote mensual**: una ejecución escribe la lista completa y queda un fichero que se puede auditar. |
| ¿Alguien necesita respuestas entre ejecuciones? | Sí: ver por qué un anuncio concreto está en la lista (**app**) y, si otro sistema del ayuntamiento lo pide, consultarlo por **API**. |
| ¿Qué sabe quien pregunta? | Los campos de un anuncio tal como los publica Inside Airbnb (sección 2). |
| ¿Qué hay que consultar aparte? | El número de anuncios del barrio y el distrito de cada barrio: `lookup.parquet`, que se refresca con cada snapshot. |
| ¿Cuál es la respuesta, en sus palabras? | «Revisar» o «No este mes», con una puntuación de 0 a 1 que ordena los anuncios y las variables que más pesan. Es un indicio, no una infracción probada. |
| ¿Qué se rechaza? | Barrios desconocidos, valores fuera de rango, campos que no están en el contrato y anuncios con menos de 30 días disponibles al año. |

La decisión es mensual, así que la ruta principal es el lote: es la más barata y la más fácil de auditar. La API y la app existen para consultas puntuales; ninguna de las dos es necesaria para que el responsable tome su decisión mensual.

## 2. The serving contract

Solo tres campos son obligatorios: `neighbourhood_cleansed`, `room_type` y `availability_365`. El resto es opcional y, si falta, se imputa igual que en el entrenamiento; cuantos más se den, más fiable es la puntuación. Los nombres son los de las columnas de `listings.csv` de Inside Airbnb, de modo que el fichero mensual sirve tal cual como entrada del lote. El contrato completo (campos, rangos, valores admitidos, umbral, versiones) está en [`model_card.json`](model_card.json), que escribe el notebook.

| Entrada del modelo | Origen al predecir | Por qué se conoce en ese momento |
|---|---|---|
| `price` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `price_per_person` | Calculada | Se calcula con price ÷ accommodates, campos del propio anuncio. |
| `accommodates` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `bedrooms` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `beds` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `minimum_nights` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `n_amenities` | Calculada | Se calcula con número de elementos de amenities, campos del propio anuncio. |
| `availability_30` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `availability_365` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `estimated_occupancy_l365d` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `number_of_reviews` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `number_of_reviews_ltm` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `number_of_reviews_l30d` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `reviews_per_month` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `review_scores_rating` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `review_scores_location` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `review_scores_value` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `dias_desde_ultima_resena` | Calculada | Se calcula con last_scraped − last_review, campos del propio anuncio. |
| `antiguedad_dias` | Calculada | Se calcula con last_scraped − first_review, campos del propio anuncio. |
| `calculated_host_listings_count` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `calculated_host_listings_count_entire_homes` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `calculated_host_listings_count_private_rooms` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `hosts_time_as_host_years` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `barrio_n_anuncios` | Consulta (lookup) | Depende de todo el snapshot, no de un anuncio: `lookup.parquet`. |
| `room_type` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `property_type` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `neighbourhood_group_cleansed` | Consulta (lookup) | El distrito depende del barrio: se obtiene de `lookup.parquet`. |
| `neighbourhood_cleansed` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `host_is_superhost` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `host_identity_verified` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |
| `host_has_profile_pic` | Quien pregunta | Campo publicado en el anuncio en la fecha de captura. |

**Fuga en el momento de servir.** `availability_365` ya fue la fuga de la entrega 2: los anuncios con 0 o 1 días disponibles son casi todos anuncios sin licencia. Por eso forma parte del contrato como **alcance**: con menos de 30 días el servicio responde «fuera de alcance» y no puntúa. Ninguna variable usa información posterior a la fecha de captura, y `license` y los datos personales del anfitrión no entran en el modelo.

Petición y respuesta de `POST /predict`:

```json
{"neighbourhood_cleansed": "Embajadores", "room_type": "Private room", "availability_365": 210, "price": "$85.00", "accommodates": 2,
 "number_of_reviews_ltm": 12, "first_review": "2023-04-02", "last_review": "2026-08-30", "last_scraped": "2026-09-17"}
```

```json
{"estado": "ok", "puntuacion": 0.329, "marcado": false, "umbral": 0.743, "detalle": "",
 "lectura": "Un valor alto es un indicio para revisar el anuncio, no una infracción probada."}
```

## 3. Files and how to run them

| Archivo | Para qué sirve |
|---|---|
| `serving.py` | El contrato, la función `predict()` que llaman las tres rutas y el trabajo por lotes. |
| `api.py` | API REST con FastAPI. La clave llega en `X-API-Key`; se compara con la variable de entorno `PROJECT_API_KEY`. |
| `app.py` | App de Streamlit: un anuncio con sus factores, o la lista mensual con descarga. |
| `proof.py` | Genera la prueba de la sección 4. |
| `model_card.json`, `lookup.parquet` | Los escribe el notebook (§6): umbral, contrato, versiones y anuncios por barrio. |
| `sample_requests.csv`, `sample_expected.csv` | Diecisiete peticiones de ejemplo y las puntuaciones que dio el notebook. |
| `../model.joblib` | El modelo; vive en `project/` y no se copia. |

Desde esta carpeta (`project/deploy/`), con el entorno del curso y `pip install -r requirements.txt` para leer el parquet:

```bash
# 1. Lote mensual: puntúa el snapshot completo y refresca la tabla de barrios
python serving.py ../data/listings.csv.gz ../salida/lista_2026-09.csv --refresh-lookup
python serving.py sample_requests.csv answers.csv          # el mismo comando con las peticiones de ejemplo

# 2. API (la clave no está en el repositorio; en PowerShell: $env:PROJECT_API_KEY="...")
export PROJECT_API_KEY="pon-aqui-una-clave-larga"
uvicorn api:app --reload
curl -s -H "X-API-Key: $PROJECT_API_KEY" -H "Content-Type: application/json" -d @peticion.json "http://127.0.0.1:8000/predict?explicar=true"

# 3. App
streamlit run app.py

# 4. Comprobación completa (genera proof_output.txt)
python proof.py
```

## 4. Proof that it works

`python deploy/proof.py` compara el lote y la API con las puntuaciones que el notebook guardó para las mismas peticiones, y prueba peticiones erróneas.

1. Trabajo por lotes frente al notebook
   17 peticiones · mismo estado y mismo marcado que el notebook · diferencia máxima de puntuación: 1.11e-16 · OK

2. API frente al notebook (POST /predict con clave)
   17 de 17 respuestas esperadas · diferencia máxima de puntuación: 1.11e-16

3. Peticiones erróneas y cómo las rechaza la API

| Petición | Código | Respuesta de la API |
|---|---|---|
| sin clave de API | 401 | Clave de API ausente o no válida (cabecera X-API-Key). |
| clave de API incorrecta | 401 | Clave de API ausente o no válida (cabecera X-API-Key). |
| barrio que no existe | 422 | datos no válidos: neighbourhood_cleansed: barrio desconocido (no está en la tabla de consulta) |
| días disponibles fuera de rango (400) | 422 | datos no válidos: availability_365: fuera de rango (0 a 365) |
| campo que no existe en el contrato | 422 | nombre_del_anfitrion: Extra inputs are not permitted |
| texto en un campo numérico | 422 | accommodates: Input should be a valid number, unable to parse string as a number |
| anuncio fuera de alcance (3 días disponibles) | 422 | fuera de alcance: menos de 30 días disponibles al año: el modelo no se ha entrenado con estos anuncios |
| falta un campo obligatorio | 422 | room_type: Field required |

![Captura de la app con un anuncio de Embajadores, habitación privada y 210 días disponibles](app.png)

La captura muestra una petición real: el anuncio no entra en la lista (puntuación 0,31 frente a un umbral de 0,74) y la tabla indica qué variables empujan la puntuación.

## 5. Security and data protection

| Riesgo | Qué hacen el código y la plataforma |
|---|---|
| Acceso no autorizado a la API | Clave en cabecera, comparada en tiempo constante, leída de la variable de entorno `PROJECT_API_KEY`. Sin clave configurada el servicio responde 503 y no puntúa. En la nube, la clave va en el gestor de secretos de la plataforma. |
| Datos malformados o inventados | Esquema generado con el contrato, `extra="forbid"`, rangos y valores admitidos: error 422 con mensaje legible (sección 4). |
| Modelo manipulado (un `.joblib` es un pickle y puede ejecutar código) | `serving.py` calcula la huella SHA-256 de `model.joblib` y no lo carga si no coincide con `model_card.json`. |
| Versiones distintas de las librerías | La tarjeta guarda las versiones y `serving.py` avisa si no coinciden. |
| Abuso o coste desmedido | Límites de la plataforma: instancias máximas bajas, un lote por petición de hasta 1.000 anuncios. |
| Fugas por registros | No se registra el cuerpo de las peticiones; el registro de acceso solo guarda ruta y código. |
| Secretos en el repositorio | Ninguno: la clave se pasa por entorno y `proof.py` usa una clave temporal que solo existe durante su ejecución. |

**Datos personales.** `listings` incluye `host_id`, `host_name` y `host_url`: datos personales de los anfitriones. Ni el modelo ni el contrato los usan, la API rechaza cualquier campo que no esté en el contrato y el lote solo escribe identificador del anuncio, barrio, tipo, estado y puntuación. Como el identificador del anuncio permite llegar al anfitrión, la lista se trata como dato personal: acceso limitado al equipo de inspección y sin conservarla más de lo necesario.

**Normativa y ubicación de los datos.** Se aplica el Reglamento (UE) 2016/679 (RGPD) y, en España, la Ley Orgánica 3/2018; el tratamiento tendría como base el ejercicio de una función pública (art. 6.1.e), algo que debería confirmar el delegado de protección de datos. El servicio apoya una decisión humana y no sanciona, lo que lo aleja del artículo 22 del RGPD; si encaja en el Reglamento (UE) 2024/1689 de inteligencia artificial es una pregunta que también debería responder esa persona. Datos y servicio deben quedarse en una región de la UE, como Madrid (`europe-southwest1`).

**A quién afectan los errores.** Según la parte A (§3 y §5), el modelo detecta el 25 % de las habitaciones privadas sin licencia, pero solo el 5 % de las casas enteras, y por distritos desde el 7 % en Centro (10 % en Salamanca) hasta el 42 % en Villaverde. Quedan sin marcar sobre todo las casas enteras de anfitriones con muchos anuncios, justo el perfil más comercial. Un falso positivo típico es una habitación privada sin actividad que sí tiene licencia visible: por eso la lista orienta visitas y nunca debe usarse como sanción.

## 6. Cloud and cost

Supuestos de uso (los mismos para ambos proveedores): el lote se ejecuta **una vez al mes**, 2 vCPU, 4 GiB y 120 s; la API recibe **1.000 peticiones al mes** de 0,5 s con 1 vCPU y 2 GiB, y el 20 % arranca en frío (5 s); la app tiene **40 sesiones de 10 minutos al mes** (24.000 s) con 1 vCPU y 2 GiB. Tarifas en dólares de las páginas de precios de cada proveedor, convertidas a euros con un tipo supuesto de 0,86 € por dólar (a actualizar el día de la estimación). El cálculo está hecho a mano con esas tarifas; no se ha usado la calculadora de cada proveedor.

| Ruta | Proveedor y servicio | Supuestos | € al mes |
|---|---|---|---|
| Lote | Google Cloud Run, job (Madrid, `europe-southwest1`) | 1 ejecución/mes · 2 vCPU · 4 GiB · 120 s: 240 vCPU-s × 0,000018 + 480 GiB-s × 0,000002 | 0,004 |
| API | Google Cloud Run, servicio por solicitud | 1.000 peticiones/mes · 0,5 s · 1 vCPU · 2 GiB · 20 % en frío (5 s): 1.500 vCPU-s × 0,000024 + 3.000 GiB-s × 0,0000025 + 0,40 USD por millón | 0,038 |
| App | Google Cloud Run, servicio con escala a cero | 40 sesiones × 10 min = 24.000 s · 1 vCPU · 2 GiB: 24.000 vCPU-s × 0,000018 + 48.000 GiB-s × 0,000002 | 0,454 |
| **Total Cloud Run** | | A tarifa completa; **0 €** dentro del nivel gratuito | **0,50** |
| Lote | AWS Fargate, tarea | Mismos supuestos: 240 vCPU-s × 0,000011244 + 480 GB-s × 0,000001235 | 0,002 |
| API | AWS Lambda con imagen de contenedor | 3.000 GB-s × 0,0000166667 + 0,20 USD por millón de solicitudes | 0,043 |
| App | AWS Fargate, servicio siempre encendido | 730 h · 1 vCPU · 2 GB: 730 × (0,04048 + 2 × 0,004445) | 31,0 |
| **Total AWS** | | Precios de la región de EE. UU. Este (la de España no se verificó) | **31,0** |

Elección: **Google Cloud Run** para las tres rutas, en Madrid. El precio unitario es parecido; la diferencia es que Cloud Run escala a cero y Fargate cobra todo el mes un servicio que se usa unas horas. Se descartó Streamlit Community Cloud por no permitir elegir la región ni controlar el acceso. AWS queda como alternativa; los precios de su región de España no se verificaron.

**Coste frente al valor de la decisión.** Con los supuestos de la parte A (90 € por inspección), el modelo mejora el balance unos 76.000 € al mes frente a la regla de hoy (35.000 € con el límite bajo del intervalo). Frente a eso, la nube (0,50 €) y el mantenimiento (160 €) apenas cuentan: lo que decide es la precisión del modelo.

## 7. The architecture, updated

```mermaid
flowchart LR
    A[Inside Airbnb<br/>listings.csv.gz] --> B[Ingesta y limpieza<br/>project-model.ipynb]
    B --> C[Selección y evaluación<br/>project-evaluation.ipynb]
    C --> D[(model.joblib<br/>model_card.json<br/>lookup.parquet)]
    D --> E{{serving.predict}}
    E --> F[Lote mensual<br/>serving.py batch]
    E --> G[App Streamlit<br/>app.py]
    E --> H[API REST<br/>api.py]
    F --> J((Responsable de inspección))
    G --> J
    H -.-> K[Otros sistemas<br/>del ayuntamiento]
    L[Cloud Run en Madrid<br/>job + 2 servicios] -.- E
    M[Panel Power BI] -.-> J
    N[INE EOH] -.-> B
    classDef real fill:#d8f0d8,stroke:#2d7a2d,color:#111
    classDef plan fill:#fff3cd,stroke:#b8860b,stroke-dasharray: 4 3,color:#111
    class A,B,C,D,E,F,G,H,J real
    class K,L,M,N plan
```

Verde: existe y está en este repositorio. Amarillo con trazo discontinuo: previsto y sin hacer (despliegue en la nube, panel, cruce con la ocupación hotelera del INE y la integración con otros sistemas).

## 8. Limits and what the stakeholder should know

- **Precisión incierta.** En la prueba, la Precision@5 % es 0,60 (intervalo del 95 % de 0,41 a 0,97); la validación daba 0,92. Hay que contar con un acierto de entre el 40 % y el 90 %.
- **Revisar por orden, no por umbral.** El umbral 0,743 marcó el 10,4 % de los anuncios de la prueba y no el 5 %: la lista mensual se ordena por puntuación y se revisa el 5 % de arriba. La puntuación ordena, pero no es una probabilidad.
- **Fuera de alcance.** Con menos de 30 días disponibles al año no se puntúa. Barrios que no están en `lookup.parquet` se rechazan hasta refrescar la tabla con un snapshot nuevo.
- **Quién queda mal servido.** Casas enteras y anuncios recientes (el modelo los toma por «ya registrados»), y los anuncios de anfitriones con muchos anuncios.
- **Dependencias externas.** `estimated_occupancy_l365d` la estima Inside Airbnb; si cambia su método, cambia el modelo. Si las versiones de las librerías difieren de las del entrenamiento, el servicio avisa.

**Si el servicio cae.** La decisión es mensual: la lista del mes anterior sigue valiendo y el lote se puede repetir en cualquier ordenador. La caída de la API o la app no bloquea la decisión.

**Para la lección 11:** vigilar la Precision@5 % frente a las inspecciones reales, los marcados por distrito y tipo, la proporción de anuncios fuera de alcance o de barrios desconocidos, y los avisos de versiones.

## 9. References

Amazon Web Services. (n.d.-a). *AWS Fargate pricing*. https://aws.amazon.com/fargate/pricing/

Amazon Web Services. (n.d.-b). *AWS Lambda pricing*. https://aws.amazon.com/lambda/pricing/

European Parliament & Council of the European Union. (2016). Regulation (EU) 2016/679 of 27 April 2016 on the protection of natural persons with regard to the processing of personal data (General Data Protection Regulation). *Official Journal of the European Union, L 119*, 1–88. https://eur-lex.europa.eu/eli/reg/2016/679/oj

European Parliament & Council of the European Union. (2024). Regulation (EU) 2024/1689 of 13 June 2024 laying down harmonised rules on artificial intelligence (Artificial Intelligence Act). *Official Journal of the European Union, L, 2024/1689*. https://eur-lex.europa.eu/eli/reg/2024/1689/oj

Google Cloud. (n.d.). *Cloud Run pricing*. https://cloud.google.com/run/pricing

Inside Airbnb. (2026). *Get the data: Madrid, Spain* [Data set]. http://insideairbnb.com/get-the-data.html

Ley Orgánica 3/2018, de 5 de diciembre, de Protección de Datos Personales y garantía de los derechos digitales. *Boletín Oficial del Estado*, 294, de 6 de diciembre de 2018. https://www.boe.es/eli/es/lo/2018/12/05/3
