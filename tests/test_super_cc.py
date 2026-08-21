"""
Tests de SUPER CC — verificación sin red de:
  · Luhn (checksum, validación, completar)
  · Generación aleatoria (marcas, BINs, unicidad)
  · Extrapolación (seq, random, range, fin de bloque, Luhn recalculado)
  · Validación y análisis de BINs
  · Catálogos de marcas/bancos
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.cc_generator import (
    luhn_checksum, validate_luhn, complete_with_luhn,
    generate_cc, generate_cc_batch, format_cc, explain_luhn,
)
from core.extrapolator import (
    extrapolate, extrapolate_seq, extrapolate_random, extrapolate_range, parse_seed,
)
from core.validator import (
    analyze_bin, analyze_card, validate_card, validate_batch, bin_probabilities,
    reference_examples,
)
from core.cc_bins import (
    get_all_issuers, get_all_banks, get_banks_by_issuer,
    get_issuer_by_bin, get_bin_for_bank, get_all_bins, get_bank_info,
)
from core.bin_extrapolator import (
    extrapolate_bins, generate_variants, check_local,
)

# Números de tarjeta de prueba conocidos (documentación pública de Stripe/PayPal)
TEST_CARDS = {
    "visa": "4242424242424242",
    "mastercard": "5555555555554444",
    "amex": "378282246310005",
    "discover": "6011111111111117",
    "diners": "30569309025904",
    "jcb": "3530111333300000",
}


class TestLuhn(unittest.TestCase):
    def test_checksum_known(self):
        # 7992739871 → check digit 3
        self.assertEqual(luhn_checksum("7992739871"), 3)

    def test_validate_known(self):
        for brand, num in TEST_CARDS.items():
            self.assertTrue(validate_luhn(num), f"{brand}: {num} debe pasar Luhn")

    def test_validate_invalid(self):
        self.assertFalse(validate_luhn("4242424242424241"))
        self.assertFalse(validate_luhn("1234"))
        self.assertFalse(validate_luhn(""))

    def test_complete_with_luhn(self):
        self.assertEqual(complete_with_luhn("7992739871"), "79927398713")

    def test_format(self):
        self.assertEqual(format_cc("4242424242424242"), "4242 4242 4242 4242")


class TestGenerate(unittest.TestCase):
    def test_generate_cc_valid(self):
        for _ in range(50):
            card = generate_cc()
            self.assertTrue(card["luhn_valid"])
            self.assertTrue(validate_luhn(card["cc"]))
            self.assertEqual(len(card["cc"]), card["length"])
            self.assertEqual(card["bin"], card["cc"][:6])

    def test_generate_by_issuer(self):
        for issuer in ("visa", "mastercard", "amex", "discover"):
            card = generate_cc(issuer=issuer)
            self.assertEqual(card["issuer"], issuer)
            self.assertEqual(get_issuer_by_bin(card["cc"]), issuer)

    def test_generate_by_bin(self):
        card = generate_cc(bin_prefix="414720")
        self.assertEqual(card["bin"], "414720")
        self.assertTrue(card["luhn_valid"])

    def test_generate_batch_unique(self):
        cards = generate_cc_batch(count=30)
        nums = [c["cc"] for c in cards]
        self.assertEqual(len(cards), 30)
        self.assertEqual(len(set(nums)), 30)


class TestExtrapolate(unittest.TestCase):
    def test_parse_seed_bin(self):
        info = parse_seed("414720")
        self.assertEqual(info["bin"], "414720")
        self.assertEqual(info["length"], 16)
        self.assertEqual(info["account_len"], 9)

    def test_parse_seed_full(self):
        info = parse_seed("4242424242424242")
        self.assertEqual(info["bin"], "424242")
        self.assertEqual(info["length"], 16)
        # La cuenta sin check digit son 9 dígitos: d[6:15]
        self.assertEqual(info["account_start"], 424242424)
        self.assertEqual(info["account_len"], 9)

    def test_seq_consecutive(self):
        cards = extrapolate_seq("4242424242424242", count=10)
        self.assertEqual(len(cards), 10)
        # Deben ser consecutivas en la cuenta (últimos 10 dígitos sin check)
        for c in cards:
            self.assertTrue(validate_luhn(c["cc"]), c["cc"])
            self.assertTrue(c["luhn_valid"])
        # La cuenta (sin check digit) debe incrementarse de 1 en 1
        accounts = [int(c["cc"][6:15]) for c in cards]
        self.assertEqual(accounts, list(range(accounts[0], accounts[0] + 10)))

    def test_seq_from_bin_only(self):
        cards = extrapolate_seq("414720", count=5)
        self.assertEqual(len(cards), 5)
        self.assertTrue(all(c["bin"] == "414720" for c in cards))
        self.assertTrue(all(c["luhn_valid"] for c in cards))

    def test_random(self):
        cards = extrapolate_random("414720", count=20)
        self.assertEqual(len(cards), 20)
        self.assertTrue(all(c["bin"] == "414720" for c in cards))
        self.assertTrue(all(c["luhn_valid"] for c in cards))

    def test_range(self):
        cards = extrapolate_range("414720", 100, 110)
        self.assertEqual(len(cards), 11)
        self.assertTrue(all(c["luhn_valid"] for c in cards))

    def test_range_too_big(self):
        with self.assertRaises(ValueError):
            extrapolate_range("414720", 0, 5_000_000)

    def test_range_invalid(self):
        with self.assertRaises(ValueError):
            extrapolate_range("414720", 50, 10)

    def test_block_end(self):
        # Semilla casi al final del bloque → debe cortar sin error
        cards = extrapolate_seq("4147209999999999", count=10)
        self.assertLessEqual(len(cards), 10)
        self.assertTrue(all(c["luhn_valid"] for c in cards))

    def test_extrapolate_dispatch(self):
        seq = extrapolate("414720", count=5, mode="seq")
        rnd = extrapolate("414720", count=5, mode="random")
        rng = extrapolate("414720", mode="range", from_account=1, to_account=5)
        self.assertEqual(len(seq), 5)
        self.assertEqual(len(rnd), 5)
        self.assertEqual(len(rng), 5)

    def test_extrapolate_invalid_seed(self):
        with self.assertRaises(ValueError):
            parse_seed("12")


class TestAnalyze(unittest.TestCase):
    def test_analyze_bin(self):
        res = analyze_bin("414720")
        self.assertTrue(res["valid"])
        self.assertEqual(res["issuer"], "visa")
        self.assertEqual(res["bank_name"], "Chase (JPMorgan)")
        self.assertEqual(res["country"], "US")

    def test_analyze_unknown_bin(self):
        res = analyze_bin("481234")
        self.assertTrue(res["valid"])
        self.assertEqual(res["issuer"], "visa")

    def test_analyze_us_bins_verified(self):
        # BINs reales de EE. UU. verificados en binlist.io
        casos = [
            ("414720", "Chase (JPMorgan)", "US", "visa"),
            ("401371", "Wells Fargo", "US", "visa"),
            ("400661", "Citibank", "US", "visa"),
            ("402444", "Bank of America", "US", "visa"),
            ("547369", "Chase (JPMorgan)", "US", "mastercard"),
        ]
        for bin6, banco, pais, marca in casos:
            res = analyze_bin(bin6)
            self.assertTrue(res["valid"], bin6)
            self.assertEqual(res["issuer"], marca, bin6)
            self.assertEqual(res["bank_name"], banco, bin6)
            self.assertEqual(res["country"], pais, bin6)

    def test_analyze_us_bins_with_level(self):
        res = analyze_bin("403728")  # Chase Platinum
        self.assertEqual(res["bank_name"], "Chase (JPMorgan)")
        self.assertEqual(res["card_type"], "credit")
        self.assertEqual(res["level"], "Platinum")

        res = analyze_bin("400661")  # Citibank Platinum
        self.assertEqual(res["level"], "Platinum")

        res = analyze_bin("405436")  # BoA Corporate
        self.assertEqual(res["bank_name"], "Bank of America")
        self.assertEqual(res["level"], "Corporate")

    def test_catalog_is_us_only(self):
        """Todo el catálogo debe ser de EE. UU."""
        for b in get_all_bins():
            self.assertEqual(b["country"], "US", b["bin"])

    def test_catalog_size(self):
        bins = get_all_bins()
        self.assertGreater(len(bins), 300)

    def test_new_banks_present(self):
        """Los bancos nuevos (USAA, Navy Federal, Truist, Synchrony) deben estar."""
        nombres = {b["bank_name"] for b in get_all_bins()}
        for esperado in ("USAA", "Navy Federal Credit Union", "Truist Bank", "Synchrony Bank"):
            self.assertTrue(any(esperado in n for n in nombres), esperado)
        # BINs de muestra verificados
        for bin6, banco in (("404644", "USAA"), ("515925", "USAA"),
                            ("400022", "Navy Federal Credit Union"),
                            ("403623", "Truist Bank"), ("524043", "Synchrony Bank")):
            info = get_bank_info(bin6)
            self.assertIsNotNone(info, bin6)
            self.assertEqual(info["bank_name"], banco, bin6)

    def test_catalog_unique_bins(self):
        bins = get_all_bins()
        todos = [b["bin"] for b in bins]
        self.assertEqual(len(todos), len(set(todos)))

    def test_generate_with_real_us_bin(self):
        card = generate_cc(bin_prefix="414720")
        self.assertEqual(card["bin"], "414720")
        self.assertTrue(card["luhn_valid"])
        self.assertEqual(card["bank_name"], "Chase (JPMorgan)")
        self.assertEqual(card["country"], "US")

    def test_analyze_card(self):
        res = analyze_card("4242424242424242")
        self.assertTrue(res["valid"])
        self.assertTrue(res["luhn_valid"])
        self.assertTrue(res["explanation"]["valid"])

    def test_analyze_invalid(self):
        res = analyze_bin("123")
        self.assertFalse(res["valid"])


class TestValidateRobusto(unittest.TestCase):
    def test_validate_card_valid(self):
        # Los TEST_CARDS son las tarjetas públicas de prueba (Stripe): pasan todas
        # las reglas y se detectan como test-card conocida.
        for brand, num in TEST_CARDS.items():
            res = validate_card(num)
            self.assertTrue(res["valid"], f"{brand}: {num}")
            self.assertEqual(res["verdict"], "test-card conocida",
                             f"{brand}: {num} → {res['verdict']}")
            # Pasan las reglas estructurales (Luhn/marca/longitud/check). Pierden
            # en 'no ser test-card', quizá en 'patrón' y en 'BIN real' (no están
            # en el catálogo), por eso el score es moderado.
            self.assertGreaterEqual(res["score"], 40, f"{brand}: {num} → {res['score']}")

    def test_validate_card_generated_valid(self):
        # Un número generado por SUPER CC pasa como 'válido' normal con score
        # alto: BIN real del catálogo (Chase) suma a la puntuación.
        from core.cc_generator import generate_cc
        card = generate_cc(issuer="visa", bank="chase")
        res = validate_card(card["cc"])
        self.assertTrue(res["valid"])
        self.assertEqual(res["verdict"], "válido")
        self.assertEqual(res["score"], 100)
        self.assertTrue(res["rules"]["real_bin"])

    def test_validate_card_reference(self):
        # Los ejemplos de Wikipedia (7992739871x) son ejemplos de LUHN de 11
        # dígitos, no tarjetas de 13+ — validate_card los marca como cortos,
        # pero el endpoint /api/reference los valida como ejemplos de Luhn.
        from core.cc_generator import validate_luhn
        self.assertTrue(validate_luhn("79927398713"))
        res = validate_card("79927398713")
        self.assertFalse(res["valid"])  # 11 dígitos: no es una tarjeta

    def test_reference_examples(self):
        ex = {e["card_number"]: e for e in reference_examples()}
        self.assertTrue(ex["79927398713"]["valid"])   # pasa Luhn
        self.assertTrue(ex["49927398716"]["valid"])   # válido según Wikipedia
        self.assertFalse(ex["49927398717"]["valid"])  # inválido según Wikipedia

    def test_validate_card_invalid_luhn(self):
        res = validate_card("4242424242424241")
        self.assertFalse(res["valid"])
        self.assertFalse(res["rules"]["luhn"])
        self.assertEqual(res["verdict"], "inválido")

    def test_validate_card_bad_length(self):
        # 14 dígitos Visa (no válido para Visa)
        res = validate_card("42424242424242")
        self.assertFalse(res["rules"]["length_ok"])

    def test_validate_card_known_test(self):
        res = validate_card("4242424242424242")
        self.assertEqual(res["verdict"], "test-card conocida")
        self.assertIsNotNone(res["rules"]["known_test"])

    def test_validate_card_suspicious(self):
        # Todos los dígitos iguales pero Luhn-válido no existe; usamos uno repetido
        res = validate_card("5555555555554444")
        self.assertIsNone(res["rules"]["suspicious"])

    def test_validate_batch_stats(self):
        nums = ["4242424242424242", "5555555555554444", "1234567890123456"]
        batch = validate_batch(nums)
        self.assertEqual(batch["total"], 3)
        self.assertEqual(batch["valid_count"], 2)
        self.assertEqual(batch["invalid_count"], 1)
        self.assertAlmostEqual(batch["valid_rate"], 66.7, delta=0.1)
        self.assertEqual(batch["by_brand"].get("Visa"), 1)

    def test_stream_millones(self):
        # Los streams permiten millones sin acumular en memoria
        from core.cc_generator import generate_cc_stream
        from core.extrapolator import extrapolate_stream
        gen = generate_cc_stream(count=1000)
        n = sum(1 for _ in gen)
        self.assertEqual(n, 1000)
        ext = extrapolate_stream("414720", count=500)
        n2 = sum(1 for _ in ext)
        self.assertEqual(n2, 500)
        # Verificar Luhn de una muestra
        gen = generate_cc_stream(count=50)
        from core.cc_generator import validate_luhn as vl
        self.assertTrue(all(vl(c["cc"]) for c in gen))

    def test_bin_probabilities(self):
        res = bin_probabilities("414720")
        self.assertTrue(res["valid"])
        self.assertEqual(res["bin"], "414720")
        self.assertEqual(res["account_len"], 9)
        self.assertEqual(res["total_accounts"], 10 ** 9)
        self.assertEqual(res["luhn_valid_count"], 10 ** 9)
        self.assertEqual(res["random_luhn_rate"], 0.1)

    def test_bin_probabilities_amex(self):
        res = bin_probabilities("378282")
        self.assertEqual(res["length"], 15)
        self.assertEqual(res["account_len"], 8)


class TestBinExtrapolator(unittest.TestCase):
    def test_generate_variants_1digit(self):
        vs = generate_variants("400127", 1)
        self.assertEqual(len(vs), 10)
        self.assertEqual(vs[0], "400120")
        self.assertEqual(vs[-1], "400129")
        self.assertTrue(all(len(v) == 6 for v in vs))

    def test_generate_variants_2digits(self):
        vs = generate_variants("400127", 2)
        self.assertEqual(len(vs), 100)
        self.assertEqual(vs[0], "400100")
        self.assertEqual(vs[-1], "400199")

    def test_generate_variants_invalid(self):
        with self.assertRaises(ValueError):
            generate_variants("123", 1)

    def test_check_local_found(self):
        r = check_local("400127")
        self.assertIsNotNone(r)
        self.assertTrue(r["found"])
        self.assertEqual(r["source"], "local")
        self.assertEqual(r["bank_name"], "Chase (JPMorgan)")

    def test_check_local_not_found(self):
        r = check_local("400120")
        self.assertIsNone(r)

    def test_extrapolate_bins_no_live(self):
        # Sin red: solo catálogo local (rápido y determinista)
        res = extrapolate_bins("400127", digits=1, live=False)
        self.assertEqual(res["total"], 10)
        self.assertEqual(res["live_calls"], 0)
        # 400127 está en el catálogo local
        bins_found = [r["bin"] for r in res["found"]]
        self.assertIn("400127", bins_found)
        self.assertGreaterEqual(res["found_count"], 1)
        for r in res["found"]:
            self.assertTrue(r["found"])

    def test_extrapolate_bins_checked_count(self):
        res = extrapolate_bins("400127", digits=1, live=False)
        self.assertEqual(len(res["checked"]), 10)
        # La semilla debe estar marcada como checked
        seed_entry = [e for e in res["checked"] if e["bin"] == "400127"][0]
        self.assertTrue(seed_entry["found"])

    def test_generate_variants_6_digits_2(self):
        # Últimos 2 de un BIN de 6: 400100..400199
        vs = generate_variants("400127", 2)
        self.assertEqual(len(vs), 100)
        self.assertEqual(vs[0], "400100")
        self.assertEqual(vs[-1], "400199")

    def test_generate_variants_8_digits_2(self):
        # Últimas 2 filas de un BIN de 8: 43311300..43311399
        vs = generate_variants("43311301", 2)
        self.assertEqual(len(vs), 100)
        self.assertEqual(vs[0], "43311300")
        self.assertEqual(vs[-1], "43311399")

    def test_generate_variants_8_digits_4(self):
        # Últimas 4 filas de un BIN de 8: 43310000..43319999
        vs = generate_variants("43311301", 4)
        self.assertEqual(len(vs), 10000)
        self.assertEqual(vs[0], "43310000")
        self.assertEqual(vs[-1], "43319999")

    def test_check_local_8_digits(self):
        # BIN de 8 dígitos de Truist (verificado en freebinchecker)
        r = check_local("43311301")
        self.assertIsNotNone(r)
        self.assertTrue(r["found"])
        self.assertEqual(r["bank_name"], "Truist Bank")
        self.assertEqual(r["type"], "debit")

    def test_extrapolate_8_digits_local(self):
        res = extrapolate_bins("43311301", digits=2, live=False)
        self.assertEqual(res["total"], 100)
        self.assertGreaterEqual(res["found_count"], 16)  # 43311301-17 de Truist
        self.assertEqual(res["live_calls"], 0)

    def test_analyze_8_digit_bin(self):
        res = analyze_bin("43311301")
        self.assertTrue(res["valid"])
        self.assertEqual(res["bin"], "43311301")
        self.assertEqual(res["bin_length"], 8)
        self.assertEqual(res["bank_name"], "Truist Bank")
        self.assertEqual(res["issuer"], "visa")


class TestCatalogs(unittest.TestCase):
    def test_issuers(self):
        issuers = get_all_issuers()
        codes = [i["code"] for i in issuers]
        for expected in ("visa", "mastercard", "amex", "discover", "jcb", "diners", "unionpay"):
            self.assertIn(expected, codes)

    def test_banks(self):
        banks = get_all_banks()
        self.assertTrue(len(banks) >= 10)
        codes = [b["code"] for b in banks]
        self.assertIn("chase", codes)
        self.assertIn("bofa", codes)
        self.assertIn("wells_fargo", codes)
        self.assertIn("citi", codes)

    def test_banks_by_issuer(self):
        banks = get_banks_by_issuer("visa")
        self.assertTrue(len(banks) >= 5)
        for b in banks:
            self.assertIn("types", b)

    def test_bin_for_bank(self):
        bin6 = get_bin_for_bank("visa", "chase")
        self.assertEqual(len(bin6), 6)
        self.assertEqual(get_issuer_by_bin(bin6), "visa")

    def test_bin_for_real_bank(self):
        bin6 = get_bin_for_bank("visa", "chase")
        self.assertEqual(len(bin6), 6)
        info = get_bank_info(bin6)
        self.assertEqual(info["bank_name"], "Chase (JPMorgan)")
        bin6 = get_bin_for_bank("visa", "citi", card_type="credit")
        self.assertEqual(len(bin6), 6)
        self.assertEqual(get_issuer_by_bin(bin6), "visa")


if __name__ == "__main__":
    unittest.main(verbosity=2)
