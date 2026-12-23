"""Orquestación del matching asistido por LLM (ADR-012), solo con la stdlib: configuración, productos nuevos, preselección de
candidatos, caché de pares, tope diario y registro en llm_decision. La llamada al LLM está en judge.py, que se importa solo al usarla."""
import json
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

from match import is_pack, key_id, load_ex, sortkey
from scrapers.http import log

ROOT = Path(__file__).resolve().parent.parent
MODES = ("off", "shadow", "apply")


@dataclass(frozen=True)
class Settings:
    mode: str = "shadow"
    model: str = "claude-haiku-5-5"
    threshold: float = 0.9  # confianza mínima para unir sola en modo apply; bajo eso, revisión manual
    max_calls_per_day: int = 100
    timeout_s: float = 20.0
    candidates: int = 5  # a lo más; los que pasan min_score
    min_score: float = 0.3  # parecido de palabras mínimo para gastar una llamada en un candidato
    lookback_days: int = 7  # "producto nuevo": su listing apareció en estos días y aún no tiene decisión
    price_in: float = 0.10  # US$ por millón de tokens de entrada (Claude Haiku 5.5); cambiarlos junto con el modelo
    price_out: float = 0.50


def load_env(path=ROOT / ".env"):
    """Carga KEY=valor de .env sin pisar lo que ya está en el entorno (git ignora .env; ver .env.example)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def settings(env=None):
    """Settings desde las variables LLM_*. Un valor inválido lanza ValueError (run() lo registra y no hace nada)."""
    env = os.environ if env is None else env
    d = Settings()
    s = Settings(
        mode=env.get("LLM_MATCHING_MODE", d.mode).strip().lower(),
        model=env.get("LLM_MATCHING_MODEL", d.model).strip(),
        threshold=float(env.get("LLM_MATCHING_THRESHOLD", d.threshold)),
        max_calls_per_day=int(env.get("LLM_MAX_CALLS_PER_DAY", d.max_calls_per_day)),
        timeout_s=float(env.get("LLM_TIMEOUT_S", d.timeout_s)),
        lookback_days=int(env.get("LLM_LOOKBACK_DAYS", d.lookback_days)),
        price_in=float(env.get("LLM_PRICE_INPUT_PER_MTOK", d.price_in)),
        price_out=float(env.get("LLM_PRICE_OUTPUT_PER_MTOK", d.price_out)),
    )
    if s.mode not in MODES:
        raise ValueError(f"LLM_MATCHING_MODE debe ser uno de {MODES}, no {s.mode!r}")
    if not 0 <= s.threshold <= 1 or s.max_calls_per_day < 0 or s.timeout_s <= 0:
        raise ValueError("LLM_MATCHING_THRESHOLD va de 0 a 1, y el tope y el timeout no pueden ser negativos")
    return s


def titled(r):
    """Título con la variante entre paréntesis: en tiendas como Yeppo el tamaño, el tono o "Pack 2" están solo ahí."""
    v = (r[3] or "").strip()
    return r[2] if v.lower() in ("", "default title") or v.lower() in r[2].lower() else f"{r[2]} ({v})"


def describe(rows, brand=()):
    """Lo que ve el LLM de un grupo: tiendas, marca, títulos (hasta 3) y precio. Sin URL ni descripción: no las necesita y cuestan
    tokens. La marca es la de la clave (`k[0]`), no el vendor: en Sokobox, Rakuen y otras de NOT_BRANDS el vendor es la tienda."""
    r = min(rows, key=lambda r: r[0])
    price = None if not r[6] else f"US${r[6] / 100:.2f}" if r[12] == "USD" else f"${r[6]:,}".replace(",", ".")
    return {"tiendas": sorted({x[1] for x in rows}), "marca": " ".join(brand) or None, "titulos": sorted({titled(x) for x in rows})[:3], "precio": price}


def new_products(db, groups, s, now=None):
    """Grupos de una sola tienda, con marca, que tienen un listing visto por primera vez en los últimos `lookback_days` días.
    -> [(clave del grupo, listing representativo)]. El representativo es el listing nuevo de menor id."""
    since = ((now or datetime.now(timezone.utc)) - timedelta(days=s.lookback_days)).isoformat(timespec="seconds")
    fresh = {lid for lid, in db.execute("SELECT listing_id FROM price GROUP BY listing_id HAVING MIN(ts) >= ?", (since,))}
    out = []
    for k, rows in groups.items():
        new = [r for r in rows if r[0] in fresh]
        if k[0] and new and len({r[1] for r in rows}) == 1:
            out.append((k, min(new, key=lambda r: r[0])))
    return sorted(out, key=lambda x: sortkey(x[0]))


def score(a, b):
    """Parecido de dos claves por sus palabras: promedio de Jaccard y de difflib sobre las palabras ordenadas. De 0 a 1."""
    jac = len(a[1] & b[1]) / len(a[1] | b[1]) if a[1] | b[1] else 0
    return (jac + SequenceMatcher(None, " ".join(sorted(a[1])), " ".join(sorted(b[1]))).ratio()) / 2


def candidates(k, groups, by_brand, s):
    """Hasta `s.candidates` grupos de otras tiendas que podrían ser el mismo producto: misma marca, misma condición de miniatura y de
    pack, tamaño igual o no declarado, y parecido >= min_score. Son las mismas condiciones que merge_llm exige para unir, así que
    no se paga una llamada por un par que después se bloquearía (salvo el filtro solar, que decide el LLM). Orden: parecido, y a
    igualdad la clave, para que la lista no dependa del orden de carga."""
    stores = {r[1] for r in groups[k]}
    pack = any(is_pack(f"{r[2]} {r[3] or ''}") for r in groups[k])
    found = []
    for c in by_brand[k[0]]:
        rows = groups[c]
        if c == k or c[3] != k[3] or (c[2] and k[2] and c[2] != k[2]) or stores & {r[1] for r in rows}:
            continue
        if any(is_pack(f"{r[2]} {r[3] or ''}") for r in rows) != pack:
            continue
        sc = score(k, c)
        if sc >= s.min_score:
            found.append((-sc, sortkey(c), c))
    return [c for _, _, c in sorted(found)[:s.candidates]]


def used_today(db):
    return db.execute("SELECT COALESCE(SUM(calls), 0) FROM llm_decision WHERE date(ts, 'localtime') = date('now', 'localtime')").fetchone()[0]


def cached(db, pairs):
    return all(db.execute("SELECT 1 FROM llm_pair WHERE a = ? AND b = ?", p).fetchone() for p in pairs)


def chosen(db, key):
    """El producto ya fue elegido como "el mismo" por otra decisión vigente: consultarlo de nuevo repetiría el par desde el otro lado."""
    return db.execute("SELECT 1 FROM llm_decision WHERE key_b = ? AND status IN ('sombra', 'revision', 'aplicada', 'aprobada')",
                      (key,)).fetchone() is not None


def status_of(result, s):
    d = result["decision"]
    if d is None:
        return "error"
    if not d.mismo_producto:
        return "no"
    if s.mode == "shadow":
        return "sombra"
    return "aplicada" if d.confianza >= s.threshold else "revision"


def save_decision(db, s, k, rep, cands, result):
    """Una fila en llm_decision y, si la respuesta fue válida, sus pares en la caché. Una sola transacción."""
    d = result["decision"]
    key_b = cands[d.id_coincidencia - 1]["key"] if d and d.mismo_producto else None
    cost = (result["input_tokens"] * s.price_in + result["output_tokens"] * s.price_out) / 1e6
    with db:
        did = db.execute(
            """INSERT INTO llm_decision(ts, mode, key_a, listing_a, title_a, candidates, response, valid, error, same, key_b, confidence,
               reason, model, calls, input_tokens, output_tokens, latency_ms, cost_usd, status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), s.mode, k, rep[0], titled(rep), json.dumps(cands, ensure_ascii=False),
             result["response"], int(d is not None), result["error"], None if d is None else int(d.mismo_producto), key_b,
             None if d is None else d.confianza, None if d is None else d.motivo, s.model, result["calls"], result["input_tokens"],
             result["output_tokens"], result["latency_ms"], round(cost, 6), status_of(result, s))).lastrowid
        if d is not None:  # un error no se guarda en la caché: se reintenta en otra corrida (dentro del tope)
            db.executemany("INSERT OR IGNORE INTO llm_pair VALUES(?, ?, ?)", [(*sorted((k, c["key"])), did) for c in cands])
    return did


def classify_shadow(db, s):
    """Al pasar a apply, las decisiones "mismo producto" tomadas en sombra se clasifican con el umbral, sin volver a consultar."""
    with db:
        n = db.execute("UPDATE llm_decision SET status = CASE WHEN confidence >= ? THEN 'aplicada' ELSE 'revision' END "
                       "WHERE status = 'sombra'", (s.threshold,)).rowcount
    return n


def run(db, s=None, judge=None, now=None):
    """Una pasada sobre los productos nuevos. Nunca lanza: un error se registra y la corrida del scraping sigue. -> Counter o None."""
    try:
        return _run(db, s, judge, now)
    except Exception as e:  # noqa: BLE001 - nada de este paso puede detener el scraping (ADR-012)
        log(f"llm_match: ERROR {type(e).__name__}: {e}")
        return None


def _run(db, s, judge, now):
    load_env()
    s = s or settings()
    if s.mode == "off":
        return Counter()
    if judge is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            log("llm_match: sin ANTHROPIC_API_KEY en .env, se omite")
            return Counter()
        try:
            from llm_match.judge import Judge
        except ImportError:
            log("llm_match: faltan las dependencias (pip install -r requirements-llm.txt), se omite")
            return Counter()
        judge = Judge(s.model, s.timeout_s)
    stats = Counter()
    if s.mode == "apply":
        stats["sombra_clasificadas"] = classify_shadow(db, s)
    groups, info = load_ex(db)
    origin = info["origin"]
    by_brand = defaultdict(list)
    for k in groups:
        if k[0]:
            by_brand[k[0]].append(k)
    for k, rep in new_products(db, groups, s, now):
        cand_keys = candidates(k, groups, by_brand, s)
        if not cand_keys:
            stats["sin_candidatos"] += 1
            continue
        key_a = key_id(origin[rep[0]])
        if chosen(db, key_a):
            stats["ya_elegido"] += 1
            continue
        cands = []
        for n, c in enumerate(cand_keys, 1):
            r = min(groups[c], key=lambda r: r[0])
            cands.append({"n": n, "key": key_id(origin[r[0]]), "listing_id": r[0], **describe(groups[c], c[0])})
        if cached(db, [tuple(sorted((key_a, c["key"]))) for c in cands]):
            stats["en_cache"] += 1
            continue
        if used_today(db) >= s.max_calls_per_day:
            stats["tope_diario"] += 1
            log(f"llm_match: tope diario de {s.max_calls_per_day} llamadas alcanzado; sigue mañana")
            break
        result = judge(describe(groups[k], k[0]), [{x: c[x] for x in ("n", "tiendas", "marca", "titulos", "precio")} for c in cands])
        save_decision(db, s, key_a, rep, cands, result)
        stats[status_of(result, s)] += 1
        stats["llamadas"] += result["calls"]
        if result["error"] == "timeout" or (result["error"] or "").startswith("API:"):
            # si la API no responde, cada producto esperaría el timeout y atrasaría la publicación; lo pendiente no quedó en caché
            log("llm_match: la API no responde; lo pendiente sigue en la próxima corrida")
            break
    log(f"llm_match ({s.mode}): " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items())) if stats else f"llm_match ({s.mode}): nada nuevo")
    return stats
