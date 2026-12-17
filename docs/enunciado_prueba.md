# Prueba técnica de práctica: Junior Data Analyst – Latin America (práctica)

> **Importante:** esta prueba la armamos nosotros para practicar. no es la prueba real de ninguna organización: el formato es una inferencia a partir de una vacante típica (control de calidad de encuestas, backchecks, KPIs de prácticas agrícolas, dashboards en Looker y Google Sheets, Excel, estadística básica, Python o R y herramientas de IA). Todos los datos son **sintéticos**: productores, coordenadas, precios y tasas de cambio son inventados para el ejercicio.

**Tiempo sugerido:** 2 horas y 30 minutos, como una prueba para la casa.
**Herramientas que debes usar todas:** Excel o Google Sheets, Python (pandas) o R, Looker Studio y una herramienta de IA usada con criterio.

## Contexto

Eres analista de datos de una organización que verifica prácticas sostenibles en fincas cafeteras pequeñas. Entre el 1 de octubre y el 30 de noviembre de 2026, el equipo de campo hizo encuestas presenciales de cerca de una hora a productores seleccionados al azar en seis regiones: Nariño, Huila y Cauca (Colombia), Copán (Honduras), Huehuetenango (Guatemala) y Cajamarca (Perú).

Antes de mostrar resultados al equipo del programa, tienes que revisar la calidad de los datos, calcular los indicadores por región y presentar un tablero con conclusiones.

## Archivos

Carpeta `datos/`:

- `base_encuestas_cafe.xlsx` con 5 hojas: `encuestas` (408 filas), `muestra` (productores sorteados por región), `limites_gps` (caja de coordenadas válida por región), `tasas_cambio` y `diccionario`.
- Las mismas tablas en CSV: `base_encuestas_cafe.csv`, `muestra.csv`, `limites_gps.csv`, `tasas_cambio.csv`.

No abras la carpeta `solucion/` hasta terminar.

## Protocolo de campo (reglas que debes hacer cumplir)

1. Cada encuesta tiene un `survey_id` único.
2. Solo se entrevista a productores que están en la hoja `muestra` **de su misma región**. Un productor fuera de la muestra es un error de aleatorización.
3. Sin consentimiento (`consentimiento = No`) la encuesta no se puede usar.
4. Las encuestas que el supervisor marcó como `Rechazada` no entran en los indicadores.
5. El trabajo de campo fue del 1 de octubre al 30 de noviembre de 2026.
6. Una entrevista completa dura entre 45 y 90 minutos. Menos de 30 minutos se considera no confiable.
7. La producción es café pergamino seco. Debe quedar en kg: 1 carga = 125 kg y 1 arroba = 12,5 kg.
8. El precio se pide por kg en moneda local. Para comparar regiones, conviértelo a USD con la hoja `tasas_cambio`.
9. Las coordenadas GPS deben caer dentro de la caja de su región (hoja `limites_gps`).
10. Un rendimiento por encima de 4.000 kg de pergamino por hectárea no es creíble para un pequeño productor.

## Parte A. Control de calidad en Excel o Google Sheets (60 min)

Trabaja sobre una copia de la hoja `encuestas`.

1. Crea columnas de chequeo con fórmulas: duración en minutos, `survey_id` repetido, productor dentro de la muestra, fecha dentro de la ventana, GPS dentro de la región, área de café mayor que el área de la finca, producción en kg y rendimiento (kg/ha).
2. Estandariza lo que se pueda corregir: nombres de región, respuestas Sí/No escritas de distintas formas, números con coma decimal, unidades de producción y precios que parecen registrados por carga.
3. Usa **formato condicional** para resaltar las celdas con problemas.
4. Agrega dos columnas finales: `decision` (Excluida, Válida con observaciones o Válida) y `motivo`.
5. Haz una **tabla dinámica por encuestador** con número de encuestas, duración promedio, desviación estándar de la duración y % que usa fertilizante. Busca si algún encuestador tiene un patrón sospechoso y explica qué harías (por ejemplo, un backcheck).
6. Escribe una tabla corta de reglas: regla, por qué importa y qué hiciste con las filas que la incumplen (excluir, corregir, anular el valor o marcar para revisión).

## Parte B. Python o R (45 min)

Escribe un script o notebook que:

1. Lea los CSV y aplique las mismas reglas de la Parte A de forma reproducible.
2. Genere `base_limpia.csv` (sin filas excluidas) y `filas_marcadas.csv` (todas las filas con sus marcas y la decisión).
3. Calcule por región, solo con encuestas no excluidas:
   - encuestas recibidas, válidas y % válidas
   - % que usa fertilizante y % que usa pesticidas
   - área de café promedio (ha)
   - rendimiento mediano (kg de pergamino por ha)
   - precio promedio en USD por kg
   - % de hogares con alerta de riesgo de trabajo infantil (algún menor trabajó en la cosecha o algún menor no asiste a la escuela)
   - árboles de sombra por hectárea (mediana)
4. Haga al menos 3 gráficos en PNG con título, ejes con nombre y unidades.

Compara tus resultados de Python con los de Excel. Si no coinciden, encuentra por qué.

## Parte C. Tablero en Looker Studio (30 min)

1. Sube `base_limpia.csv` a Google Sheets (Archivo > Importar).
2. En lookerstudio.google.com, crea un informe en blanco y conecta esa hoja como fuente de datos.
3. Crea campos calculados si los necesitas, por ejemplo `% fertilizante = AVG(usa_fertilizante)` si guardaste Sí/No como 1/0.
4. El tablero debe tener como mínimo:
   - 3 cuadros de resultados (scorecards): encuestas válidas, % que usa fertilizante y precio promedio en USD/kg
   - un gráfico de barras por región para 2 indicadores
   - una tabla por encuestador con encuestas y duración promedio
   - un control de filtro por país
5. Agrega un título y una nota con la fecha de corte y que solo incluye encuestas válidas.

Si no tienes tiempo para Looker, haz el mismo tablero en Google Sheets con tablas dinámicas y gráficos, y explica cómo lo pasarías a Looker.

## Parte D. Conclusiones (15 min)

Escribe de 3 a 5 conclusiones para el equipo del programa, en lenguaje simple. Al menos una debe ser sobre la calidad de los datos del trabajo de campo, y al menos una debe mencionar una limitación (tamaño de muestra, encuestas excluidas o algo que los datos no permiten afirmar). Cierra con una recomendación concreta.

## Uso de herramientas de IA

Puedes usar IA (ChatGPT, Claude, Copilot, etc.) para escribir código o fórmulas. Reglas:

- Revisa cada fórmula y cada línea de código que te dé; tú respondes por el resultado.
- Comprueba lo que sugiera con los datos: cuenta cuántas filas marca cada regla y revisa algunas a mano.
- No pegues datos personales de productores (nombres, documentos, coordenadas exactas) en una herramienta pública. Con datos reales, pega solo los nombres de las columnas o una muestra anonimizada.
- Anota en tu entrega en qué partes usaste IA y qué tuviste que corregir.

## Qué entregar

1. El Excel o Google Sheets con la hoja de control de calidad, la tabla dinámica y la tabla de reglas.
2. El script o notebook de Python o R, más `base_limpia.csv`, `filas_marcadas.csv`, la tabla de indicadores y los gráficos.
3. El enlace o capturas del tablero en Looker Studio.
4. Un documento corto con las conclusiones, la recomendación y la nota sobre uso de IA.

## Cómo se evaluaría (autoevaluación)

| Criterio | Peso |
|---|---|
| Encuentra y explica los problemas de calidad (duplicados, aleatorización, duración, GPS, valores imposibles, encuestador sospechoso) | 35% |
| Indicadores correctos y bien definidos (denominadores claros) | 25% |
| Código reproducible y ordenado | 15% |
| Tablero claro y útil | 10% |
| Conclusiones con criterio, limitaciones y recomendación | 15% |

Cuando termines, compara con `solucion/clave_errores.csv` (la lista de errores sembrados) y con `solucion/guia_solucion.md`.
