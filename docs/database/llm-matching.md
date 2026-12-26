# Matching asistido por LLM

Cuarto criterio del [matching](matching.md), después del texto, el GTIN y el nombre parecido. La decisión está en [ADR-012](../decisions/ADR-012-matching-asistido-por-llm.md). El problema, la arquitectura y la evaluación se explican en el [README](../../README.md#emparejamiento-asistido-por-llm).

## Piezas
- **`llm_match/core.py`** (stdlib): la configuración y la corrida (`run`), que nunca lanza.
  - **Productos nuevos** (`new_products`): grupos de una sola tienda, con marca, que tienen un listing visto por primera vez en los últimos `LLM_LOOKBACK_DAYS` días.
  - **Preselección** (`candidates`): misma marca, otra tienda, misma condición de miniatura y de pack, tamaño igual o no declarado, y parecido ≥ 0,3. Hasta 5 candidatos.
  - **Caché** (`llm_pair`) y **tope diario** (suma de `llm_decision.calls` del día local).
- **`llm_match/judge.py`:** el único archivo que importa `anthropic` y `pydantic`.
  - Llama con `output_config.format` (JSON schema) y `effort: medium` (con `low` Haiku fallaba variantes como Birch Juice Tone Up; ver la evaluación).
  - Valida la respuesta con `Decision`: rango de confianza, candidato existente y coherencia.
  - Reintenta una vez si la salida no es válida. El timeout y los errores de la API vuelven como `error`.
  - Ante el primer timeout o error de la API, la corrida se corta para no atrasar la publicación de la base. Lo pendiente sigue en la próxima corrida.
  - Cada título va con su **variante** entre paréntesis si no la trae (`core.titled`, desde el 2026-12-23): Yeppo pone el tamaño solo ahí, y sin verla la IA unió formatos de 20 ml y packs de 2 con el producto normal.
- **`match.merge_llm`** (stdlib): une solo los pares `aplicada` o `aprobada` (`db.llm_pairs`) y vuelve a exigir las salvaguardas: misma tienda, pack, miniatura, tamaño, variante y SPF. Cada bloqueo se cuenta en `stats` como `llm_*`. Desde el 2026-12-26 el SPF bloquea solo si ambos lados declaran intensidades distintas: antes también bloqueaba si uno no lo mencionaba, y dejaba fuera 65 pares aprobados (revisados uno por uno, todos el mismo producto). Medido: 10.643 fichas antes y 10.582 después, con alias para todos los ids. Riesgo conocido: una crema que existe con y sin filtro (caso Uriage) depende del juicio del LLM si un título calla el SPF.
- **`scrape.py`:** al terminar una corrida completa llama a `llm_match.run(db)` y después a `publish_db`, así las decisiones viajan a la EC2 en la misma subida.

## Configuración (`.env`, ver `.env.example`)

| Variable | Por defecto | Qué hace |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Sin ella el paso se omite con una línea en el registro |
| `LLM_MATCHING_MODE` | `shadow` | `off`, `shadow` (solo registra) o `apply` |
| `LLM_MATCHING_MODEL` | `claude-haiku-5-5` | Modelo de Claude |
| `LLM_MATCHING_THRESHOLD` | `0.9` | En `apply`, la confianza mínima para unir sin revisión |
| `LLM_MAX_CALLS_PER_DAY` | `100` | Tope de llamadas por día (cuenta también los reintentos) |
| `LLM_TIMEOUT_S` | `20` | Timeout por llamada (el SDK reintenta 1 vez un error de red) |
| `LLM_LOOKBACK_DAYS` | `7` | Ventana de "producto nuevo"; `python -m llm_match --dias 60` hace un relleno |
| `LLM_PRICE_INPUT_PER_MTOK`, `LLM_PRICE_OUTPUT_PER_MTOK` | `0.10`, `0.50` | US$ por millón de tokens, solo para `cost_usd`. Cambiarlos junto con el modelo |

**Instalación:** la tarea programada usa el Python global (`install_schedule.ps1`), así que `requirements-llm.txt` se instala en ese Python. El `.venv/` del repo es solo para correr las pruebas.

## Estados de `llm_decision`

| Estado | Cuándo | ¿Une? |
|---|---|---|
| `error` | Timeout, error de la API, negativa o salida inválida dos veces. No va a la caché | no |
| `no` | El LLM dice que ningún candidato es el mismo producto | no |
| `sombra` | Dice que sí, en modo `shadow`. Al pasar a `apply`, se clasifica con el umbral sin volver a consultar | no |
| `aplicada` | Dice que sí con confianza ≥ umbral, en `apply` | **sí** |
| `revision` | Dice que sí con confianza bajo el umbral, en `apply`. Aparece en la vista `llm_review` | no |
| `aprobada` / `rechazada` | Revisión manual (`python -m llm_match aprobar ID` / `rechazar ID`, que también separa una `aplicada` o `aprobada`) | **sí** / no |

Los pares se guardan por la clave de texto de cada lado (`match.key_id`, el mismo hash que `catalog.pid_of`).

## Operación
- **Ver cómo va:** `python -m llm_match resumen` (decisiones por estado, llamadas, tokens, costo y latencia). El registro de cada corrida queda en `data/yumori.log` con el prefijo `llm_match`.
- **Pasar a `apply`:**
  1. Correr la [evaluación](../../README.md#evaluación).
  2. Revisar a mano una muestra de las decisiones en `sombra`.
  3. Fijar el umbral.
  4. Cambiar `LLM_MATCHING_MODE=apply`.
- **Deshacer una unión:**
  1. `UPDATE llm_decision SET status = 'rechazada' WHERE id = ?`
  2. Recargar el catálogo.
  3. El id que vuelva a existir pierde su alias solo (`sync_aliases`).
- **Pruebas:**
  - `python tests/run.py`: `tests/test_llm_rules.py` cubre el esquema, `merge_llm` y las métricas.
  - `.venv/Scripts/python -m pytest llm_match/tests`: el cliente simulado. En CI corre en el job `llm`.

## Validación antes de `apply` (2026-12-19)
Relleno de todo el catálogo en sombra, revisión de las 582 uniones con confianza ≥ 0,9 (sin errores encontrados) y simulación en una copia de la base (540 ids pasan a alias). Desde el 2026-12-20 corre en `apply` con umbral 0,9.

## Evaluación del 2026-12-19
- **Muestra:** `eval/pares.csv`, 100 pares, 28 iguales. Las etiquetas siguen el criterio estricto del prompt (variante, tono o tamaño no confirmado = distinto). Las 7 dudosas (filas 19, 20, 62, 65, 74, 79 y 87) se verificaron en la web; solo cambió la 74.
- **Resultado** (Haiku, 49 llamadas, ~US$0,009 por corrida, 0 errores):

  | | Precisión | Recall |
  |---|---|---|
  | Solo reglas | 95,5 % | 75,0 % |
  | Reglas + LLM, umbral 0,9 | 95,8 % (92,0 % en otra corrida) | 82,1 % |
  | Reglas + LLM, umbral 0,7 u 0,8 | 92,3 % | 85,7 % |
  | Reglas + LLM, `effort: medium`, umbral 0,8 o 0,9 (3 corridas iguales, ~US$0,014) | 95,7 % | 78,6 % |

  Las primeras filas son con `effort: low`. Con `medium` (el actual) el LLM no hizo ninguna unión errónea y dio lo mismo en las 3 corridas, pero une menos: solo agrega Amplen Air Fit. Deja fuera Some By Mi AHA Miracle Cream ("Aha" contra "AHA BHA PHA 30 Days"), Isdinceutics Hyaluronic Concentrate y Bielenda Dr. Medica, con confianza de 0,3 a 0,85. Se prefirió así: una unión errónea muestra un precio de otro producto, y una que falta solo deja dos fichas.

- **Falso positivo de las reglas:** Rom&nd Glasting Color Gloss tono 06 contra la ficha sin tono.
- **Falso positivo del LLM:** Round Lab Birch Juice Tone Up Sunscreen (YesStyle) contra el Moisturizing Sun Cream. Los grupos no mezclan productos: el Tone Up correcto era el candidato 1 (Viero, ¡Qué Coreana!, Unnie). Haiku con `effort: "low"` elige el 4 en 4 de 5 consultas, con 0,85–0,9 de confianza, y su motivo dice "Tone Up" igual. No es que confunda el número: al pedirle que copie el título elegido, copia uno del 4. Con `effort: "medium"` acierta 5 de 5 (~600 tokens de salida en vez de ~130), y Sonnet con `low` también. Las reglas no unen YesStyle con el candidato 1 por "sunscreen" contra "sun screen".
- **`titulo_elegido`** (desde el 2026-12-19): el juez copia un título del candidato elegido y `Decision` comprueba que sea de ese número (sin mayúsculas ni signos). Si es de otro, la salida es inválida y se reintenta. No arregla el caso Birch Juice, pero impide aplicar una unión cuyo motivo y número no coinciden.
- **Fuera de alcance:** 3 de los 7 iguales que las reglas no unen no entran en la preselección (bruma Anthelios, Uriage Age Lift, Bariéderm-Cica): el LLM no los ve.
- **Límite:** con 28 positivos, un par mueve ~3,5 puntos. Es una señal, no una medida fina.
