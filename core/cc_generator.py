"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  CC GENERATOR — Credit Card Generator + Luhn (SUPER CC)                     ║
║                                                                             ║
║  Genera números de tarjeta que PASAN la validación Luhn (ISO/IEC 7812).    ║
║  Con BINs reales de referencia pública y extrapolación de bloques.          ║
║                                                                             ║
║  ⚠️  PROPÓSITO: testing, sandbox y educación. Los números generados son     ║
║  sintéticos (Luhn-válidos) y NO corresponden a cuentas bancarias reales.    ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import random
from datetime import datetime
from typing import Optional, List

from .cc_bins import (
    get_issuer_info,
    get_prefix_for_issuer,
    get_bin_for_bank,
    get_random_issuer,
    get_random_bank,
    get_issuer_by_bin,
    get_bank_info,
    BANK_NAMES,
)


# ─── LUHN ALGORITHM ─────────────────────────────────────────────────────────

def luhn_checksum(card_number: str) -> int:
    """
    Calcula el dígito verificador Luhn para un número SIN check digit.

    Algoritmo (mod 10):
      1. De derecha a izquierda, duplicar cada segundo dígito
      2. Si al duplicar es > 9, restar 9
      3. Sumar todos los dígitos
      4. El check digit es (10 - suma % 10) % 10
    """
    digits = [int(d) for d in card_number]
    digits.reverse()
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 0:  # segundo dígito desde la derecha (1-indexado: posiciones impares)
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - (total % 10)) % 10


def validate_luhn(card_number: str) -> bool:
    """Valida un número de tarjeta completo con el algoritmo Luhn."""
    clean = "".join(c for c in str(card_number) if c.isdigit())
    if len(clean) < 2:
        return False
    check_digit = int(clean[-1])
    body = clean[:-1]
    return luhn_checksum(body) == check_digit


def complete_with_luhn(body: str) -> str:
    """Añade el dígito Luhn al cuerpo y devuelve el número completo."""
    return body + str(luhn_checksum(body))


def format_cc(card_number: str) -> str:
    """Formatea un número en grupos de 4 ('4111 1111 1111 1111')."""
    clean = "".join(c for c in str(card_number) if c.isdigit())
    return " ".join(clean[i:i + 4] for i in range(0, len(clean), 4))


# ─── GENERACIÓN ALEATORIA ────────────────────────────────────────────────────

def generate_cc(
    issuer: Optional[str] = None,
    bank: Optional[str] = None,
    bin_prefix: Optional[str] = None,
    card_type: Optional[str] = None,
    include_details: bool = True,
) -> dict:
    """
    Genera una tarjeta Luhn-válida.

    Args:
        issuer: red ('visa', 'mastercard', 'amex', 'discover', 'jcb', 'diners', 'unionpay')
        bank: código de banco ('chase', 'bofa', ...)
        bin_prefix: BIN personalizado (p. ej. '414720'). Prioridad sobre issuer/bank.
        card_type: 'credit' | 'debit' | 'prepaid'
        include_details: incluir CVV, expiración e info del emisor

    Returns:
        dict con los datos de la tarjeta
    """
    if not issuer:
        issuer = get_random_issuer()
    issuer = issuer.lower()

    issuer_info = get_issuer_info(issuer)
    if not issuer_info:
        issuer = "visa"
        issuer_info = get_issuer_info("visa")

    card_length = random.choice(issuer_info["lengths"]) if issuer_info["lengths"] else issuer_info["length"]
    cvv_length = issuer_info["cvv_length"]

    if bin_prefix:
        bin_str = "".join(c for c in str(bin_prefix) if c.isdigit())[:6].zfill(6)
        detected = get_issuer_by_bin(bin_str)
        if detected:
            issuer = detected
            issuer_info = get_issuer_info(issuer)
            card_length = random.choice(issuer_info["lengths"])
            cvv_length = issuer_info["cvv_length"]
    elif bank:
        bin_str = get_bin_for_bank(issuer, bank, card_type)
    else:
        bin_str = get_bin_for_bank(issuer)

    account_length = card_length - len(bin_str) - 1
    account = "".join(str(random.randint(0, 9)) for _ in range(account_length))
    body = bin_str + account
    full_number = complete_with_luhn(body)

    result = {
        "cc": full_number,
        "cc_formatted": format_cc(full_number),
        "bin": bin_str,
        "issuer": issuer,
        "issuer_name": issuer_info["name"],
        "length": card_length,
        "luhn_valid": validate_luhn(full_number),
    }

    if include_details:
        now = datetime.now()
        exp_years = random.randint(1, 5)
        exp_month = random.randint(1, 12)
        exp_year = (now.year + exp_years) % 100
        result["expiry"] = f"{exp_month:02d}/{exp_year:02d}"
        result["expiry_full"] = f"{exp_year + 2000:04d}-{exp_month:02d}"
        cvv = "".join(str(random.randint(0, 9)) for _ in range(cvv_length))
        result["cvv"] = cvv
        result["cvv_length"] = cvv_length
        # Información del banco: por BIN detectado, por código o genérica
        bank_info = get_bank_info(bin_str)
        if bank_info:
            result["bank"] = bank_info["bank_code"]
            result["bank_name"] = bank_info["bank_name"]
            result["country"] = bank_info["country"]
            result["country_name"] = bank_info["country_name"]
            result["card_type"] = bank_info["card_type"]
            if bank_info.get("level"):
                result["level"] = bank_info["level"]
        elif bank:
            result["bank"] = bank
            result["bank_name"] = BANK_NAMES.get(bank, bank)
            result["card_type"] = card_type or "credit"
        else:
            result["card_type"] = card_type or "credit"

    return result


def generate_cc_batch(
    count: int = 10,
    issuer: Optional[str] = None,
    bank: Optional[str] = None,
    bin_prefix: Optional[str] = None,
    card_type: Optional[str] = None,
    unique: bool = True,
) -> List[dict]:
    """Genera varias tarjetas Luhn-válidas únicas (lista en memoria)."""
    return list(generate_cc_stream(count, issuer, bank, bin_prefix, card_type, unique))


def generate_cc_stream(
    count: int = 10,
    issuer: Optional[str] = None,
    bank: Optional[str] = None,
    bin_prefix: Optional[str] = None,
    card_type: Optional[str] = None,
    unique: bool = True,
):
    """Generador (yield) de tarjetas Luhn-válidas — permite MILLONES sin
    acumular en memoria. Ideal para lotes grandes con auto-guardado."""
    seen = set()
    made = 0
    max_attempts = count * 50
    attempts = 0
    while made < count and attempts < max_attempts:
        attempts += 1
        card = generate_cc(issuer=issuer, bank=bank, bin_prefix=bin_prefix,
                           card_type=card_type)
        if unique:
            if card["cc"] in seen:
                continue
            seen.add(card["cc"])
        yield card
        made += 1


# ─── EXPLICACIÓN LUHN (educativa) ────────────────────────────────────────────

def explain_luhn(card_number: str) -> dict:
    """
    Explica paso a paso cómo funciona la validación Luhn de un número.
    Útil para UI educativa.
    """
    clean = "".join(c for c in str(card_number) if c.isdigit())
    if len(clean) < 2:
        return {"valid": False, "error": "Número demasiado corto"}

    digits = [int(d) for d in clean]
    check_digit = digits[-1]
    body_digits = digits[:-1]
    reversed_body = list(reversed(body_digits))

    steps = []
    total = 0
    for i, d in enumerate(reversed_body):
        if i % 2 == 0:
            doubled = d * 2
            adjusted = doubled - 9 if doubled > 9 else doubled
            steps.append({
                "position": len(body_digits) - i,
                "digit": d,
                "action": f"×2 = {doubled}",
                "adjusted": adjusted,
            })
            total += adjusted
        else:
            steps.append({
                "position": len(body_digits) - i,
                "digit": d,
                "action": "sin cambio",
                "adjusted": d,
            })
            total += d

    body_str = "".join(str(d) for d in body_digits)
    expected_check = luhn_checksum(body_str)
    valid = expected_check == check_digit

    return {
        "card_number": clean,
        "formatted": format_cc(clean),
        "body": body_str,
        "check_digit": check_digit,
        "expected_check_digit": expected_check,
        "sum": total,
        "sum_mod_10": total % 10,
        "valid": valid,
        "steps": steps,
        "steps_count": len(steps),
    }
