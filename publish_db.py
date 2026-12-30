"""Sube la base a la EC2 tras un scraping completo (ver docs/operations/docker-ec2.md).

Uso: python publish_db.py     (también lo llama scrape.py al terminar una corrida completa)

Solo corre si existe data/publish.json (git no lo guarda; activa la subida en ESE PC y en ningún otro):
    {"host": "<IP elástica>", "user": "ubuntu", "key": "C:\\\\ruta\\\\llave.pem", "remote_dir": "yumori/data"}
`remote_dir` es relativo al home del usuario y es opcional. El sitio no necesita reinicio: Catalog recarga solo al cambiar el archivo.
Después avisa a IndexNow (Bing, Yandex, Seznam…) las fichas que cambiaron hoy.
"""
import json
import sqlite3
import subprocess
import sys
import urllib.request
from contextlib import closing
from datetime import datetime
from pathlib import Path

from db import DB, connect
from scrapers.http import UA, log

CONFIG = DB.parent / "publish.json"
COPY = DB.parent / "yumori-subir.db"
SSH = ["-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30", "-o", "StrictHostKeyChecking=accept-new"]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # con pythonw no debe abrirse una consola por cada comando
SITE = "https://yumori.cl"
INDEXNOW = "https://api.indexnow.org/indexnow"
KEY_FILE = Path(__file__).resolve().parent / "frontend" / "public" / "indexnow.txt"  # Next la sirve en SITE/indexnow.txt: es pública por diseño


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=1800, creationflags=NO_WINDOW)


def snapshot():
    """Copia consistente de la base (backup de SQLite) y comprobación de que no está vacía ni dañada."""
    COPY.unlink(missing_ok=True)
    src, dst = sqlite3.connect(DB), sqlite3.connect(COPY)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or not dst.execute("SELECT COUNT(*) FROM listing").fetchone()[0]:
            raise RuntimeError("la copia está dañada o vacía")
    finally:
        dst.close(); src.close()


def record_ids():
    """Anota en la base local los ids que se van a publicar (listing.pid y alias). El servidor anota los suyos en su copia, que la próxima subida
    reemplaza: sin esto, un producto nuevo que después se une a otro deja su enlace en 404. Nunca lanza: es mejor publicar sin alias que no publicar."""
    try:
        from catalog import Catalog  # tardío, como en changed_urls
        with closing(connect(DB)) as db:
            if not Catalog(db).synced:
                log("publicar: no se pudieron anotar los ids (base ocupada)")
    except Exception as e:
        log(f"publicar: ERROR al anotar los ids: {e!r}"[:300])


def publish():
    """-> True si la base quedó subida; None si no está configurado; False si falló (nunca lanza: no debe romper el scraping)."""
    if not CONFIG.exists():
        return None
    cfg = {}
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        target = f"{cfg['user']}@{cfg['host']}"
        remote = cfg.get("remote_dir", "yumori/data").strip("/")
        opts = ["-i", cfg["key"], *SSH]
        record_ids()
        snapshot()
        run(["scp", "-C", *opts, str(COPY), f"{target}:{remote}/yumori.db.nueva"])
        # Se guarda la versión anterior (una sola) por si una corrida mala llega a publicarse; mv en la misma carpeta es atómico.
        run(["ssh", *opts, target, f"cp -p {remote}/yumori.db {remote}/yumori.db.anterior; mv {remote}/yumori.db.nueva {remote}/yumori.db"])
        log("publicar: base subida")
        notify_indexnow()
        return True
    except Exception as e:
        text = (getattr(e, "stderr", "") or str(e)).strip()
        for secret, mask in ((cfg.get("key"), "<llave>"), (cfg.get("host"), "<host>"), (cfg.get("user"), "<usuario>")):
            if secret:  # el log no debe guardar la IP del servidor, el usuario ni la ruta de la llave
                text = text.replace(str(secret), mask)
        log(f"publicar: ERROR {text}"[:300])
        return False
    finally:
        COPY.unlink(missing_ok=True)


def changed_urls(day=None):
    """Fichas del sitemap cuyo lastmod es hoy (cambió su precio, stock o precio tachado): lo único que vale la pena avisar.
    shortcut: una corrida que cruza la medianoche no avisa lo que cambió antes de las 00:00; la programada parte a las 07:00."""
    import api  # tardío: cargar el catálogo solo cuando de verdad se publicó
    from catalog import Catalog
    day = day or datetime.now().strftime("%Y-%m-%d")
    with closing(sqlite3.connect(DB)) as db:
        cat = Catalog(db, sync=False)
    return [f"{SITE}/p/{p['id']}" for p in api.sitemap_products(cat, DB) if p["lastmod"] == day]


def notify_indexnow():
    """Avisa a IndexNow las fichas que cambiaron hoy (hasta 10.000, el máximo por envío). Nunca lanza: la base ya está publicada."""
    try:
        urls = changed_urls()
        if not urls:
            return
        key = KEY_FILE.read_text(encoding="ascii").strip()
        # Avisar con una clave que el sitio aún no sirve la quema: Bing la marca inválida y no vuelve a verificarla (pasó el 2026-12-07).
        with urllib.request.urlopen(urllib.request.Request(f"{SITE}/indexnow.txt", headers={"User-Agent": UA}), timeout=30) as r:
            if r.read().decode("ascii", "replace").strip() != key:
                log("indexnow: el sitio aún no sirve la clave local (falta desplegar); no se avisa")
                return
        body = {"host": SITE.removeprefix("https://"), "key": key,
                "keyLocation": f"{SITE}/indexnow.txt", "urlList": urls[:10_000]}
        req = urllib.request.Request(INDEXNOW, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            log(f"indexnow: {len(body['urlList'])} fichas avisadas (HTTP {r.status})")
    except Exception as e:
        log(f"indexnow: ERROR {e!r}"[:300])


if __name__ == "__main__":
    sys.exit(0 if publish() is not False else 1)
