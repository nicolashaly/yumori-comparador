# Yumori: comparador de precios de cosmética asiática

Sitio que compara precios de skincare y cosmética asiática en unas 20 tiendas chilenas e internacionales. Está publicado en **https://yumori.cl**.

> Este repositorio es una copia pública del proyecto, para mostrar el código. El desarrollo sigue en un repositorio privado.

## Qué hace

- Un bot revisa los precios de cada tienda todos los días.
- Agrupa el mismo producto aunque cada tienda lo escriba distinto, y muestra dónde está más barato.
- Guarda el historial de precios, así una "oferta" se mide contra lo que costaba antes y no contra el precio tachado de la tienda.
- Calcula dónde conviene comprar una lista de favoritos, repartida en 1, 2 o 3 tiendas y con el despacho estimado.
- Compara el precio por ml entre tamaños y dice si hoy es buen momento para comprar, según el historial.
- Tiene un comparador lado a lado, una guía para armar una rutina por tipo de piel y presupuesto, y enlaces para buscar cada producto en video.
- Respeta las reglas de cada sitio: revisa el `robots.txt`, se identifica con un User-Agent honesto, deja de pedir si la tienda lo bloquea y nunca intenta evadir un bloqueo.
- En las tiendas Shopify, el bot firma sus peticiones con Web Bot Auth (Ed25519), como pide Shopify a los bots.
- Junta con ayuda de la API de Claude los productos que las reglas de texto no logran agrupar (ver más abajo).
- Está pensado para buscadores: sitemap, datos estructurados de producto, URL limpias por marca y tipo (`/marcas/cosrx`), imagen para compartir y aviso a Bing por IndexNow cuando cambian los precios.

## Tecnologías

- **Backend:** Python, solo con la librería estándar, y SQLite.
- **Frontend:** Next.js con React y TypeScript. Solo muestra los datos; las reglas están en Python.
- **API:** JSON de solo lectura (`/api/v1`) que consume el frontend.
- **Despliegue:** Docker y Caddy en un servidor de AWS (EC2). GitHub Actions corre las pruebas y actualiza el servidor sin SSH ni llaves guardadas en GitHub (OIDC y AWS Systems Manager).
- **Seguridad en CI:** Semgrep, Trivy, `npm audit` y Dependabot.

## Estructura

| Archivo o carpeta | Qué hace |
|---|---|
| `scrape.py`, `scrapers/` | El bot: un adaptador por tipo de tienda (Shopify, WooCommerce y otros) |
| `match.py` | Agrupa el mismo producto de distintas tiendas |
| `llm_match/`, `eval/` | Emparejamiento asistido por la API de Claude y su evaluación |
| `db.py` | Esquema de la base y migraciones |
| `catalog.py` | Catálogo, búsqueda, filtros y ofertas |
| `basket.py`, `shipping.py` | Mejor combinación de tiendas para una lista, con despacho |
| `routine.py` | Rutina sugerida por tipo de piel y presupuesto |
| `api.py`, `server.py` | API JSON y servidor |
| `frontend/` | Sitio en Next.js |
| `tests/` | Pruebas |
| `docs/` | Arquitectura y decisiones técnicas ([índice](docs/README.md)) |

Las decisiones importantes están explicadas en [`docs/decisions/`](docs/decisions/), por ejemplo por qué no usar dependencias en Python o cómo se decide que dos productos son el mismo.

## Emparejamiento asistido por LLM (API de Claude)

**En producción desde el 2026-12-20** (modo `apply`, umbral 0,9). Antes de activarlo se corrió en sombra sobre todo el catálogo (3.942 llamadas, 0 errores, US$1,09), se revisaron una por una las 582 uniones con confianza ≥ 0,9 y se simuló el cambio en una copia de la base: 540 fichas repetidas se juntaron y todos los ids que cambiaron quedaron con alias, así que ningún favorito se perdió. Las decisiones bajo el umbral quedan en revisión manual.

### El problema
Para comparar precios hay que saber que "Nineless B Boost 1 Kojic Acid Toner 2026 Version 200ml" (YesStyle) y "B-Boost 1% Kojic Acid Toner 200mL – Nineless" (Vierose) son el mismo producto. Las reglas de [`match.py`](match.py) resuelven la mayoría de los casos por tres criterios:
- una clave de texto normalizada;
- el código de barras;
- un nombre contenido en otro.

Aun así, el 2026-12-14 dejaban 9.254 de 10.790 productos en una sola tienda. De esos, unos 2.400 tienen un posible gemelo en otra tienda con la misma marca y tamaño. Relajar las reglas (fuzzy matching) une productos distintos, como otro tamaño, otro tono o otro SPF, y en un comparador eso es peor que no unir.

### Arquitectura

```mermaid
flowchart LR
    S[scrape.py<br/>corrida completa] --> N[Productos nuevos<br/>de una sola tienda]
    N --> P[Preselección sin LLM<br/>misma marca y tamaño<br/>top 5 por parecido]
    P --> C{¿Par ya<br/>juzgado?}
    C -- sí --> X[omitir]
    C -- no --> T{¿Tope diario?}
    T -- alcanzado --> X
    T -- con cupo --> L[Claude<br/>salida JSON con esquema]
    L --> V[Pydantic valida<br/>1 reintento]
    V --> D[(llm_decision)]
    D -- shadow --> R[solo registro]
    D -- "apply, confianza ≥ umbral" --> A[aplicada]
    D -- "apply, bajo el umbral" --> Q[revisión manual]
    Q -- aprobar --> A
    A --> M[match.merge_llm<br/>salvaguardas de siempre<br/>solo stdlib]
    M --> W[Sitio y API]
```

- El LLM **no escribe grupos**: solo registra decisiones.
- La unión la hace `match.merge_llm`, determinista y sin dependencias. Corre igual en el PC del scraping y en el servidor, que recibe la base con las decisiones.
- Lo que el LLM unió se ve en la ficha con un aviso ("agrupamos estas tiendas con ayuda de IA").

### Decisiones
- **Preselección sin LLM.** Agrupar por marca, tamaño, miniatura y pack deja decenas de candidatos por producto; luego se ordenan por Jaccard de palabras y `difflib`.
  - Así el LLM juzga a lo más 5 candidatos, y no miles: unas 4 llamadas al día en lugar de una por par posible.
  - Las condiciones de la preselección son las mismas que `merge_llm` exige para unir, así que no se paga por un par que después se bloquearía.
  - Se usa la stdlib y no rapidfuzz ni pg_trgm: el proyecto es solo stdlib y SQLite ([ADR-001](docs/decisions/ADR-001-stack-stdlib-sqlite.md)), y con grupos así de chicos no hace falta.
- **El LLM elige la posición de un candidato (1 a 5), no un id.** El esquema de salida restringe `id_coincidencia` a los números ofrecidos, así que el modelo no puede inventar un producto.
- **Pydantic valida lo que el esquema no garantiza:** confianza entre 0 y 1, un candidato que exista y coherencia entre `mismo_producto` e `id_coincidencia`.
  - Una respuesta inválida se reintenta una vez y después queda registrada como error.
  - Ningún fallo (timeout, error de la API, negativa o JSON roto) detiene el scraping: el paso entero está protegido.
- **Modo sombra por defecto.** El LLM opina y se registra todo (respuesta, confianza, tokens, latencia y costo), pero nada cambia en el sitio. Así se mide la precisión con datos reales antes de dejarlo unir.
  - Al pasar a `apply`, las decisiones tomadas en sombra se clasifican con el umbral sin volver a consultar.
  - Con `apply`, las decisiones con confianza bajo el umbral van a revisión manual.
- **Las uniones pasan por las mismas salvaguardas** que el resto del matching: misma tienda, pack, miniatura, tamaño, SPF y variante (peri/post-menopausia, día/noche). Los ids que cambian quedan con alias, así que los favoritos de los usuarios no se pierden.
- **Dependencias aisladas** ([ADR-012](docs/decisions/ADR-012-matching-asistido-por-llm.md)):
  - `anthropic` y `pydantic` solo se importan en [`llm_match/judge.py`](llm_match/judge.py);
  - el sitio, la API y la imagen Docker siguen sin instalar nada;
  - la API key vive solo en `.env`, y la CI no la necesita porque las pruebas simulan el LLM.
- **Control de costo:**
  - solo productos nuevos;
  - caché de pares ya juzgados;
  - tope diario de llamadas;
  - timeout por llamada;
  - modelo pequeño por defecto (`claude-haiku-5-5`, configurable).
- **Títulos no confiables.** Los títulos vienen de las tiendas: van como datos JSON en el prompt, con `<` y `>` escapados para que no puedan cerrar el bloque de datos.

### Usarlo
```powershell
python -m pip install -r requirements-llm.txt   # en el Python de la tarea programada
copy .env.example .env                          # y completar ANTHROPIC_API_KEY
python -m llm_match                             # una pasada (también corre sola al final de scrape.py)
python -m llm_match resumen                     # decisiones, llamadas, tokens y costo
python -m llm_match revisar                     # pendientes; luego: python -m llm_match aprobar 12 15
```
Configuración, estados y operación: [docs/database/llm-matching.md](docs/database/llm-matching.md).

### Evaluación
1. Generar la plantilla: `python eval/make_template.py`. Crea [`eval/pares.csv`](eval/pares.csv) con 100 pares de la base, en tres estratos:
   - 25 que las reglas ya unen;
   - 50 candidatos de la preselección;
   - 25 de la misma marca fuera de la preselección.
2. Completar `es_mismo` con `1` o `0` a mano.
3. Medir las reglas, la preselección y el costo estimado: `python eval/evaluate.py eval/pares.csv`. No gasta nada.
4. Medir reglas + LLM: `python eval/evaluate.py eval/pares.csv --llm`. Hace unas 50 llamadas y cuesta menos de US$0,01 con Haiku 5.5. Mide precisión, recall, F1, tokens, costo y latencia, con el mismo flujo que producción.

La línea de **preselección** dice cuántos pares iguales que las reglas no unen llegaron al LLM: es el techo del recall que el LLM puede aportar.

Las pruebas usan pytest con el LLM simulado: salida válida, salida inválida y reintento, timeout, tope diario y modo sombra sin cambios en los grupos. Se corren con:
```powershell
.venv/Scripts/python -m pytest llm_match/tests
```

### Límites conocidos
- **Recall limitado por la preselección.** Un gemelo que no comparte la marca detectada o el tamaño, o que no queda entre los 5 más parecidos, nunca llega al LLM. Pasa, por ejemplo, con títulos en español frente a inglés ("Crema" frente a "Cream").
- **Fuera de alcance:** los productos sin marca (562) y los packs con otros packs.
- **La confianza del LLM no está calibrada.** El umbral de 0,9 es un punto de partida y hay que ajustarlo con la evaluación.
- **La caché es por clave de texto.** Si una tienda cambia el título, el par se vuelve a consultar.
- **Una decisión con error no se guarda en caché** y se reintenta en las corridas siguientes, siempre dentro del tope diario.
- **Haiku 5.5 no tiene respaldo del lado del servidor** si el modelo se niega a responder. Una negativa queda registrada como error.
- **El costo se estima** con precios fijados en `.env`. El valor facturado real está en la consola de Anthropic.

## Cómo probarlo

Necesitas Python 3.12 y Node.js 22.

```
python tests/run.py      # pruebas
python server.py         # sitio y API en http://127.0.0.1:8000
```

El frontend en Next.js se levanta aparte; los pasos están en [`frontend/README.md`](frontend/README.md). Sin una base con datos el sitio parte vacío; `python scrape.py <dominio>` llena la base con una tienda.

## Autor

Nicolás Haly Arroyo
