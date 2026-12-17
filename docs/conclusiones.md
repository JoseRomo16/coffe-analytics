# Parte D — Conclusiones para el equipo del programa

**Encuestas de prácticas en fincas cafeteras, 1 oct – 30 nov 2026. Datos sintéticos de práctica.**
Base: 408 filas recibidas → 403 encuestas (5 eran copias exactas) → **328 usables** (286 válidas + 42 válidas con observaciones). Todos los porcentajes usan como denominador las encuestas usables de cada región que respondieron la pregunta.

## Conclusiones

1. **Uso de fertilizante.** Es más alto en las regiones colombianas (Nariño 77 %, Huila 74 %, Cauca 68 %) y más bajo en Cajamarca, Perú (42 %) y Copán, Honduras (52 %). Si el programa quiere ampliar la fertilización, esas dos regiones son las que tienen más espacio.

2. **Rendimiento.** Huila tiene el rendimiento mediano más alto (1.369 kg de pergamino seco por ha) y Cajamarca el más bajo (791 kg/ha). Las regiones que más fertilizan tienden a rendir más, pero con seis regiones esto es una asociación, no prueba que el fertilizante cause el aumento: también cambian el clima, la altura y la variedad.

3. **Precio.** El precio promedio recibido es parecido entre regiones (de 3,79 a 4,45 USD/kg). La comparación entre países es aproximada porque depende de las tasas de cambio que usamos.

4. **Trabajo infantil.** Entre 16 % y 21 % de los hogares tienen alguna alerta (un menor trabajó en la cosecha o un menor en edad escolar no asiste). Con unas 50 encuestas por región el margen de error es de ±11 puntos, así que **no podemos decir que una región esté peor que otra**; sí podemos decir que la alerta aparece en todas.

5. **Calidad del trabajo de campo.** Excluimos 80 de 408 filas (20 %). La causa principal es el encuestador **ENU07** en Huila: sus 30 encuestas duran casi lo mismo (32 a 35 min, desviación de 1 min frente a 9-23 min de los demás), tienen el mismo punto GPS y el mismo número de árboles de sombra. Es el patrón de encuestas llenadas sin visitar la finca. Por eso Huila quedó con 46 de 80 encuestas y sus cifras son menos precisas. ENU10 (28 %) y ENU12 (23 %) también tienen muchas exclusiones.

**Limitaciones.** (a) Huila perdió el 43 % de su muestra; si las fincas de ENU07 eran distintas al resto, sus indicadores pueden estar sesgados. (b) La producción y el precio son autodeclarados. (c) 14 encuestas tienen valores faltantes en preguntas clave; los indicadores usan los datos disponibles.

## Recomendación

1. **Backcheck a ENU07 esta semana:** volver a visitar o llamar a 10 de sus 30 productores elegidos al azar y comparar 5 preguntas verificables (área, uso de fertilizante, número de menores). Si no coinciden, reentrevistar con otro encuestador para recuperar la muestra de Huila.
2. Revisar con ENU10 y ENU12 sus motivos de exclusión (fechas, duración, productores fuera de muestra).
3. Agregar validaciones en el formulario de captura: lista cerrada de regiones, producción solo en kg, rango de área (café ≤ finca), duración mínima y GPS obligatorio. Validaciones así habrían bloqueado en el momento de la captura 83 de los 185 errores encontrados (regiones y Sí/No mal escritos, coma decimal, unidades, área imposible, duración corta, edad y producción imposibles).

---

## Nota sobre el uso de IA

Usé un asistente de IA (Claude) para generar el esqueleto del código en pandas, las fórmulas de Excel y el borrador de esta guía. Revisé cada regla contando cuántas filas marca y mirando filas a mano, y comparé el resultado de Excel contra Python fila por fila (cuadran las 21 marcas en las 408 filas). Lo que hubo que ajustar o decidir:

- `VALOR("1,8")` da resultados distintos según el idioma de Excel; la conversión separa parte entera y decimal para que funcione en cualquier configuración.
- En Excel `"NO" = "No"` es verdadero (no distingue mayúsculas), así que para detectar respuestas mal escritas usé `IGUAL()` (`EXACT`).
- `CONTAR.SI` no acepta criterios de más de 255 caracteres; para los duplicados exactos (la fila completa concatenada) usé `SUMAPRODUCTO`.
- "Duplicado exacto" y "mismo `survey_id` con respuestas distintas" son reglas diferentes: en el primero se conserva la primera copia, en el segundo se excluyen ambas.
- Una copia exacta no es una encuesta recibida: el denominador de "% válidas" usa 403, no 408.
- No pegué nombres, coordenadas ni datos de productores en la herramienta: los datos son sintéticos y las columnas de GPS no salen del Excel/Python local.
