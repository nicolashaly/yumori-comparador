"""Subida de la base a la EC2, sin red: scp y ssh se simulan."""
import json
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import publish_db
from db import connect, save

def item(pid):
    return dict(ext_id=str(pid), sku=None, title="Serum 30ml", variant=None, vendor="Anua", url="https://example.com/serum",
                price=1000, compare_at=None, available=1, currency="CLP")


CFG = {"host": "203.0.113.7", "user": "ubuntu", "key": "llave.pem"}


@contextmanager
def setup(config=CFG, listings=True):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        con = connect(tmp / "yumori.db")
        if listings:
            save(con, "tienda.cl", [item(1)], "2026-01-01T00:00:00+00:00")
        con.close()
        if config is not None:
            (tmp / "publish.json").write_text(json.dumps(config), encoding="utf-8")
        with patch.object(publish_db, "DB", tmp / "yumori.db"), patch.object(publish_db, "COPY", tmp / "yumori-subir.db"), \
                patch.object(publish_db, "CONFIG", tmp / "publish.json"), patch.object(publish_db, "log"),                 patch.object(publish_db.urllib.request, "urlopen", side_effect=AssertionError("sin red en las pruebas")):
            yield tmp


def test_without_config_does_nothing():
    with setup(config=None), patch.object(publish_db.subprocess, "run") as run:
        assert publish_db.publish() is None
        run.assert_not_called()


def test_uploads_then_moves_atomically_and_cleans_copy():
    with setup() as tmp, patch.object(publish_db.subprocess, "run") as run:
        assert publish_db.publish() is True
        scp, ssh = (call.args[0] for call in run.call_args_list)
        assert scp[0] == "scp" and scp[-1] == "ubuntu@203.0.113.7:yumori/data/yumori.db.nueva" and scp[-2] == str(tmp / "yumori-subir.db")
        assert "llave.pem" in scp and "BatchMode=yes" in scp
        assert ssh[0] == "ssh" and ssh[-1] == "cp -p yumori/data/yumori.db yumori/data/yumori.db.anterior; mv yumori/data/yumori.db.nueva yumori/data/yumori.db"
        assert not (tmp / "yumori-subir.db").exists()


def test_published_ids_are_recorded_so_a_later_merge_keeps_the_link():
    with setup() as tmp, patch.object(publish_db.subprocess, "run"), patch.object(publish_db, "notify_indexnow"):
        assert publish_db.publish() is True
        with closing(connect(tmp / "yumori.db")) as db:
            old, = db.execute("SELECT pid FROM listing").fetchone()
            assert old
            db.execute("UPDATE listing SET title = 'Toner 200ml'")  # cambia la clave, como al aprobar una unión
            db.commit()
        assert publish_db.publish() is True
        with closing(connect(tmp / "yumori.db")) as db:
            new, = db.execute("SELECT pid FROM listing").fetchone()
            assert new != old and db.execute("SELECT old_id, new_id FROM product_alias").fetchall() == [(old, new)]


def test_failure_recording_ids_does_not_stop_the_upload():
    with setup(), patch.object(publish_db.subprocess, "run") as run, patch.object(publish_db, "notify_indexnow"), \
            patch("catalog.Catalog", side_effect=RuntimeError("x")):
        assert publish_db.publish() is True
        assert run.call_count == 2


def test_failed_upload_is_reported_not_raised_and_never_moves_the_db():
    error = subprocess.CalledProcessError(1, ["scp", "-i", "llave.pem", "ubuntu@203.0.113.7:x"], stderr="denied ubuntu@203.0.113.7 llave.pem")
    with setup() as tmp, patch.object(publish_db.subprocess, "run", side_effect=error) as run, patch.object(publish_db, "log") as log:
        assert publish_db.publish() is False
        assert run.call_count == 1  # el mv no se intenta si scp falló
        message = log.call_args.args[0]
        assert "denied" in message and not any(x in message for x in ("203.0.113.7", "llave.pem", "ubuntu"))


def test_empty_database_is_not_uploaded():
    with setup(listings=False), patch.object(publish_db.subprocess, "run") as run:
        assert publish_db.publish() is False
        run.assert_not_called()


def test_indexnow_lists_only_products_that_changed_that_day():
    with setup():  # save() anota el precio con la hora actual: su lastmod es hoy
        [url] = publish_db.changed_urls()
        assert url.startswith("https://yumori.cl/p/")
        assert publish_db.changed_urls(day="2030-01-01") == []


def test_indexnow_posts_the_public_key_and_never_raises():
    urls = ["https://yumori.cl/p/0123456789"]
    with setup(), patch.object(publish_db, "changed_urls", return_value=urls),             patch.object(publish_db.urllib.request, "urlopen") as urlopen, patch.object(publish_db, "log") as log:
        served = urlopen.return_value.__enter__.return_value
        served.read.return_value = b"otra-clave\n"  # el sitio todavía sirve otra clave: no se avisa
        publish_db.notify_indexnow()
        assert urlopen.call_count == 1 and "no se avisa" in log.call_args.args[0]
        served.read.return_value = publish_db.KEY_FILE.read_bytes()
        publish_db.notify_indexnow()
        assert urlopen.call_args_list[1].args[0].full_url == "https://yumori.cl/indexnow.txt"
        req = urlopen.call_args.args[0]
        body = json.loads(req.data)
        assert req.full_url == "https://api.indexnow.org/indexnow" and req.get_method() == "POST"
        assert body == {"host": "yumori.cl", "key": publish_db.KEY_FILE.read_text(encoding="ascii").strip(),
                        "keyLocation": "https://yumori.cl/indexnow.txt", "urlList": urls}
        assert req.get_header("User-agent").startswith("YumoriBot/")
        assert 8 <= len(body["key"]) <= 128 and body["key"].isalnum()  # formato que exige IndexNow
        urlopen.side_effect = OSError("caído")
        publish_db.notify_indexnow()  # no lanza: la base ya se publicó
        assert "indexnow: ERROR" in log.call_args.args[0]
        log.reset_mock()
        with patch.object(publish_db, "changed_urls", return_value=[]):
            publish_db.notify_indexnow()
        log.assert_not_called()


def test_publish_notifies_indexnow_after_uploading():
    with setup(), patch.object(publish_db.subprocess, "run"), patch.object(publish_db, "notify_indexnow") as notify:
        assert publish_db.publish() is True
        notify.assert_called_once()
