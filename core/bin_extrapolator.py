"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  BIN EXTRAPOLATOR — encontrar BINs reales variando dígitos (SUPER CC)     ║
║                                                                             ║
║  Dado un BIN base (p. ej. 400127), varía los últimos 1-3 dígitos y          ║
║  comprueba cuáles de esas variantes son BINs reales con su info pública:    ║
║                                                                             ║
║    400127 → 400120 … 400127 … 400129   (variar 1 dígito)                   ║
║                                                                             ║
║  Verificación en dos fuentes:                                               ║
║    · LOCAL: catálogo de bancos verificado (binlist.io, sin red)            ║
║    · LIVE:  API pública de binlist.net (sin key) para variantes nuevas     ║
║                                                                             ║
║  Resultado por variante: marca, tipo, banco, país, moneda y si es prepago. ║
║                                                                             ║
║  ⚠️  Información pública de identificación de emisores (ISO/IEC 7812).      ║
║  No se consulta ni verifica ninguna cuenta bancaria ni tarjeta real.        ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import json
import os
import random
import re
import time
import urllib.error
import urllib.request

from .cc_bins import get_issuer_by_bin, get_bank_info, get_issuer_info
from .cc_generator import format_cc

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(BASE, "..", "data", "bin_lookup_cache.json")

LIVE_API = "https://lookup.binlist.net/{bin6}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"


def _load_cache():
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_cache(cache):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        tmp = f"{CACHE_FILE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, CACHE_FILE)
    except OSError:
        pass


# ─── Generación de variantes ─────────────────────────────────────────────────

def generate_variants(base_bin: str, digits: int = 1) -> list:
    """
    Genera todas las variantes del BIN variando los últimos `digits` dígitos.

    Soporta BINs de 6 u 8 dígitos.

    base_bin = '400127' (6), digits=1 → 400120..400129
    base_bin = '400127' (6), digits=2 → 400100..400199  (los 2 últimos varían)
    base_bin = '40012700' (8), digits=2 → 40012700..40012799 (últimas 2 filas)
    base_bin = '40012700' (8), digits=4 → 40012000..40012999 (últimas 4 filas)
    """
    d = re.sub(r"\D", "", str(base_bin))
    if len(d) < 6:
        raise ValueError(f"«{base_bin}» necesita al menos 6 dígitos (BIN).")
    bin_len = 8 if len(d) >= 8 else 6
    base = d[:bin_len]
    # Para BIN de 6: variar 1-5 (típico 1-2). Para BIN de 8: variar 1-6 (típico 2-4).
    max_digits = bin_len - 1
    digits = max(1, min(int(digits), max_digits))
    prefix = base[:bin_len - digits]
    count = 10 ** digits
    return [prefix + str(i).zfill(digits) for i in range(count)]


def bin_length(base_bin: str) -> int:
    """Devuelve 8 si el BIN tiene 8 dígitos, 6 en caso contrario."""
    d = re.sub(r"\D", "", str(base_bin))
    return 8 if len(d) >= 8 else 6


# ─── Verificación local (catálogo verificado, sin red) ───────────────────────

def check_local(bin6: str) -> dict:
    """Busca un BIN (6 u 8 dígitos) en el catálogo local verificado (binlist.io)."""
    bank_info = get_bank_info(bin6)
    if not bank_info:
        return None
    issuer = get_issuer_info(bank_info["issuer"])
    return {
        "found": True,
        "source": "local",
        "bin": bin6,
        "issuer": bank_info["issuer"],
        "issuer_name": issuer["name"] if issuer else bank_info["issuer"],
        "type": bank_info["card_type"],
        "bank_name": bank_info["bank_name"],
        "country": bank_info["country"],
        "country_name": bank_info["country_name"],
        "level": bank_info.get("level"),
        "prepaid": bank_info["card_type"] == "prepaid",
    }


# ─── Verificación en vivo (binlist.net, sin key) ─────────────────────────────

def check_live(bin6: str, timeout: float = 15) -> dict:
    """Consulta binlist.net (API pública, sin key). Devuelve dict o None."""
    cache = _load_cache()
    if bin6 in cache:
        cached = cache[bin6]
        if cached is not None:
            cached = dict(cached)
            cached["source"] = "cache"
            return cached
        return None
    try:
        url = LIVE_API.format(bin6=bin6)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
    except (urllib.error.HTTPError, urllib.error.URLError, OSError,
            json.JSONDecodeError, ValueError):
        cache[bin6] = None
        _save_cache(cache)
        return None

    bank = data.get("bank") or {}
    country = data.get("country") or {}
    result = {
        "found": True,
        "source": "live",
        "bin": bin6,
        "issuer": data.get("scheme"),
        "issuer_name": (data.get("scheme") or "").title(),
        "type": data.get("type"),
        "bank_name": bank.get("name", ""),
        "country": country.get("alpha2", ""),
        "country_name": country.get("name", ""),
        "level": data.get("brand"),
        "prepaid": bool(data.get("prepaid")),
        "currency": country.get("currency", ""),
    }
    # Normalizar marca con nuestra detección
    detected = get_issuer_by_bin(bin6)
    if not detected and len(bin6) >= 8:
        detected = get_issuer_by_bin(bin6[:6])
    if detected:
        info = get_issuer_info(detected)
        result["issuer"] = detected
        result["issuer_name"] = info["name"] if info else detected
    cache[bin6] = result
    _save_cache(cache)
    return result


# ─── Extrapolación completa ──────────────────────────────────────────────────

def extrapolate_bins(base_bin: str, digits: int = 1, live: bool = True,
                     delay: float = 0.4, max_live: int = 100,
                     timeout: float = 15) -> dict:
    """
    Extrapola un BIN: genera variantes y comprueba cuáles son BINs reales.

    Args:
        base_bin: BIN semilla (6 dígitos)
        digits: cuántos últimos dígitos variar (1-3)
        live: consultar binlist.net en vivo para variantes no locales
        delay: segundos entre consultas en vivo (respetar el servicio)
        max_live: tope de consultas en vivo por ejecución
        timeout: timeout HTTP por consulta

    Returns:
        dict con { bin, total, found_count, found, checked, errores }
    """
    variants = generate_variants(base_bin, digits)
    found = []
    checked = []
    live_calls = 0
    errors = []

    # Pasar 1: catálogo local (instantáneo, sin red)
    for bin6 in variants:
        res = check_local(bin6)
        if res:
            res["checked"] = True
            found.append(res)
            checked.append(res)
        else:
            checked.append({"bin": bin6, "found": False, "source": None, "checked": False})

    # Pasar 2: en vivo para las que no están en local
    if live:
        for entry in checked:
            if entry["found"] or entry.get("checked"):
                continue
            if live_calls >= max_live:
                errors.append(f"Tope de consultas en vivo alcanzado ({max_live}).")
                break
            live_calls += 1
            res = check_live(entry["bin"], timeout)
            if res:
                res["checked"] = True
                entry.update(res)
                found.append(res)
            else:
                entry["checked"] = True
            if delay > 0:
                time.sleep(delay)

    # Ordenar: encontrados primero, luego por BIN
    found.sort(key=lambda x: x["bin"])
    checked.sort(key=lambda x: (not x.get("found"), x["bin"]))

    return {
        "bin": re.sub(r"\D", "", str(base_bin))[:6],
        "digits": digits,
        "total": len(variants),
        "found_count": len(found),
        "found": found,
        "checked": checked,
        "live_calls": live_calls,
        "errors": errors,
        "seed_variants": variants,
    }
