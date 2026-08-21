"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  💳 SUPER CC — Generador & Extrapolador de BINs (tarjetas de prueba)       ║
║                                                                             ║
║  Genera y extrapola números de tarjeta Luhn-válidos a partir de BINs        ║
║  reales de referencia pública (ISO/IEC 7812), con auto-guardado en vivo     ║
║  (nada se pierde): cada número generado se escribe AL INSTANTE.             ║
║                                                                             ║
║  ⚠️  Solo para testing, sandbox y educación. Los números son sintéticos     ║
║  (Luhn-válidos) y NO corresponden a cuentas bancarias reales.               ║
║                                                                             ║
║  Uso:                                                                       ║
║    python main.py generate -n 10                                            ║
║    python main.py generate -n 10 --issuer visa --bank chase                ║
║    python main.py generate -n 5 --bin 414720 --type debit                  ║
║    python main.py extrapolate 4147201234567890 -n 20                       ║
║    python main.py extrapolate 414720 -n 20 --mode random                   ║
║    python main.py extrapolate 414720 --mode range --from 100 --to 120      ║
║    python main.py validate 4147201234567890                                ║
║    python main.py analyze 414720                                            ║
║    python main.py issuers                                                   ║
║    python main.py banks --issuer visa                                       ║
║    python main.py serve                                                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import argparse
import csv
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.cc_generator import (
    generate_cc_batch, validate_luhn, format_cc, explain_luhn,
)
from core.extrapolator import extrapolate, parse_seed
from core.validator import (
    analyze_bin, analyze_card, validate_card, validate_batch, bin_probabilities,
)
from core.bin_extrapolator import extrapolate_bins
from core.cc_bins import (
    get_all_issuers, get_all_banks, get_banks_by_issuer, get_bins_by_bank,
    BANK_NAMES,
)

BASE = os.path.dirname(os.path.abspath(__file__))

# ─── Colores ANSI ────────────────────────────────────────────────────────────
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_GREEN = "\033[92m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_CYAN = "\033[96m"
C_MAGENTA = "\033[95m"
C_DIM = "\033[2m"


def c(color, text):
    return f"{color}{text}{C_RESET}"


# ─── Auto-guardado en vivo ───────────────────────────────────────────────────

def _carpeta_corrida():
    """Crea output/supercc_<fecha>_<hora> y la devuelve."""
    carpeta = os.path.join(BASE, "output", "supercc_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def _abrir_progreso(carpeta):
    """Crea progreso.csv (cabecera, BOM UTF-8 para Excel) y progreso.jsonl."""
    with open(os.path.join(carpeta, "progreso.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fecha_hora", "cc", "cc_formateado", "bin", "marca", "banco",
                    "pais", "tipo", "longitud", "luhn", "cvv", "expira"])
    with open(os.path.join(carpeta, "progreso.jsonl"), "w", encoding="utf-8") as f:
        f.write("")


def _autoguardar(carpeta, r):
    """Escribe el hallazgo AL INSTANTE (append) en progreso.csv + progreso.jsonl."""
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(os.path.join(carpeta, "progreso.csv"), "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([ts, r.get("cc", ""), r.get("cc_formatted", ""), r.get("bin", ""),
                        r.get("issuer_name", r.get("issuer", "")), r.get("bank_name", ""),
                        r.get("country_name", ""), r.get("card_type", ""),
                        r.get("length", ""), "OK" if r.get("luhn_valid") else "NO",
                        r.get("cvv", ""), r.get("expiry", "")])
        with open(os.path.join(carpeta, "progreso.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(r, fecha_hora=ts), ensure_ascii=False) + "\n")
    except OSError:
        pass  # el auto-guardado nunca rompe la generación


def exportar_lote(cards, ruta_csv=None, ruta_txt=None):
    """Exporta un lote de tarjetas a CSV (BOM UTF-8) y/o TXT si se pide ruta."""
    if ruta_csv:
        try:
            with open(ruta_csv, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["cc", "cc_formateado", "bin", "marca", "banco",
                            "pais", "tipo", "nivel", "luhn", "cvv", "expira"])
                for r in cards:
                    w.writerow([r.get("cc", ""), r.get("cc_formatted", ""), r.get("bin", ""),
                                r.get("issuer_name", r.get("issuer", "")), r.get("bank_name", ""),
                                r.get("country_name", ""), r.get("card_type", ""),
                                r.get("level", ""), "OK" if r.get("luhn_valid") else "NO",
                                r.get("cvv", ""), r.get("expiry", "")])
            print(c(C_GREEN, f"  ⬇ CSV exportado: {ruta_csv}"))
        except OSError as e:
            print(c(C_RED, f"✗ No se pudo escribir CSV: {e}"), file=sys.stderr)
    if ruta_txt:
        try:
            with open(ruta_txt, "w", encoding="utf-8") as f:
                f.write(f"SUPER CC — {len(cards)} tarjetas\n")
                f.write("# Solo datos sintéticos de prueba (Luhn-válidos).\n\n")
                for r in cards:
                    f.write(r.get("cc", "") + "\n")
            print(c(C_GREEN, f"  ⬇ TXT exportado: {ruta_txt}"))
        except OSError as e:
            print(c(C_RED, f"✗ No se pudo escribir TXT: {e}"), file=sys.stderr)


def _cerrar_progreso(carpeta, cards, metadatos):
    """Escribe metadatos.json + resumen.txt al final de la corrida."""
    try:
        with open(os.path.join(carpeta, "metadatos.json"), "w", encoding="utf-8") as f:
            json.dump(metadatos, f, ensure_ascii=False, indent=2)
    except OSError:
        pass
    try:
        with open(os.path.join(carpeta, "resumen.txt"), "w", encoding="utf-8") as f:
            f.write("SUPER CC — RESUMEN\n")
            f.write(f"Carpeta: {carpeta}\n")
            f.write(f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Tarjetas generadas: {len(cards)}\n")
            f.write("-" * 60 + "\n")
            for r in cards:
                f.write(f"{r.get('cc', ''):<20} {r.get('issuer_name', ''):<12} "
                        f"{r.get('bank_name', '') or '—':<24} {r.get('card_type', '')}\n")
    except OSError:
        pass


# ─── Comandos ────────────────────────────────────────────────────────────────

def cmd_generate(args):
    """Generar tarjetas aleatorias (por marca, banco o BIN)."""
    print(c(C_BOLD, "  💳 SUPER CC — Generar tarjetas de prueba (Luhn-válidas)"))
    print(c(C_DIM, "  ⚠️  Sintéticas para testing/sandbox — no corresponden a cuentas reales."))
    print()

    cards = generate_cc_batch(
        count=args.count,
        issuer=args.issuer,
        bank=args.bank,
        bin_prefix=args.bin,
        card_type=args.type,
    )
    if not cards:
        print(c(C_RED, "✗ No se pudo generar ninguna tarjeta."), file=sys.stderr)
        sys.exit(1)

    carpeta = _carpeta_corrida()
    _abrir_progreso(carpeta)
    print(c(C_GREEN, f"  💾 Auto-guardado EN VIVO en: {carpeta}"))
    print()

    for r in cards:
        _autoguardar(carpeta, r)
        marca = r.get("issuer_name", "")
        banco = r.get("bank_name", "") or "—"
        tipo = r.get("card_type", "")
        print(f"    {c(C_CYAN, r['cc_formatted']):<24} {marca:<12} {banco:<24} "
              f"{c(C_DIM, r.get('expiry', ''))} {c(C_DIM, r.get('cvv', ''))} {tipo}")
        if args.verbose:
            print(c(C_DIM, f"      bin={r.get('bin')} luhn={'OK' if r.get('luhn_valid') else 'NO'} "
                           f"bank={r.get('bank')} country={r.get('country_name', '')}"))

    _cerrar_progreso(carpeta, cards, {
        "comando": "generate",
        "count": len(cards),
        "issuer": args.issuer,
        "bank": args.bank,
        "bin": args.bin,
        "tipo": args.type,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    exportar_lote(cards, ruta_csv=args.output, ruta_txt=args.txt)
    print()
    print(c(C_GREEN, f"  ✓ {len(cards)} tarjetas guardadas en: {carpeta}"))


def cmd_extrapolate(args):
    """Extrapolar: secuencia del bloque de un BIN/semilla."""
    print(c(C_BOLD, "  🔀 SUPER CC — Extrapolador de BINs"))
    print(c(C_DIM, "  ⚠️  Sintéticas para testing/sandbox — no corresponden a cuentas reales."))
    print()

    try:
        info = parse_seed(args.seed)
    except ValueError as e:
        print(c(C_RED, f"✗ {e}"), file=sys.stderr)
        sys.exit(1)

    print(f"  BIN: {info['bin']}  ·  Marca: {info['issuer']}  ·  Longitud: {info['length']}  "
          f"·  Modo: {args.mode}")
    print()

    try:
        cards = extrapolate(
            args.seed, count=args.count, mode=args.mode,
            from_account=args.from_account, to_account=args.to_account,
            step=args.step,
        )
    except ValueError as e:
        print(c(C_RED, f"✗ {e}"), file=sys.stderr)
        sys.exit(1)

    if not cards:
        print(c(C_YELLOW, "  ⚠️  El bloque se agotó antes de llegar a la cantidad pedida."))
        sys.exit(0)

    carpeta = _carpeta_corrida()
    _abrir_progreso(carpeta)
    print(c(C_GREEN, f"  💾 Auto-guardado EN VIVO en: {carpeta}"))
    print()

    for r in cards:
        _autoguardar(carpeta, r)
        marca = r.get("issuer_name", "")
        banco = r.get("bank_name", "") or "—"
        print(f"    {c(C_CYAN, r['cc_formatted']):<24} {marca:<12} {banco:<24} "
              f"{c(C_DIM, r.get('expiry', ''))} {c(C_DIM, r.get('cvv', ''))}")

    _cerrar_progreso(carpeta, cards, {
        "comando": "extrapolate",
        "seed": args.seed,
        "bin": info["bin"],
        "mode": args.mode,
        "count": len(cards),
        "from": args.from_account,
        "to": args.to_account,
        "step": args.step,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    exportar_lote(cards, ruta_csv=args.output, ruta_txt=args.txt)
    print()
    print(c(C_GREEN, f"  ✓ {len(cards)} tarjetas guardadas en: {carpeta}"))


def cmd_validate(args):
    """Validar números con Luhn (individual o por lote/archivo)."""
    items = list(args.numbers)
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            items += [l.strip() for l in f if l.strip()]
    if not items:
        print(c(C_RED, "✗ Proporciona números o usa -f archivo"), file=sys.stderr)
        sys.exit(1)
    ok = 0
    for num in items:
        d = "".join(c for c in str(num) if c.isdigit())
        if not d:
            continue
        valid = validate_luhn(d)
        ok += 1 if valid else 0
        info = analyze_bin(d[:6])
        banco = (info.get("bank_name") or "") if info.get("valid") else ""
        estado = c(C_GREEN, "✓ LUHN VÁLIDO") if valid else c(C_RED, "✗ INVÁLIDO")
        print(f"  {format_cc(d):<24} {estado}  {info.get('issuer_name', ''):<12} {banco}")
        if args.verbose or not valid:
            expl = explain_luhn(d)
            if expl.get("valid") is not None:
                print(c(C_DIM, f"      suma={expl['sum']} mod10={expl['sum_mod_10']} "
                               f"check esperado={expl['expected_check_digit']} "
                               f"check presente={expl['check_digit']}"))
    if len(items) > 1:
        print()
        print(c(C_GREEN, f"  ✓ {ok} de {len(items)} números pasan Luhn"))


def cmd_analyze(args):
    """Analizar BIN o tarjeta: marca, banco, país, tipo, longitudes, Luhn."""
    for target in args.targets:
        print(c(C_BOLD, f"  🔍 Análisis de: {target}"))
        res = analyze_bin(target) if len("".join(c for c in target if c.isdigit())) < 13 else analyze_card(target)
        if not res.get("valid"):
            print(c(C_RED, f"    ✗ {res.get('error', 'inválido')}"))
            continue
        print(f"    BIN:            {res.get('bin')}")
        print(f"    Marca:          {res.get('issuer_name')}")
        print(f"    Banco:          {res.get('bank_name')}")
        print(f"    País:           {res.get('country_name') or '—'}")
        print(f"    Tipo:           {res.get('card_type') or '—'}")
        if res.get("level"):
            print(f"    Nivel:          {res['level']}")
        print(f"    Longitudes:     {res.get('lengths_valid')}")
        print(f"    CVV:            {res.get('cvv_length')} dígitos")
        if "luhn_valid" in res:
            luhn = c(C_GREEN, "✓ OK") if res["luhn_valid"] else c(C_RED, "✗ NO")
            print(f"    Luhn:           {luhn}  {format_cc(res.get('input', ''))}")
            if not res.get("length_ok", True) and res.get("length_note"):
                print(c(C_YELLOW, f"    ⚠️  {res['length_note']}"))
        print()


def cmd_binex(args):
    """Extrapolar BINs: variar los últimos dígitos y comprobar cuáles son reales."""
    print(c(C_BOLD, "  🔎 SUPER CC — Extrapolador de BINs"))
    print(c(C_DIM, "  ⚠️  Información pública de emisores (ISO/IEC 7812). No se consultan"))
    print(c(C_DIM, "      ni se verifican cuentas ni tarjetas reales."))
    print()

    try:
        res = extrapolate_bins(
            args.base, digits=args.digits, live=not args.no_live,
            delay=args.delay, max_live=args.max_live, timeout=args.timeout,
        )
    except ValueError as e:
        print(c(C_RED, f"✗ {e}"), file=sys.stderr)
        sys.exit(1)

    print(f"  Semilla: {res['bin']} · Variando {res['digits']} último(s) dígito(s) · "
          f"{res['total']} variantes")
    print(f"  Fuentes: {'catálogo local + binlist.net en vivo' if not args.no_live else 'solo catálogo local'}")
    print()

    # Auto-guardado en vivo: cada BIN encontrado se escribe al instante
    carpeta = _carpeta_corrida()
    with open(os.path.join(carpeta, "bins_encontrados.csv"), "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fecha_hora", "bin", "marca", "tipo", "banco", "pais",
                    "nivel", "prepago", "fuente"])
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        for r in res["found"]:
            w.writerow([ts, r.get("bin", ""), r.get("issuer_name", ""),
                        r.get("type", ""), r.get("bank_name", ""),
                        r.get("country_name", ""), r.get("level", ""),
                        "SI" if r.get("prepaid") else "NO", r.get("source", "")])
    print(c(C_GREEN, f"  💾 Auto-guardado EN VIVO en: {carpeta}"))
    print()

    if not res["found"]:
        print(c(C_YELLOW, "  ⚠️  Ninguna variante resultó ser un BIN conocido."))
    for r in res["found"]:
        fuente = {"local": "🗂 local", "live": "🌐 binlist", "cache": "💾 caché"}.get(
            r.get("source"), r.get("source", ""))
        prep = "prepago" if r.get("prepaid") else ""
        nivel = r.get("level") or ""
        print(f"    {c(C_GREEN, '✓')} {r['bin']}  {c(C_CYAN, r.get('issuer_name', '')):<14} "
              f"{r.get('type', ''):<8} {r.get('bank_name', '') or '—':<28} "
              f"{r.get('country_name', '') or '—':<14} {nivel} {prep}  {c(C_DIM, fuente)}")

    if res["errors"]:
        for e in res["errors"]:
            print(c(C_YELLOW, f"  ⚠️  {e}"))

    print()
    print(f"  ✓ {res['found_count']} de {res['total']} variantes son BINs reales "
          f"({res['live_calls']} consultas en vivo)")
    exportar_lote(
        [{"cc": r["bin"], "cc_formatted": r["bin"], "bin": r["bin"],
          "issuer_name": r.get("issuer_name", ""), "bank_name": r.get("bank_name", ""),
          "country_name": r.get("country_name", ""), "card_type": r.get("type", ""),
          "level": r.get("level"), "luhn_valid": True, "cvv": "", "expiry": ""}
         for r in res["found"]],
        ruta_csv=args.output, ruta_txt=args.txt,
    )
    print(c(C_GREEN, f"  ✓ {res['found_count']} BINs guardados en: {carpeta}"))


def cmd_stats(args):
    """Probabilidades y matemáticas del bloque de un BIN."""
    for target in args.targets:
        res = bin_probabilities(target)
        if not res.get("valid"):
            print(c(C_RED, f"  ✗ {res.get('error', 'inválido')}"), file=sys.stderr)
            continue
        print(c(C_BOLD, f"  📐 Matemáticas del bloque {res['bin']}"))
        print(f"    Banco:          {res['bank_name']} · {res['issuer_name']}")
        print(f"    Longitud:       {res['length']} dígitos ({res['account_len']} de cuenta + check)")
        print(f"    Combinaciones:  {res['total_accounts_str']} cuentas posibles")
        print(f"    Luhn-válidos:   {res['luhn_valid_count_str']} números del bloque")
        print(f"    % aleatorio:    {res['random_luhn_rate_str']} (1 de cada 10, exacto)")
        print(f"    Colisión real:  {res['collision_probability']}")
        print(c(C_DIM, f"    {res['collision_note']}"))
        print()


def cmd_issuers(args):
    """Listar marcas disponibles."""
    print(c(C_BOLD, "  🏦 Marcas (issuers) disponibles:"))
    for i in get_all_issuers():
        print(f"    · {i['code']:<12} {i['name']:<18} longitudes: {i['lengths']}  cvv: {i['cvv_length']}")


def cmd_banks(args):
    """Listar bancos, opcionalmente filtrados por marca."""
    if args.issuer:
        banks = get_banks_by_issuer(args.issuer)
        print(c(C_BOLD, f"  🏦 Bancos para {args.issuer}:"))
        for b in banks:
            print(f"    · {b['code']:<14} {b['name']:<26} {b['country_name']:<16} tipos: {b['types']}")
            if args.bins:
                for entry in get_bins_by_bank(args.issuer, b["code"]):
                    print(c(C_DIM, f"        └─ {entry['bin']}  ({entry['type']})"))
    else:
        print(c(C_BOLD, "  🏦 Bancos disponibles (usa --issuer para filtrar y --bins para ver BINs):"))
        for b in get_all_banks():
            print(f"    · {b['code']:<14} {b['name']}")


def cmd_serve(args):
    """Arrancar la web Flask."""
    try:
        from app import app
    except ImportError:
        sys.path.insert(0, BASE)
        from app import app
    print(c(C_GREEN, f"  🌐 SUPER CC web en http://127.0.0.1:{args.port}"))
    app.run(host=args.host, port=args.port, debug=args.debug)


def main():
    ap = argparse.ArgumentParser(
        prog="supercc",
        description="💳 SUPER CC — generador y extrapolador de BINs (tarjetas de prueba Luhn-válidas). "
                    "Solo para testing/sandbox/educación.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Ejemplos:\n"
               "  python main.py generate -n 10 --issuer visa --bank chase\n"
               "  python main.py extrapolate 4147201234567890 -n 20\n"
               "  python main.py extrapolate 414720 -n 50 --mode random\n"
               "  python main.py extrapolate 414720 --mode range --from 1 --to 100\n"
               "  python main.py validate 4147201234567890\n"
               "  python main.py analyze 414720\n"
               "  python main.py banks --issuer visa --bins\n"
               "  python main.py serve --port 8001")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate", help="Generar tarjetas aleatorias Luhn-válidas")
    p_gen.add_argument("-n", "--count", type=int, default=10)
    p_gen.add_argument("--issuer", help="marca: visa, mastercard, amex, discover, jcb, diners, unionpay")
    p_gen.add_argument("--bank", help="código de banco (ver: banks)")
    p_gen.add_argument("--bin", help="BIN específico (p. ej. 414720)")
    p_gen.add_argument("--type", help="credit | debit")
    p_gen.add_argument("-o", "--output", help="exportar CSV a esta ruta")
    p_gen.add_argument("--txt", help="exportar TXT a esta ruta")
    p_gen.add_argument("-v", "--verbose", action="store_true")
    p_gen.set_defaults(func=cmd_generate)

    p_ext = sub.add_parser("extrapolate", help="Extrapolar la secuencia del bloque de un BIN/semilla")
    p_ext.add_argument("seed", help="BIN (6 dígitos) o número de tarjeta completo")
    p_ext.add_argument("-n", "--count", type=int, default=20)
    p_ext.add_argument("--mode", choices=["seq", "random", "range"], default="seq")
    p_ext.add_argument("--from", dest="from_account", type=int, help="modo range: cuenta inicial")
    p_ext.add_argument("--to", dest="to_account", type=int, help="modo range: cuenta final")
    p_ext.add_argument("--step", type=int, default=1, help="incremento en modo seq")
    p_ext.add_argument("-o", "--output", help="exportar CSV a esta ruta")
    p_ext.add_argument("--txt", help="exportar TXT a esta ruta")
    p_ext.set_defaults(func=cmd_extrapolate)

    p_val = sub.add_parser("validate", help="Validar números con Luhn (individual o lote)")
    p_val.add_argument("numbers", nargs="*", help="números a validar (o vacío con -f)")
    p_val.add_argument("-f", "--file", help="archivo con números, uno por línea")
    p_val.add_argument("-v", "--verbose", action="store_true")
    p_val.set_defaults(func=cmd_validate)

    p_an = sub.add_parser("analyze", help="Analizar BIN/tarjeta: marca, banco, país, tipo, Luhn")
    p_an.add_argument("targets", nargs="+", help="BINs o números a analizar")
    p_an.set_defaults(func=cmd_analyze)

    p_st = sub.add_parser("stats", help="Probabilidades del bloque de un BIN (combinaciones, % Luhn, colisión)")
    p_st.add_argument("targets", nargs="+", help="BINs a analizar")
    p_st.set_defaults(func=cmd_stats)

    p_bx = sub.add_parser("binex", help="Extrapolar BINs: variar los últimos dígitos y comprobar cuáles son reales")
    p_bx.add_argument("base", help="BIN semilla (6 u 8 dígitos, p. ej. 400127 o 43311301)")
    p_bx.add_argument("-d", "--digits", type=int, default=2,
                      help="últimos dígitos a variar (6 dígitos: 1-5; 8 dígitos: 1-6; default 2)")
    p_bx.add_argument("--no-live", action="store_true", help="no consultar binlist.net en vivo (solo catálogo local)")
    p_bx.add_argument("--delay", type=float, default=0.4, help="segundos entre consultas en vivo (default 0.4)")
    p_bx.add_argument("--max-live", type=int, default=100, help="tope de consultas en vivo (default 100)")
    p_bx.add_argument("--timeout", type=float, default=15, help="timeout HTTP por consulta (default 15)")
    p_bx.add_argument("-o", "--output", help="exportar CSV con los BINs encontrados")
    p_bx.add_argument("--txt", help="exportar TXT con los BINs encontrados")
    p_bx.set_defaults(func=cmd_binex)

    sub.add_parser("issuers", help="Listar marcas disponibles").set_defaults(func=cmd_issuers)

    p_bk = sub.add_parser("banks", help="Listar bancos y sus BINs")
    p_bk.add_argument("--issuer", help="filtrar por marca")
    p_bk.add_argument("--bins", action="store_true", help="mostrar los BINs de cada banco")
    p_bk.set_defaults(func=cmd_banks)

    p_serve = sub.add_parser("serve", help="Arrancar la web Flask")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8001)
    p_serve.add_argument("--debug", action="store_true")
    p_serve.set_defaults(func=cmd_serve)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
