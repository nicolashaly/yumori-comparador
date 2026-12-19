"""Dólar observado: mindicador.cl y, si falla, la API de la CMF (solo si existe data/cmf_key.txt con la API key)."""
from datetime import date as Date, timedelta
from urllib.parse import quote

from db import DB
from scrapers.http import get, log

CMF_KEY = DB.parent / "cmf_key.txt"  # fuera de git, como data/publish.json


def fx_from(data):
    """Respuesta de mindicador.cl -> (fecha 'YYYY-MM-DD', pesos por dólar)."""
    last = data["serie"][0]
    return last["fecha"][:10], float(last["valor"])


def fx_from_cmf(data):
    """Respuesta de la CMF -> (fecha 'YYYY-MM-DD', pesos por dólar). El valor viene con formato chileno: '1.035,90'."""
    last = data["Dolares"][0]
    return last["Fecha"][:10], float(last["Valor"].replace(".", "").replace(",", "."))


def fetch_fx():
    try:
        return fx_from(get("https://mindicador.cl/api/dolar"))
    except Exception as first:
        if not CMF_KEY.exists():
            raise
        key = CMF_KEY.read_text(encoding="ascii").strip()
        try:
            fx = fx_from_cmf(get(f"https://api.cmfchile.cl/api-sbifv3/recursos_api/dolar?apikey={quote(key)}&formato=json"))
        except Exception as e:  # la clave no debe llegar al registro
            raise RuntimeError(f"mindicador: {first}; CMF: {str(e).replace(quote(key), '<clave>').replace(key, '<clave>')}") from None
        log(f"dólar: mindicador falló ({first}), se usa la CMF")
        return fx


def update_fx(db):
    date, usd = fetch_fx()
    if not 300 < usd < 3000:  # un formato mal leído (p. ej. 103590) inflaría todos los precios estimados
        raise ValueError(f"dólar fuera de rango: {usd}")
    day = Date.fromisoformat(date)
    if not Date.today() - timedelta(days=10) <= day <= Date.today():  # una fecha futura quedaría para siempre como "el último dólar"
        raise ValueError(f"fecha del dólar fuera de rango: {date}")
    date = day.isoformat()  # fromisoformat también acepta '20261208': se guarda siempre AAAA-MM-DD, que es lo que ordena el catálogo
    db.execute("INSERT OR REPLACE INTO fx VALUES(?,?)", (date, usd))
    db.commit()
    return date, usd
