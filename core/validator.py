"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  VALIDATOR — Validador y analizador de tarjetas/BINs (SUPER CC)            ║
║                                                                             ║
║  · analyze:        marca, banco, país, tipo, longitud — a partir de un BIN  ║
║  · validate_card:  reglas MÚLTIPLES (Luhn + marca + longitud + check +     ║
║                    test-cards conocidas + patrones sospechosos)            ║
║  · validate_batch: lote con estadísticas (válidos, por marca, tasas)       ║
║  · bin_probabilities: matemáticas REALES del bloque (combinaciones, %      ║
║                    Luhn, probabilidad de colisión con cuentas reales)      ║
║                                                                             ║
║  ⚠️  Los números generados son SINTÉTICOS. La probabilidad de que uno      ║
║  coincida con una cuenta bancaria real es esencialmente cero — la          ║
║  verificación "¿está en fugas?" no aplica a datos generados.               ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import re

from .cc_bins import (
    get_issuer_by_bin,
    get_issuer_info,
    get_bank_info,
    COUNTRY_NAMES,
)
from .cc_generator import validate_luhn, format_cc, explain_luhn


def _digits(s) -> str:
    return "".join(c for c in str(s) if c.isdigit())


def analyze_bin(bin_str: str) -> dict:
    """
    Analiza un BIN o número de tarjeta: detecta marca, banco, país, tipo y
    longitudes válidas. No requiere red (base local de referencia pública).
    """
    d = _digits(bin_str)
    if len(d) < 6:
        return {"valid": False, "error": "Se necesitan al menos 6 dígitos (BIN)."}

    bin_len = 8 if len(d) >= 8 else 6
    bin_part = d[:bin_len]
    issuer = get_issuer_by_bin(d)
    info = get_issuer_info(issuer) if issuer else None
    bank_info = get_bank_info(d)

    result = {
        "valid": True,
        "bin": bin_part,
        "bin_length": bin_len,
        "input": d,
        "issuer": issuer,
        "issuer_name": info["name"] if info else "Desconocido",
        "lengths_valid": info["lengths"] if info else [],
        "cvv_length": info["cvv_length"] if info else 3,
    }

    if bank_info:
        result["bank_code"] = bank_info["bank_code"]
        result["bank_name"] = bank_info["bank_name"]
        result["country"] = bank_info["country"]
        result["country_name"] = bank_info["country_name"]
        result["card_type"] = bank_info["card_type"]
        result["level"] = bank_info.get("level")
    else:
        result["bank_name"] = "No en base local (BIN genérico de la marca)"
        result["country"] = ""
        result["country_name"] = ""
        result["card_type"] = ""
        result["level"] = None

    # Si es un número completo, validar Luhn
    if len(d) >= 13:
        result["luhn_valid"] = validate_luhn(d)
        result["formatted"] = format_cc(d)
        if info and len(d) in info["lengths"]:
            result["length_ok"] = True
        else:
            result["length_ok"] = False
            result["length_note"] = (f"La marca {info['name'] if info else '?'} "
                                     f"suele usar {info['lengths'] if info else '?'} dígitos, "
                                     f"este número tiene {len(d)}.")

    return result


def analyze_card(card_number: str) -> dict:
    """Analiza un número de tarjeta completo (BIN + Luhn + marca)."""
    d = _digits(card_number)
    if len(d) < 13:
        return {"valid": False, "error": "Número de tarjeta demasiado corto."}
    result = analyze_bin(d)
    result["explanation"] = explain_luhn(d)
    return result


# ─── Tarjetas de prueba públicas (Stripe / documentación oficial) ────────────
KNOWN_TEST_CARDS = {
    "4242424242424242": "Visa de prueba (Stripe)",
    "4000056655665556": "Visa débito de prueba (Stripe)",
    "5555555555554444": "Mastercard de prueba (Stripe)",
    "2223003122003222": "Mastercard 2-series de prueba (Stripe)",
    "378282246310005": "Amex de prueba (Stripe)",
    "6011111111111117": "Discover de prueba (Stripe)",
    "30569309025904": "Diners de prueba (Stripe)",
    "3566002020360505": "JCB de prueba (Stripe)",
    "3530111333300000": "JCB de prueba (Stripe)",
    "4111111111111111": "Visa de prueba (común)",
    "4007000000027": "Visa de prueba (común)",
}

# ─── Ejemplos de referencia de Wikipedia / estándares ─────────────────────────
# Números citados en artículos públicos (Luhn algorithm, Payment card number)
# para verificación educativa — nunca son cuentas reales.
REFERENCE_EXAMPLES = {
    "79927398713": "Ejemplo del artículo Luhn (Wikipedia)",
    "49927398716": "Ejemplo válido del artículo Luhn (Wikipedia)",
    "49927398717": "Ejemplo inválido del artículo Luhn (Wikipedia)",
    "1234567812345678": "Ejemplo ISO/IEC 7812 (Payment card number)",
    "1234567812345670": "Ejemplo de longitud (Payment card number)",
}


def _suspicious_pattern(d: str):
    """Detecta patrones obviamente no reales (todo igual, secuencial, repetido)."""
    if len(set(d)) == 1:
        return "todos los dígitos iguales"
    if all(int(d[i]) == (int(d[0]) + i) % 10 for i in range(len(d))):
        return "dígitos en secuencia ascendente"
    if d[:4] == d[4:8] == d[8:12] == d[12:16] and len(d) >= 12:
        return "bloque de 4 repetido"
    if len(d) >= 8 and d[:4] == d[-4:]:
        return "inicio = final (patrón repetido)"
    return None


def validate_card(card_number: str) -> dict:
    """
    Valida un número de tarjeta con REGLAS MÚLTIPLES.

    Reglas: Luhn · marca detectable · longitud válida para la marca ·
    check digit correcto · tarjeta de prueba conocida · patrones sospechosos.

    Devuelve dict con cada regla, una puntuación 0-100 y un veredicto.
    """
    d = _digits(card_number)
    if len(d) < 13:
        return {
            "valid": False, "card_number": d, "formatted": format_cc(d),
            "error": "Número demasiado corto (mín. 13 dígitos).",
            "score": 0, "verdict": "inválido",
        }

    issuer = get_issuer_by_bin(d)
    info = get_issuer_info(issuer) if issuer else None
    bank_info = get_bank_info(d[:6])

    rules = {}

    # Regla 1: Luhn
    rules["luhn"] = validate_luhn(d)

    # Regla 2: marca detectable
    rules["brand_ok"] = issuer is not None
    brand_name = info["name"] if info else "Desconocido"

    # Regla 3: longitud válida para la marca
    rules["length_ok"] = bool(info and len(d) in info["lengths"])
    if not rules["length_ok"] and info:
        rules["length_note"] = (f"{brand_name} suele usar {info['lengths']} dígitos, "
                                f"este tiene {len(d)}.")

    # Regla 4: check digit correcto (recalculado)
    rules["check_digit_ok"] = validate_luhn(d)  # = Luhn, pero explícito para UI
    body = d[:-1]
    from .cc_generator import luhn_checksum
    rules["check_expected"] = luhn_checksum(body)
    rules["check_present"] = int(d[-1])

    # Regla 5: tarjeta de prueba conocida
    rules["known_test"] = KNOWN_TEST_CARDS.get(d)

    # Regla 5b: ejemplo de referencia (Wikipedia/estándares)
    rules["reference"] = REFERENCE_EXAMPLES.get(d)

    # Regla 6: patrón sospechoso
    rules["suspicious"] = _suspicious_pattern(d)

    # Regla 7: BIN real del catálogo (banco verificado, más 'certero')
    rules["real_bin"] = bank_info is not None
    rules["real_bin_note"] = ("BIN de banco real verificado (binlist.io)" if bank_info
                               else "BIN genérico (no en el catálogo de bancos)")

    # Puntuación (7 reglas)
    passed = sum([
        rules["luhn"],
        rules["brand_ok"],
        rules["length_ok"],
        rules["check_digit_ok"],
        rules["known_test"] is None and rules["reference"] is None,  # no es test/referencia
        rules["suspicious"] is None,
        rules["real_bin"],
    ])
    score = round(passed / 7 * 100)

    if rules["luhn"] and rules["brand_ok"] and rules["length_ok"]:
        if rules["known_test"]:
            verdict = "test-card conocida"
        elif rules["reference"]:
            verdict = "ejemplo de referencia"
        elif rules["suspicious"]:
            verdict = "sospechoso"
        else:
            verdict = "válido"
    else:
        verdict = "inválido"

    result = {
        "valid": rules["luhn"] and rules["brand_ok"] and rules["length_ok"],
        "card_number": d,
        "formatted": format_cc(d),
        "issuer": issuer,
        "issuer_name": brand_name,
        "bank_name": bank_info["bank_name"] if bank_info else "No en base local",
        "country_name": bank_info["country_name"] if bank_info else "",
        "card_type": bank_info["card_type"] if bank_info else "",
        "level": bank_info.get("level") if bank_info else None,
        "rules": rules,
        "score": score,
        "verdict": verdict,
    }
    return result


def reference_examples() -> dict:
    """Devuelve los ejemplos de referencia (Wikipedia/estándares) con su validación."""
    out = []
    for num, desc in REFERENCE_EXAMPLES.items():
        d = _digits(num)
        out.append({
            "card_number": d,
            "formatted": format_cc(d),
            "description": desc,
            "valid": validate_luhn(d),
        })
    return out


def validate_batch(numbers, limit=2000) -> dict:
    """
    Valida un lote de números con reglas múltiples y devuelve estadísticas.

    Stats: total, válidos, inválidos, tasa, distribución por marca,
    tarjetas de prueba detectadas, puntuación media.
    """
    results = []
    for n in numbers[:limit]:
        d = _digits(n)
        if not d:
            continue
        results.append(validate_card(d))

    total = len(results)
    validos = [r for r in results if r["valid"]]
    invalidos = [r for r in results if not r["valid"]]
    sospechosos = [r for r in results if r["verdict"] == "sospechoso"]
    test_cards = [r for r in results if r["rules"].get("known_test")]

    por_marca = {}
    for r in results:
        por_marca[r["issuer_name"]] = por_marca.get(r["issuer_name"], 0) + 1

    scores = [r["score"] for r in results]
    score_medio = round(sum(scores) / len(scores), 1) if scores else 0

    return {
        "total": total,
        "valid_count": len(validos),
        "invalid_count": len(invalidos),
        "suspicious_count": len(sospechosos),
        "test_cards_count": len(test_cards),
        "valid_rate": round(len(validos) / total * 100, 1) if total else 0,
        "score_avg": score_medio,
        "by_brand": por_marca,
        "results": results,
        "test_cards": [{"card_number": r["card_number"], "name": r["rules"]["known_test"]}
                       for r in test_cards],
    }


def bin_probabilities(bin_str: str) -> dict:
    """
    Matemáticas REALES del bloque de un BIN (educativo, no adivinanzas):

    · Combinaciones posibles de cuenta en el bloque.
    · Cuántos números Luhn-válidos existen para ese BIN.
    · % de números aleatorios del bloque que pasan Luhn por casualidad.
    · Probabilidad de que un número generado coincida con una cuenta real
      (esencialmente cero: es el motivo por el que '¿está en fugas?' no aplica).
    """
    d = _digits(bin_str)
    if len(d) < 6:
        return {"valid": False, "error": "Se necesitan al menos 6 dígitos."}
    bin6 = d[:6]
    issuer = get_issuer_by_bin(d)
    info = get_issuer_info(issuer) if issuer else None
    bank_info = get_bank_info(bin6)

    # Longitud objetivo: la de la semilla si es válida, si no la por defecto de la marca
    length = len(d) if (info and len(d) in info["lengths"]) else (info["length"] if info else 16)
    account_len = length - len(bin6) - 1  # -1 check digit
    total_accounts = 10 ** account_len

    # De todos los números posibles del bloque (10^(account_len+1)), exactamente
    # 1 de cada 10 pasa Luhn (por cada cuerpo hay UN check digit válido).
    luhn_valid_count = total_accounts
    random_luhn_rate = 1 / 10  # exacto por construcción del algoritmo

    # Probabilidad de colisión con cuenta real: las cuentas reales emitidas son
    # una fracción minúscula del espacio. Estimación conservadora ~0.
    collision_note = ("Las cuentas reales emitidas por un banco ocupan una fracción "
                      "minúscula del espacio numérico del bloque; la probabilidad de "
                      "que un número generado aleatoriamente coincida con una cuenta "
                      "real existente es esencialmente cero.")

    return {
        "valid": True,
        "bin": bin6,
        "issuer": issuer,
        "issuer_name": info["name"] if info else "Desconocido",
        "bank_name": bank_info["bank_name"] if bank_info else "No en base local",
        "length": length,
        "account_len": account_len,
        "total_accounts": total_accounts,
        "total_accounts_str": f"{total_accounts:,}",
        "luhn_valid_count": luhn_valid_count,
        "luhn_valid_count_str": f"{luhn_valid_count:,}",
        "random_luhn_rate": random_luhn_rate,
        "random_luhn_rate_str": "10%",
        "collision_probability": "≈ 0 (esencialmente nula)",
        "collision_note": collision_note,
    }
