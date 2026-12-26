"""Parte stdlib del matching asistido por LLM (ADR-012): esquema y lectura de pares aprobados. El cliente del LLM se prueba con pytest
en llm_match/tests/ (necesita requirements-llm.txt)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # módulos de la raíz

from db import connect, llm_pairs


def decision(db, key_a, key_b, status):
    db.execute("INSERT INTO llm_decision(ts, mode, key_a, candidates, valid, key_b, confidence, status) VALUES('2026-12-14T00:00:00+00:00',"
               " 'apply', ?, '[]', 1, ?, 0.5, ?)", (key_a, key_b, status))


def test_only_applied_or_approved_pairs_merge_and_review_view_lists_pending():
    db = connect(":memory:")
    for i, status in enumerate(("sombra", "aplicada", "revision", "aprobada", "rechazada", "no", "error")):
        decision(db, f"a{i}", f"b{i}" if status != "no" else None, status)
    assert llm_pairs(db) == [("a1", "b1"), ("a3", "b3")]
    assert [r[0] for r in db.execute("SELECT key_a FROM llm_review")] == ["a2"]


def test_old_database_without_table_has_no_pairs():
    import sqlite3
    db = sqlite3.connect(":memory:")  # sin connect(): sin las tablas nuevas
    assert llm_pairs(db) == []


def item(i, title, price, vendor="Nineless"):
    return dict(ext_id=str(i), sku=None, title=title, variant=None, vendor=vendor, url="u", price=price, compare_at=None, available=1)


def nineless_db():
    """Mismo tóner escrito distinto en dos tiendas: las reglas no lo unen (palabras distintas, ninguno contiene al otro)."""
    from db import save
    db = connect(":memory:")
    save(db, "yes.com", [item(1, "Nineless B Boost 1 Kojic Acid Toner 2026 Version 200ml", 15990)])
    save(db, "vierose.cl", [item(2, "B-Boost 1% Kojic Acid Toner 200mL", 16990), item(3, "Nineless A-Control Cream 50ml", 14990)])
    return db


def text_key(db, listing_id):
    from match import key_id, load_ex
    return key_id(load_ex(db)[1]["origin"][listing_id])


def store_counts(db):
    from match import load_ex
    return sorted(len({r[1] for r in rows}) for rows in load_ex(db)[0].values())


def test_rules_alone_do_not_merge_the_example():
    assert store_counts(nineless_db()) == [1, 1, 1]


def test_approved_pair_merges_and_marks_llm_but_shadow_does_not():
    from match import load_ex
    db = nineless_db()
    a, b = text_key(db, 1), text_key(db, 2)
    decision(db, a, b, "sombra")
    assert store_counts(db) == [1, 1, 1]  # modo sombra: nada cambia
    decision(db, a, b, "aplicada")
    groups, info = load_ex(db)
    assert sorted(len(rows) for rows in groups.values()) == [1, 2]
    assert info["stats"]["llm_uniones"] == 1 and len(info["llm"]) == 1
    (winner, absorbed), = info["llm"].items()
    assert {r[0] for r in groups[winner]} == {1, 2} and len(absorbed) == 1


def test_safeguards_block_same_store_and_different_size():
    from match import load_ex
    db = nineless_db()
    decision(db, text_key(db, 2), text_key(db, 3), "aprobada")  # misma tienda (vierose): para ella son dos productos
    from db import save
    save(db, "otra.cl", [item(4, "Kojic Acid Toner Nineless 100ml", 9990)])
    decision(db, text_key(db, 1), text_key(db, 4), "aprobada")  # 200ml contra 100ml
    decision(db, "noexiste", text_key(db, 1), "aprobada")  # el listing ya no está
    stats = load_ex(db)[1]["stats"]
    assert (stats["llm_misma_tienda"], stats["llm_tamano"], stats["llm_sin_grupo"], stats["llm_uniones"]) == (1, 1, 1, 0)


def test_spf_and_pack_safeguards():
    from db import save
    from match import load_ex
    db = connect(":memory:")
    save(db, "a.cl", [item(1, "Sun Cream SPF50 50ml", 10000, "Brand"), item(2, "Glow Set Toner 50ml", 10000, "Brand")])
    save(db, "b.cl", [item(3, "Sun Cream SPF30 50ml", 10000, "Brand"), item(4, "Glow Toner 50ml", 10000, "Brand")])
    decision(db, text_key(db, 1), text_key(db, 3), "aplicada")
    decision(db, text_key(db, 2), text_key(db, 4), "aplicada")
    stats = load_ex(db)[1]["stats"]
    assert (stats["llm_spf"], stats["llm_pack"], stats["llm_uniones"]) == (1, 1, 0)


def test_spf_declared_by_one_side_only():
    from db import save
    from match import load_ex
    db = connect(":memory:")
    save(db, "a.cl", [item(1, "Aqua Sun Serum SPF50+ 50ml", 10000, "Brand")])
    save(db, "b.cl", [item(2, "Aqua Sun Serum 50ml", 10000, "Brand")])
    save(db, "c.cl", [item(3, "Aqua Sun Serum SPF30 50ml", 10000, "Brand")])
    assert len(load_ex(db)[0]) == 3  # el texto solo no los une
    decision(db, text_key(db, 1), text_key(db, 2), "aplicada")  # solo uno declara el SPF: se une
    decision(db, text_key(db, 2), text_key(db, 3), "aplicada")  # el grupo ya es SPF50: el SPF30 no entra
    groups, info = load_ex(db)
    assert sorted(sorted(r[0] for r in rows) for rows in groups.values()) == [[1, 2], [3]]
    assert (info["stats"]["llm_uniones"], info["stats"]["llm_spf"]) == (1, 1)


def test_variant_safeguard():
    from db import save
    from match import load_ex
    db = connect(":memory:")
    save(db, "a.cl", [item(1, "Neovadiol Peri Menopausia Dia 50ml", 10000, "Vichy"), item(2, "Liftactiv Supreme Night 50ml", 10000, "Vichy")])
    save(db, "b.cl", [item(3, "Neovadiol Post Menopausia Dia 50ml", 10000, "Vichy"), item(4, "Liftactiv Supreme Noche 50ml", 10000, "Vichy")])
    decision(db, text_key(db, 1), text_key(db, 3), "aplicada")  # peri contra post: bloqueada
    decision(db, text_key(db, 2), text_key(db, 4), "aplicada")  # night y noche son la misma opción: se une
    stats = load_ex(db)[1]["stats"]
    assert (stats["llm_variante"], stats["llm_uniones"]) == (1, 1)


def test_key_id_is_the_text_product_id():
    from catalog import pid_of
    from match import key_id
    k = (("cosrx",), frozenset({"snail", "essence"}), ("100ml",), False)
    assert key_id(k) == pid_of(*k)


def load_evaluate():
    """eval/ no es un paquete: se carga el script por su ruta."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("evaluate", Path(__file__).resolve().parent.parent / "eval" / "evaluate.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    return ev


def test_eval_metrics():
    ev = load_evaluate()
    m = ev.metrics([(True, True), (True, False), (False, True), (False, False), (True, True)])
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (2, 1, 1, 1)
    assert m["precision"] == m["recall"] == m["f1"] == 2 / 3
    assert ev.metrics([(False, False)])["precision"] is None  # sin positivos predichos no hay precisión


def test_csv_cells_cannot_run_as_formulas():
    ev = load_evaluate()
    assert ev.cell("=HYPERLINK(\"x\")") == "'=HYPERLINK(\"x\")" and ev.cell("-20% Crema") == "'-20% Crema" and ev.cell("Crema") == "Crema"
