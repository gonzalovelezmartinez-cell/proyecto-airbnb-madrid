# proyecto-airbnb-madrid

## POSIBLES MEJORAS:

Mejoras prioritarias

Aclarar el objetivo. sin_licencia significa que el campo license está vacío, no que el anuncio sea ilegal. Conviene validar los formatos reales de las licencias con el registro oficial de Madrid o una fuente autorizada antes de hablar de cumplimiento normativo.

Documentar el sesgo de selección. La exclusión de anuncios con menos de 30 días disponibles elimina el 31% de los anuncios y probablemente elimina la mayoría de los casos sin licencia. Conviene informar por separado los resultados de la población completa y de los anuncios con al menos 30 días disponibles para evitar sobregeneralizaciones sobre el mercado madrileño.

Calcular la incertidumbre por grupos correlacionados. Las pruebas chi-cuadrado y los intervalos bootstrap actuales consideran los anuncios independientes, aunque varios anuncios pueden pertenecer al mismo anfitrión. Conviene realizar pruebas y remuestreo agrupados por host_id, además de informar intervalos de confianza para las tasas por barrio y las diferencias entre grupos.

Centralizar la validación temporal. Un snapshot futuro debería utilizarse como conjunto de prueba temporal genuino. También conviene repetir las particiones por anfitrión para comprobar que el rendimiento no depende de una única partición del 20%.

Separar la clasificación de la probabilidad. Para operaciones, conviene evaluar directamente el 5% de anuncios mejor puntuados cada mes. El umbral fijo de 0,743 seleccionó inesperadamente el 10,4% del conjunto de prueba. Conviene informar ambos casos y añadir un procedimiento de recalibración o selección del umbral.

Reforzar la evaluación del umbral y la equidad. El nivel de capacidad de inspección debe tratarse como una decisión del stakeholder. Conviene comparar el coste de los falsos positivos con el coste de omitir anuncios, utilizar intervalos bootstrap por subgrupos y evitar resultados poco fiables en grupos con muestras pequeñas.

Reducir los riesgos de las variables. Conviene revisar estimated_occupancy_l365d, disponibilidad y variables de reseñas para detectar posibles fugas de información posteriores a la publicación o derivadas de la regulación. Además, barrio_n_anuncios debería calcularse exclusivamente con datos de entrenamiento o datos históricos para evitar usar información del conjunto de prueba.

A NIVEL TECNICO; y para el deployment:

Mejorar la reproducibilidad. Conviene fijar el entorno de Python, registrar el SHA o checksum del snapshot, validar el esquema de las fuentes, crear un pipeline ejecutable en lugar de depender únicamente de los notebooks y añadir pruebas automáticas de calidad de datos y de compatibilidad del modelo.
