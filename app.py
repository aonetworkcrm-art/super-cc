"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  💳 SUPER CC — Web (Flask)                                                  ║
║                                                                             ║
║  Interfaz web para el generador y extrapolador de BINs.                     ║
║                                                                             ║
║  Ejecutar: python main.py serve  (o: python app.py)                         ║
║  Abrir:    http://127.0.0.1:8001                                            ║
║                                                                             ║
║  ⚠️  Solo para testing, sandbox y educación. Los números son sintéticos     ║
║  (Luhn-válidos) y NO corresponden a cuentas bancarias reales.               ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import csv
import json
import os
import sys
import time

from flask import Flask, jsonify, render_template, request, send_from_directory

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.cc_generator import (
    generate_cc_batch, generate_cc_stream, validate_luhn, format_cc, explain_luhn,
)
from core.extrapolator import extrapolate, extrapolate_stream, parse_seed
from core.bin_extrapolator import extrapolate_bins
from core.validator import (
    analyze_bin, analyze_card, validate_card, validate_batch, bin_probabilities,
    reference_examples,
)
from core.cc_bins import (
    get_all_issuers, get_all_banks, get_banks_by_issuer, get_all_bins,
)

BASE = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE, "output")
MAX_BATCH = 5_000_000  # tope de seguridad: 5 millones por lote
PREVIEW = 100  # cuántas tarjetas de muestra se devuelven al navegador

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


# ─── API: generar ────────────────────────────────────────────────────────────

@app.route("/api/generate", methods=["GET", "POST"])
def api_generate():
    data = request.get_json(silent=True) or request.args
    try:
        count = max(1, int(data.get("count", 10)))
    except (ValueError, TypeError):
        count = 10
    issuer = data.get("issuer") or None
    bank = data.get("bank") or None
    bin_prefix = data.get("bin") or None
    card_type = data.get("type") or None

    cards = list(generate_cc_stream(
        count=count, issuer=issuer, bank=bank,
        bin_prefix=bin_prefix, card_type=card_type,
    ))
    return jsonify({"success": True, "count": len(cards), "cards": cards})


# ─── API: extrapolar ─────────────────────────────────────────────────────────

@app.route("/api/extrapolate", methods=["GET", "POST"])
def api_extrapolate():
    data = request.get_json(silent=True) or request.args
    seed = data.get("seed", "")
    mode = data.get("mode", "seq")
    try:
        count = max(1, int(data.get("count", 20)))
    except (ValueError, TypeError):
        count = 20
    try:
        from_account = int(data["from"]) if data.get("from") not in (None, "") else None
        to_account = int(data["to"]) if data.get("to") not in (None, "") else None
    except (ValueError, TypeError):
        from_account = to_account = None
    try:
        step = max(1, int(data.get("step", 1)))
    except (ValueError, TypeError):
        step = 1

    try:
        info = parse_seed(seed)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    try:
        cards = extrapolate(seed, count=count, mode=mode,
                            from_account=from_account, to_account=to_account, step=step)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    return jsonify({
        "success": True,
        "seed_info": info,
        "mode": mode,
        "count": len(cards),
        "cards": cards,
    })


# ─── API: validar ────────────────────────────────────────────────────────────

@app.route("/api/validate", methods=["GET", "POST"])
def api_validate():
    """Valida uno o varios números (lote) con reglas múltiples + estadísticas."""
    data = request.get_json(silent=True) or request.args

    # Lote: array de números
    numbers = data.get("numbers") or []
    if isinstance(numbers, str):
        numbers = [n for n in numbers.replace(",", " ").split() if n]
    if numbers:
        batch = validate_batch(numbers)
        return jsonify({
            "success": True,
            "count": batch["total"],
            "valid_count": batch["valid_count"],
            "invalid_count": batch["invalid_count"],
            "suspicious_count": batch["suspicious_count"],
            "test_cards_count": batch["test_cards_count"],
            "valid_rate": batch["valid_rate"],
            "score_avg": batch["score_avg"],
            "by_brand": batch["by_brand"],
            "test_cards": batch["test_cards"],
            "results": batch["results"],
        })

    # Único número: validación completa por reglas
    card_number = data.get("card_number", "")
    clean = "".join(c for c in str(card_number) if c.isdigit())
    if not clean:
        return jsonify({"success": False, "error": "Sin número de tarjeta"}), 400
    res = validate_card(clean)
    res["explanation"] = explain_luhn(clean)
    return jsonify({"success": True, **res})


@app.route("/api/batch", methods=["POST"])
def api_batch():
    """
    Genera un lote GRANDE (hasta 5M) en el servidor, en stream (sin acumular
    en memoria), lo guarda a disco en output/ y devuelve:
      · preview:  primeras 100 tarjetas para mostrar
      · csv_url / txt_url:  enlaces de descarga directa del lote completo
      · carpetas y metadatos
    """
    data = request.get_json(silent=True) or {}
    try:
        count = max(1, min(int(data.get("count", 1000)), MAX_BATCH))
    except (ValueError, TypeError):
        count = 1000
    kind = data.get("kind", "generate")

    # Construir el stream según el tipo
    if kind == "extrapolate":
        seed = data.get("seed", "")
        mode = data.get("mode", "seq")
        try:
            step = max(1, int(data.get("step", 1)))
        except (ValueError, TypeError):
            step = 1
        try:
            frm = int(data["from"]) if data.get("from") not in (None, "") else None
            to = int(data["to"]) if data.get("to") not in (None, "") else None
        except (ValueError, TypeError):
            frm = to = None
        try:
            stream = extrapolate_stream(seed, count=count, mode=mode,
                                        from_account=frm, to_account=to, step=step)
        except ValueError as e:
            return jsonify({"success": False, "error": str(e)}), 400
    else:
        issuer = data.get("issuer") or None
        bank = data.get("bank") or None
        bin_prefix = data.get("bin") or None
        card_type = data.get("type") or None
        stream = generate_cc_stream(count=count, issuer=issuer, bank=bank,
                                    bin_prefix=bin_prefix, card_type=card_type)

    # Carpeta de corrida
    carpeta = os.path.join(OUTPUT_DIR, "lote_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(carpeta, exist_ok=True)
    csv_path = os.path.join(carpeta, "lote.csv")
    txt_path = os.path.join(carpeta, "lote.txt")
    jsonl_path = os.path.join(carpeta, "lote.jsonl")

    preview = []
    total = 0
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as fc, \
         open(txt_path, "w", encoding="utf-8") as ft, \
         open(jsonl_path, "w", encoding="utf-8") as fj:
        w = csv.writer(fc)
        w.writerow(["cc", "cc_formateado", "bin", "marca", "banco",
                    "pais", "tipo", "nivel", "luhn", "cvv", "expira"])
        ft.write("SUPER CC — lote de tarjetas sintéticas de prueba\n")
        ft.write("# Solo datos Luhn-válidos generados localmente.\n\n")
        for r in stream:
            total += 1
            w.writerow([r.get("cc", ""), r.get("cc_formatted", ""), r.get("bin", ""),
                        r.get("issuer_name", r.get("issuer", "")), r.get("bank_name", ""),
                        r.get("country_name", ""), r.get("card_type", ""),
                        r.get("level", ""), "OK" if r.get("luhn_valid") else "NO",
                        r.get("cvv", ""), r.get("expiry", "")])
            ft.write(r.get("cc", "") + "\n")
            fj.write(json.dumps(dict(r, _i=total), ensure_ascii=False) + "\n")
            if len(preview) < PREVIEW:
                preview.append(r)

    # Metadatos
    with open(os.path.join(carpeta, "metadatos.json"), "w", encoding="utf-8") as f:
        json.dump({
            "comando": "batch", "kind": kind, "count": total,
            "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
            "archivos": [os.path.basename(csv_path), os.path.basename(txt_path),
                         os.path.basename(jsonl_path)],
        }, f, ensure_ascii=False, indent=2)

    return jsonify({
        "success": True,
        "count": total,
        "kind": kind,
        "preview": preview,
        "preview_count": len(preview),
        "carpeta": carpeta,
        "csv_url": "/download/" + os.path.basename(carpeta) + "/lote.csv",
        "txt_url": "/download/" + os.path.basename(carpeta) + "/lote.txt",
        "jsonl_url": "/download/" + os.path.basename(carpeta) + "/lote.jsonl",
    })


@app.route("/download/<carpeta>/<archivo>")
def download(carpeta, archivo):
    """Sirve archivos generados desde output/ (descarga de lotes)."""
    return send_from_directory(os.path.join(OUTPUT_DIR, carpeta), archivo, as_attachment=True)


@app.route("/api/reference", methods=["GET", "POST"])
def api_reference():
    """Ejemplos de referencia (Wikipedia/Luhn/estándares) con su validación."""
    return jsonify({"success": True, "examples": reference_examples()})


@app.route("/api/binextrapolate", methods=["POST"])
def api_binextrapolate():
    """Extrapola un BIN: varía los últimos dígitos y comprueba cuáles son reales."""
    data = request.get_json(silent=True) or {}
    base = data.get("base", "")
    if not base:
        return jsonify({"success": False, "error": "Falta BIN base"}), 400
    try:
        digits = max(1, min(int(data.get("digits", 2)), 6))
    except (ValueError, TypeError):
        digits = 2
    live = bool(data.get("live", True))
    try:
        delay = max(0.0, float(data.get("delay", 0.4)))
    except (ValueError, TypeError):
        delay = 0.4
    try:
        max_live = max(1, min(int(data.get("max_live", 100)), 400))
    except (ValueError, TypeError):
        max_live = 100

    try:
        res = extrapolate_bins(base, digits=digits, live=live,
                               delay=delay, max_live=max_live)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400

    return jsonify({
        "success": True,
        "bin": res["bin"],
        "digits": res["digits"],
        "total": res["total"],
        "found_count": res["found_count"],
        "found": res["found"],
        "checked": res["checked"],
        "live_calls": res["live_calls"],
        "errors": res["errors"],
    })


@app.route("/api/stats", methods=["GET", "POST"])
def api_stats():
    """Probabilidades y matemáticas del bloque de un BIN (educativo)."""
    data = request.get_json(silent=True) or request.args
    bin_str = data.get("bin", "")
    if not bin_str:
        return jsonify({"success": False, "error": "Falta BIN"}), 400
    return jsonify({"success": True, "stats": bin_probabilities(bin_str)})


# ─── API: analizar BIN ───────────────────────────────────────────────────────

@app.route("/api/analyze", methods=["GET", "POST"])
def api_analyze():
    data = request.get_json(silent=True) or request.args
    target = data.get("bin", "") or data.get("card_number", "")
    d = "".join(c for c in str(target) if c.isdigit())
    if not d:
        return jsonify({"success": False, "error": "Sin BIN/tarjeta"}), 400
    res = analyze_bin(d) if len(d) < 13 else analyze_card(d)
    return jsonify({"success": True, "result": res})


# ─── API: catálogos ──────────────────────────────────────────────────────────

@app.route("/api/issuers")
def api_issuers():
    return jsonify({"success": True, "issuers": get_all_issuers()})


@app.route("/api/banks", methods=["GET", "POST"])
def api_banks():
    data = request.get_json(silent=True) or request.args
    issuer = data.get("issuer") or None
    if issuer:
        banks = get_banks_by_issuer(issuer)
        return jsonify({"success": True, "issuer": issuer, "banks": banks})
    return jsonify({"success": True, "banks": get_all_banks()})


@app.route("/api/bins", methods=["GET", "POST"])
def api_bins():
    """Lista plana de todos los BINs del catálogo (EE. UU.), con filtros."""
    data = request.get_json(silent=True) or request.args
    issuer = data.get("issuer") or None
    bank = data.get("bank") or None
    card_type = data.get("type") or None
    length = data.get("length") or None
    q = (data.get("q") or "").strip().lower()

    bins = get_all_bins()
    if issuer:
        bins = [b for b in bins if b["issuer"] == issuer]
    if bank:
        bins = [b for b in bins if b["bank_code"] == bank]
    if card_type:
        bins = [b for b in bins if b["type"] == card_type]
    if length:
        try:
            bins = [b for b in bins if b["length"] == int(length)]
        except (ValueError, TypeError):
            pass
    if q:
        bins = [b for b in bins if q in b["bin"]
                or q in b["bank_name"].lower()
                or q in (b["level"] or "").lower()]

    return jsonify({"success": True, "count": len(bins), "bins": bins})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8001))
    app.run(host="127.0.0.1", port=port, debug=True)
