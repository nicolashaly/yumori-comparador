# ADR-012: Emparejamiento asistido por un LLM, con dependencias aisladas

**Estado:** aceptada (2026-12-14).

**Contexto:**
- Las reglas de `match.py` (texto, GTIN, nombre parecido) dejan 9.254 de 10.790 productos en una sola tienda (medido el 2026-12-14).
- De esos, unos 2.400 tienen al menos un grupo de otra tienda con la misma marca y tamaño. Algunos son el mismo producto escrito distinto ("Nineless B Boost 1 Kojic Acid Toner 2026 Version 200ml" frente a "B-Boost 1% Kojic Acid Toner 200mL – Nineless").
- `merge_similar` bloquea casos dudosos (173 ambiguos y 221 por variante) que una persona resolvería leyendo los dos títulos.
- [ADR-001](ADR-001-stack-stdlib-sqlite.md) exige solo la stdlib en Python. Llamar a Claude con el SDK oficial y validar la respuesta con Pydantic agrega dos dependencias.

**Decisión:**
- **Las dependencias quedan aisladas:**
  - `anthropic` y `pydantic` (y `pytest` para sus pruebas) van solo en `requirements-llm.txt`;
  - solo las importa el paquete `llm_match/`, y solo cuando se ejecuta;
  - el sitio, la API, el catálogo, el scraping, las pruebas de `tests/run.py` y la imagen Docker siguen siendo solo stdlib.
  - Sin las librerías o sin la API key, el paso se omite con una línea en el registro.
- **El LLM solo juzga candidatos preseleccionados sin LLM:**
  - misma marca, otra tienda, tamaño compatible, misma condición de pack y miniatura;
  - de 3 a 5 por producto, ordenados por parecido de palabras con `difflib` de la stdlib;
  - sin rapidfuzz ni pg_trgm: los grupos por marca y tamaño ya dejan decenas de candidatos.
- **El LLM elige la posición de un candidato (1 a 5), no un id.** La respuesta se valida con Pydantic:
  - forma: `mismo_producto`, `id_coincidencia`, `confianza` de 0 a 1 y `motivo`;
  - coherencia: `id_coincidencia` debe ser uno de los candidatos ofrecidos, y nulo si no es el mismo producto.
  - Si no valida se reintenta una vez; después se registra el error. Ninguna respuesta puede detener la corrida.
- **Modos (`LLM_MATCHING_MODE`):**
  - `shadow` (por defecto) solo registra;
  - `apply` aprueba las decisiones con confianza ≥ `LLM_MATCHING_THRESHOLD` (0,9) y deja las demás en revisión manual (`python -m llm_match revisar`);
  - `off` no hace nada.
- **La unión la hace `match.merge_llm`, determinista y solo stdlib:**
  - lee los pares aprobados de `llm_decision` y corre en el PC y en la EC2;
  - el LLM nunca escribe grupos;
  - los pares se guardan por la clave de texto de cada lado, y si una tienda cambia el título se vuelve a consultar.
- **Control de costo:**
  - solo productos nuevos;
  - caché de pares ya juzgados (`llm_pair`);
  - tope diario de llamadas (`LLM_MAX_CALLS_PER_DAY`);
  - timeout por llamada (`LLM_TIMEOUT_S`);
  - modelo pequeño por defecto (`claude-haiku-5-5`, configurable con `LLM_MATCHING_MODEL`).
- **La API key solo vive en `.env`**, que git ignora, en el PC donde corre el scraping. GitHub Actions no la necesita: las pruebas simulan el LLM.

**Consecuencias:**
- Para usar la funcionalidad hay que instalar `requirements-llm.txt` en el PC del scraping. Clonar y correr el resto sigue sin instalar nada.
- En `apply`, un par aprobado cambia ids. Quedan con alias (`sync_aliases`), como con el GTIN.
- Los productos unidos así llevan `matched_by = "llm"`, y la ficha lo dice ([ADR-004](ADR-004-honestidad-de-datos.md)).
- Los títulos vienen de las tiendas y no son confiables. El prompt los trata como datos y la salida está limitada al esquema. Una inyección solo podría proponer una unión, que igual pasa por el umbral, las salvaguardas de `merge_llm` y la revisión.
- Detalle en [matching asistido por LLM](../database/llm-matching.md).
