"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  EXTRAPOLATOR — Extrapolador de BINs (SUPER CC)                            ║
║                                                                             ║
║  Dada una semilla (número de tarjeta completo o un BIN), genera la         ║
║  SECUENCIA del bloque de ese BIN con dígito Luhn recalculado en cada uno:   ║
║                                                                             ║
║    4147201234567890  →  4147201234567891  →  4147201234567892  →  ...      ║
║                                                                             ║
║  Modos:                                                                     ║
║    · seq     — secuencial desde la semilla (…0000 → …0001 → …0002)         ║
║    · random  — aleatorio dentro del bloque del BIN                         ║
║    · range   — enumerar un rango de cuenta concreto (--from/--to)          ║
║                                                                             ║
║  ⚠️  Números sintéticos Luhn-válidos para testing/sandbox/educación.        ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import random
from datetime import datetime
from typing import Optional, List

from .cc_bins import (
    get_issuer_by_bin,
    get_issuer_info,
    BANK_NAMES,
    get_bank_info,
)
from .cc_generator import luhn_checksum, validate_luhn, format_cc

MAX_RANGE = 2_000_000  # tope de seguridad para modo range


def _digits(s) -> str:
    return "".join(c for c in str(s) if c.isdigit())


def _card_details(bin_str: str, full: str) -> dict:
    """Añade detalles (CVV, expiración, banco, marca) a un número extrapolado."""
    issuer = get_issuer_by_bin(bin_str) or "visa"
    info = get_issuer_info(issuer)
    bank_info = get_bank_info(bin_str)
    now = datetime.now()
    exp_years = random.randint(1, 5)
    exp_month = random.randint(1, 12)
    exp_year = (now.year + exp_years) % 100
    cvv = "".join(str(random.randint(0, 9)) for _ in range(info["cvv_length"]))
    result = {
        "cc": full,
        "cc_formatted": format_cc(full),
        "bin": bin_str,
        "issuer": issuer,
        "issuer_name": info["name"],
        "length": len(full),
        "luhn_valid": True,
        "expiry": f"{exp_month:02d}/{exp_year:02d}",
        "expiry_full": f"{exp_year + 2000:04d}-{exp_month:02d}",
        "cvv": cvv,
        "cvv_length": info["cvv_length"],
        "card_type": "credit",
    }
    if bank_info:
        result["bank"] = bank_info["bank_code"]
        result["bank_name"] = bank_info["bank_name"]
        result["country"] = bank_info["country"]
        result["country_name"] = bank_info["country_name"]
        result["card_type"] = bank_info["card_type"]
        if bank_info.get("level"):
            result["level"] = bank_info["level"]
    return result


def parse_seed(seed: str) -> dict:
    """
    Analiza una semilla: número de tarjeta completo o BIN.
    Devuelve { bin, length, account_start, issuer, is_full }.
    """
    d = _digits(seed)
    if len(d) < 6:
        raise ValueError(f"Semilla inválida: «{seed}» necesita al menos 6 dígitos (BIN).")

    issuer = get_issuer_by_bin(d) or "visa"
    info = get_issuer_info(issuer)

    if len(d) == 6:
        # Semilla = solo BIN → la cuenta arranca en 0, longitud por defecto de la marca
        bin_str = d
        length = info["length"]
        is_full = False
    else:
        # Semilla = número completo (o parcial más largo que el BIN)
        is_full = len(d) == info["length"] or len(d) in info["lengths"]
        bin_str = d[:6]
        # La longitud objetivo: la de la semilla si coincide con una válida de la marca,
        # si no, la longitud por defecto de la marca.
        length = len(d) if (len(d) in info["lengths"]) else info["length"]

    account_len = length - len(bin_str) - 1  # -1 por el check digit
    if is_full and len(d) >= length:
        account_start = int(d[len(bin_str):length - 1] or 0)
    else:
        account_start = 0

    return {
        "bin": bin_str,
        "length": length,
        "account_len": account_len,
        "account_start": account_start,
        "issuer": issuer,
        "is_full": is_full,
        "seed_digits": d,
    }


def _account_to_body(bin_str: str, account: int, account_len: int) -> str:
    """Convierte el valor de cuenta a dígitos (con ceros a la izquierda) + BIN."""
    return bin_str + str(account).zfill(account_len)


def extrapolate_seq(seed: str, count: int, step: int = 1) -> List[dict]:
    """Secuencial: desde la semilla, genera count números consecutivos del bloque."""
    info = parse_seed(seed)
    bin_str = info["bin"]
    account_len = info["account_len"]
    base = info["account_start"]
    # Si la semilla era un número completo, verificamos su Luhn; si no, avisamos.
    if info["is_full"]:
        d = info["seed_digits"]
        if len(d) == info["length"] and not validate_luhn(d):
            # La semilla no pasa Luhn: usamos su cuerpo igual (extrapolamos del bloque)
            pass

    out = []
    for i in range(count):
        account = base + i * step
        if account >= 10 ** account_len:
            break  # fin del bloque
        body = _account_to_body(bin_str, account, account_len)
        full = body + str(luhn_checksum(body))
        out.append(_card_details(bin_str, full))
    return out


def extrapolate_random(seed: str, count: int) -> List[dict]:
    """Aleatorio: count números aleatorios Luhn-válidos dentro del bloque del BIN."""
    info = parse_seed(seed)
    bin_str = info["bin"]
    account_len = info["account_len"]
    out, seen = [], set()
    max_account = 10 ** account_len
    max_attempts = count * 50
    attempts = 0
    while len(out) < count and attempts < max_attempts:
        attempts += 1
        account = random.randint(0, max_account - 1)
        if account in seen:
            continue
        seen.add(account)
        body = _account_to_body(bin_str, account, account_len)
        full = body + str(luhn_checksum(body))
        out.append(_card_details(bin_str, full))
    return out


def extrapolate_range(seed: str, from_account: int, to_account: int) -> List[dict]:
    """Rango: enumera todas las cuentas del bloque entre from_account y to_account (inclusive)."""
    if to_account < from_account:
        raise ValueError("--to debe ser mayor o igual que --from")
    total = to_account - from_account + 1
    if total > MAX_RANGE:
        raise ValueError(f"El rango pedido ({total}) supera el tope de seguridad ({MAX_RANGE})."
                         " Reduce el rango o usa modo random.")
    info = parse_seed(seed)
    bin_str = info["bin"]
    account_len = info["account_len"]
    max_account = 10 ** account_len
    out = []
    for account in range(from_account, min(to_account, max_account - 1) + 1):
        body = _account_to_body(bin_str, account, account_len)
        full = body + str(luhn_checksum(body))
        out.append(_card_details(bin_str, full))
    return out


def extrapolate(seed: str, count: int = 20, mode: str = "seq",
                from_account: Optional[int] = None, to_account: Optional[int] = None,
                step: int = 1) -> List[dict]:
    """
    Punto de entrada único del extrapolador (devuelve lista en memoria).

    Args:
        seed: BIN o número de tarjeta completo
        count: cuántos generar (modos seq/random)
        mode: 'seq' | 'random' | 'range'
        from_account/to_account: solo modo range
        step: incremento (modo seq)
    """
    return list(extrapolate_stream(seed, count, mode, from_account, to_account, step))


def extrapolate_stream(seed: str, count: int = 20, mode: str = "seq",
                      from_account: Optional[int] = None, to_account: Optional[int] = None,
                      step: int = 1):
    """Generador (yield) del extrapolador — permite MILLONES de números sin
    acumular en memoria. Modos: seq (secuencial), random, range."""
    mode = mode.lower()
    if mode == "range":
        if from_account is None or to_account is None:
            raise ValueError("Modo range requiere --from y --to.")
        info = parse_seed(seed)
        bin_str = info["bin"]
        account_len = info["account_len"]
        max_account = 10 ** account_len
        for account in range(from_account, min(to_account, max_account - 1) + 1):
            body = _account_to_body(bin_str, account, account_len)
            full = body + str(luhn_checksum(body))
            yield _card_details(bin_str, full)
        return
    if mode == "random":
        info = parse_seed(seed)
        bin_str = info["bin"]
        account_len = info["account_len"]
        max_account = 10 ** account_len
        seen = set()
        made = 0
        max_attempts = count * 50
        attempts = 0
        while made < count and attempts < max_attempts:
            attempts += 1
            account = random.randint(0, max_account - 1)
            if account in seen:
                continue
            seen.add(account)
            body = _account_to_body(bin_str, account, account_len)
            full = body + str(luhn_checksum(body))
            yield _card_details(bin_str, full)
            made += 1
        return
    # seq
    info = parse_seed(seed)
    bin_str = info["bin"]
    account_len = info["account_len"]
    base = info["account_start"]
    for i in range(count):
        account = base + i * step
        if account >= 10 ** account_len:
            break
        body = _account_to_body(bin_str, account, account_len)
        full = body + str(luhn_checksum(body))
        yield _card_details(bin_str, full)
