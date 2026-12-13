# Project brief: priorización de inspecciones de alquiler turístico en Madrid (Inside Airbnb)

**Autor:** Gonzalo Velez · **Entrega:** Parte 1 AB 

## 1. Dataset

Trabajo con los datos públicos de Inside Airbnb para la ciudad de Madrid (Inside Airbnb, 2026): los anuncios de alquiler turístico (listings), su calendario de disponibilidad (calendar) y las reseñas (reviews). La tabla principal tiene una fila por anuncio. La variable objetivo candidata es el precio por noche (regresión) o si el anuncio muestra licencia (clasificación). Como segunda fuente a unir, la Encuesta de Ocupación Hotelera del INE (INE, 2026), que da la ocupación hotelera mensual por provincia.

**Resumen**: Ayudar al ayuntamiento a decidir qué barrios y qué tipo de anuncios inspeccionar primero cada mes, con pocos inspectores.

La variable objetivo para el modelo es si un anuncio muestra licencia o no. La alternativa es el precio por noche.
### Ficha del dataset

| Campo                          | Respuesta                                                                                                                                                                                                                                                                                                                                                                                                        |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nombre                         | Inside Airbnb – Madrid, Spain (`listings.csv.gz`, `calendar.csv.gz`, `reviews.csv.gz`, `neighbourhoods.csv`)                                                                                                                                                                                                                                                                                                     |
| Publicador y URL               | Inside Airbnb, insideairbnb.com/get-the-data.html                                                                                                                                                                                                                                                                                                                                                                |
| Licencia                       | Creative Commons Attribution 4.0 International (CC BY 4.0), creativecommons.org/licenses/by/4.0/. Condiciones adicionales en insideairbnb.com/data-policies/                                                                                                                                                                                                                                                     |
| Fecha de descarga y versión    | Descargado el 18/10/2026. Snapshot de Inside Airbnb del 17/09/2026                                                                                                                                                                                                                                                                                                                                               |
| Grano                          | listings: una fila por anuncio. calendar: un anuncio por día. reviews: una reseña                                                                                                                                                                                                                                                                                                                                |
| Periodo cubierto               | reviews: del 06/07/2010 al 20/09/2026. calendar: del 19/09/2026 al 21/09/2027. listings: foto de septiembre de 2026                                                                                                                                                                                                                                                                                              |
| Tamaño                         | listings 23.109 filas × 90 columnas (11,8 MB comprimido). reviews 1.524.765 × 6 (174,1 MB). calendar 8.438.629 × 5 (20,4 MB)                                                                                                                                                                                                                                                                                     |
| Columnas clave                 | Fechas: `date` (calendar, reviews), `last_review`. Dimensiones: `neighbourhood_cleansed`, `room_type`, `host_is_superhost`, tramo de `calculated_host_listings_count`. Medidas: `price`, `number_of_reviews_ltm`, `availability_365`, `review_scores_rating`. Objetivo: `price` o licencia presente/ausente                                                                                                      |
| Problemas de calidad ya vistos | `price` llega como texto. Hay 13 columnas vacías al 100% en este snapshot (entre ellas `instant_bookable`, `bathrooms`, `host_since`), `host_about` falta en el 47,5% y `license` está vacía en el 47,2%. Sin duplicados por `id` ni filas duplicadas en reviews. El 27% de los anuncios tiene 0 o 1 días disponibles y entre el 87% y el 94% de ellos no muestra licencia (probable bloqueo por el registro obligatorio, hipótesis), así que el análisis usa los 15.924 anuncios con 30 o más días disponibles. 4.324 anuncios sin precio válido se mantienen |
| Otras fuentes                  | INE EOH (ocupación hotelera mensual) y un calendario de festivos y eventos                                                                                                                                                                                                                                                                                                                                       |

## 2. Problema de negocio

### 2.1 Organización, departamento y stakeholder

- **Organización:** un ayuntamiento de una gran ciudad (caso Madrid), que regula las viviendas de uso turístico.
- **Departamento:** el equipo de inspección de viviendas de uso turístico, que decide cada mes a qué zonas y anuncios envía inspectores.
- **Stakeholder:** la persona responsable de inspección. Abre el panel una vez al mes y puede reordenar rutas y priorizar barrios; no puede cambiar la normativa.
- **Encaje y afectados:** el ayuntamiento quiere ordenar el mercado de vivienda turística con recursos limitados. También afecta a los anfitriones inspeccionados, a los vecinos de los barrios con más anuncios y a los turistas.

### 2.2 Decisión

*Con esto, el responsable decidirá en qué barrios y a qué tipo de anuncios dar prioridad de inspección cada mes.*

**Restricciones:** pocos inspectores; el dato no trae la dirección exacta (Inside Airbnb la desplaza por privacidad); un anuncio sin licencia visible es un indicio, no una infracción probada.

**Alternativa sin proyecto de datos:** inspeccionar solo por denuncias de vecinos. Llega tarde y no cubre toda la ciudad. Los datos dan una primera priorización barata, pero no sustituyen a la inspección.

### 2.3 Hipótesis

Resultados con el snapshot del 17/09/2026 y 15.924 anuncios con 30 o más días disponibles.

| | |
|---|---|
| **H1** | Los anuncios sin licencia se concentran en unos pocos barrios céntricos. |
| Métrica | Porcentaje de anuncios con `license` vacía por barrio. |
| Dirección esperada | Más alto en los barrios centrales con más anuncios. |
| Cómo se testea | Barras por barrio y cuota de los 5 barrios con más anuncios. |
| Resultado | **No se confirma.** Los 5 barrios con más anuncios suman el 38% de los anuncios y el 33% de los que no tienen licencia visible. Entre los 15 barrios con 100 o más anuncios, las tasas van del 35% al 57% y las más altas están en barrios pequeños (Comillas 56,8%, Gaztambide 42,9%, Numancia 41,7%). |
| Si es cierta → | Se concentra la inspección en esos barrios. |
| Si es falsa → | **Es lo que ocurre:** el problema es de toda la ciudad y hay que añadir otros criterios (H2 y H3). |
| **H2** | Los anfitriones con varios anuncios tienen más anuncios sin licencia. |
| Métrica | Porcentaje sin licencia por tramo de `calculated_host_listings_count`. |
| Dirección esperada | Más alto en anfitriones con más anuncios. |
| Cómo se testea | Tabla por tramo y chi-cuadrado (1 anuncio frente a 2 o más), que indica si la diferencia es real o casual. |
| Resultado | **Se invierte.** 40,2% sin licencia con 1 anuncio, 34,0% con 2 a 5 y 26,9% con 6 o más (p = 6e-39). Ser multi-host se asocia a más licencia, no a menos; el signo depende de la población analizada (con otra población el efecto era débil y en sentido contrario). |
| Si es cierta → | Se inspecciona por anfitrión. |
| Si es falsa → | Se inspecciona por zona o tipo de anuncio. |
| **H3** | Las casas enteras con muchas reseñas recientes se comportan como oferta comercial. |
| Métrica | Mediana de reseñas en 12 meses y disponibilidad media por `room_type`. |
| Dirección esperada | Más reseñas y más disponibilidad en casas enteras. |
| Cómo se testea | Tabla por tipo y diagrama de dispersión. |
| Resultado | **Parcial.** Mediana de 8 reseñas en 12 meses frente a 3 según el tipo de alojamiento, pero la disponibilidad media casi no cambia (231 frente a 229 días). La señal útil son las reseñas, no la disponibilidad. |
| Si es cierta → | Las reseñas recientes entran como criterio de prioridad. |
| Si es falsa → | Se descarta. |

**Prioridad por valor:** H1 y H2 primero, porque deciden dónde y a quién se inspecciona; H3 después, porque solo afina el orden. Como ni la zona ni el tipo de anfitrión bastan por separado, la puntuación combinará varias señales.

### 2.4 KPIs

| KPI | Definición | Grano / dimensión | Objetivo |
|---|---|---|---|
| % anuncios sin licencia visible | Anuncios con `license` vacía ÷ total (H1, H2) | Barrio, tipo de alojamiento | A fijar con el stakeholder |
| Anuncios activos | Anuncios con al menos 1 reseña en 12 meses | Barrio | Sin objetivo (contexto) |
| % multi-host | Anuncios de anfitriones con 2 o más anuncios ÷ total (H2) | Barrio | Seguimiento de tendencia |
| Precio mediano por noche | Mediana de `price` | Barrio, tipo | Sin objetivo (contexto) |
| Disponibilidad media anual | Media de `availability_365` (H3) | Barrio, tipo | Seguimiento de tendencia |

**Conflicto entre KPIs:** priorizar los barrios con más anuncios cubre más volumen, pero los barrios pequeños tienen tasas de falta de licencia más altas. Prefiero priorizar por tasa y volumen combinados antes que por una sola.

## 3. Solución

### 3.1 Tipo

**Motor analítico** como solución principal, con un **dashboard de gestión** que muestra su salida.

- **Entradas:** anuncios con sus atributos (barrio, tipo, anfitrión, reseñas, disponibilidad, licencia) y calendario de eventos.
- **Lógica:** puntuación de prioridad por anuncio y barrio con reglas basadas en H1 a H3 y, en el bloque 3, un modelo de clasificación.
- **Salidas:** lista mensual ordenada de barrios y anuncios a inspeccionar, y resumen de KPIs.

### 3.2 Arquitectura

```mermaid
flowchart LR
    A[Fuente<br/>Inside Airbnb CSV + INE EOH] --> B[Ingesta<br/>cuaderno Colab, pandas]
    B --> C[Limpieza y calidad<br/>tipos, nulos, duplicados, price]
    C --> D[Modelo de datos<br/>fact listings/reviews + dimensiones, parquet]
    D --> E[Motor analítico<br/>KPIs, reglas, modelo]
    E --> F[Dashboard<br/>Power BI o plotly/Streamlit]
    F --> G((Responsable de inspección<br/>decisión mensual))
```

| Capa | Qué hace | Herramienta | Refresco |
|---|---|---|---|
| Fuente | Publica los ficheros de Madrid | Inside Airbnb, INE | Según publiquen |
| Ingesta | Detecta el último snapshot y lo descarga | Python, Google Colab | Manual en cada publicación |
| Limpieza y calidad | Convierte `price`, marca licencia vacía, filtra extremos | pandas | Tras cada ingesta |
| Modelo de datos | Tabla de anuncios limpia y KPIs por barrio | Parquet | Tras cada ingesta |
| Motor analítico | Calcula KPIs y puntuación | pandas, scikit-learn (bloque 3) | Mensual |
| Dashboard | Muestra KPIs y la lista mensual | Power BI o Streamlit | Mensual |

**Refresco y responsable:** yo mismo, tras cada publicación. **Cambios de formato:** el cuaderno valida las columnas y falla con un mensaje claro si cambian. **Dónde vive todo:** código y datos limpios en mi repositorio, carpeta `project/`.

**Riesgos principales:**

1. Inside Airbnb deja de publicar o cambia columnas; ya hay 13 vacías en este snapshot.
2. El cruce con INE solo es posible por provincia y mes, no por barrio.
3. Los anuncios incluyen datos de anfitriones; solo uso agregados y no publico identificadores.

## 4. Limitaciones y ética

Los datos son la foto de un anuncio público: no hay reservas reales, la ocupación solo se puede estimar y el precio es el pedido, no el cobrado. Solo cubre Airbnb. Se excluyen los anuncios con menos de 30 días disponibles (el 31% del total), que están casi todos sin licencia, para evitar una fuga de información; el resultado describe solo los anuncios reservables. Además, la etiqueta (licencia vacía) ya es visible en los datos, así que el modelo ayuda a perfilar y ordenar, no a descubrir incumplimientos nuevos. La columna `license` contiene texto libre (por ejemplo, un número de registro nacional), así que un valor no vacío no prueba que la licencia sea válida. Por todo ello el análisis sirve para priorizar inspecciones, no para probar ilegalidad. Señala patrones por barrio y tipo de anuncio, no personas, y no debe usarse para sancionar sin comprobar. Fuente de todas las cifras: mi descarga del 18/10/2026 de Inside Airbnb, procesada en un cuaderno de Google Colab.

## 5. Fuentes

Creative Commons (n.d.) *Attribution 4.0 International (CC BY 4.0)*. Available at: https://creativecommons.org/licenses/by/4.0/ (Abierto: 18 October 2026).

Inside Airbnb (2026) *Get the Data: Madrid, Spain*. Available at: http://insideairbnb.com/get-the-data.html (Abierto: 18 October 2026).

Instituto Nacional de Estadística (INE) (2026) *Encuesta de Ocupación Hotelera: descripción de los datos*. Available at: https://www.ine.es/dynt3/metadatos/RespuestaDatos.htm?oper=238 (Abierto: 18 October 2026).
