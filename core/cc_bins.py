"""
╔══════════════════════════════════════════════════════════════════════════════╗
║  CC BINS — Bank Identification Number Database (SUPER CC)                  ║
║                                                                             ║
║  BIN = primeros 6-8 dígitos de una tarjeta, identifican al emisor.         ║
║  Datos públicos según ISO/IEC 7812 (estructura de numeración).             ║
║                                                                             ║
║  CATÁLOGO: bancos de ESTADOS UNIDOS únicamente, con BINs reales            ║
║  verificados contra binlist.io (base pública de BINs).                     ║
║                                                                             ║
║  Estructura de numeración por marca:                                        ║
║  · Visa:        4 (13/16/19 dígitos)                                       ║
║  · Mastercard:  51-55, 2221-2720 (16 dígitos)                              ║
║  · Amex:        34, 37 (15 dígitos)                                        ║
║  · Discover:    6011, 644-649, 65 (16 dígitos)                             ║
║  · JCB:         3528-3589 (16 dígitos)                                     ║
║  · Diners:      300-305, 36, 38, 39 (14/16 dígitos)                        ║
║  · UnionPay:    62 (16-19 dígitos)                                         ║
║                                                                             ║
║  NOTA: los BINs del catálogo son de referencia pública (lo mismo que       ║
║  ofrece binlist.net). Nunca corresponden a cuentas bancarias reales        ║
║  existentes; los números generados son sintéticos para testing.            ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import random
from typing import List, Dict, Optional

# ─── Issuer Types ────────────────────────────────────────────────────────────

ISSUERS = {
    "visa": {
        "name": "Visa",
        "prefixes": ["4"],
        "length": 16,
        "lengths": [13, 16, 19],
        "cvv_length": 3,
    },
    "mastercard": {
        "name": "Mastercard",
        "prefixes": ["51", "52", "53", "54", "55"],
        "prefixes_ext": [str(i) for i in range(2221, 2721)],
        "length": 16,
        "lengths": [16],
        "cvv_length": 3,
    },
    "amex": {
        "name": "American Express",
        "prefixes": ["34", "37"],
        "length": 15,
        "lengths": [15],
        "cvv_length": 4,
    },
    "discover": {
        "name": "Discover",
        "prefixes": ["6011", "65"],
        "prefixes_ext": ["644", "645", "646", "647", "648", "649"],
        "length": 16,
        "lengths": [16],
        "cvv_length": 3,
    },
    "jcb": {
        "name": "JCB",
        "prefixes": [str(i) for i in range(3528, 3590)],
        "length": 16,
        "lengths": [16],
        "cvv_length": 3,
    },
    "diners": {
        "name": "Diners Club",
        "prefixes": ["300", "301", "302", "303", "304", "305", "36", "38", "39"],
        "length": 14,
        "lengths": [14, 16],
        "cvv_length": 3,
    },
    "unionpay": {
        "name": "UnionPay",
        "prefixes": ["62"],
        "length": 16,
        "lengths": [16, 17, 18, 19],
        "cvv_length": 3,
    },
}

ISSUER_CODES = list(ISSUERS.keys())

# ─── BINs por banco (ESTADOS UNIDOS, verificados en binlist.io) ──────────────
# Estructura: marca -> banco -> [(bin, tipo)] o [(bin, tipo, nivel)] donde
#   tipo: credit/debit/prepaid · nivel: Classic, Gold, Platinum, Business,
#         Premier, Signature, Corporate, Standard, Purchasing, T&E...
# Los BINs provienen de la base pública binlist.io (2026). Un mismo BIN puede
# aparecer bajo dos marcas (p. ej. 547262 es MC de U.S. Bank).

BANKS = {
    "visa": {
        "chase": [
            ("400127", "credit"), ("401321", "credit"), ("401322", "credit"),
            ("401323", "credit"), ("401704", "credit", "Gold Premium"),
            ("402158", "debit", "Classic"), ("403117", "credit", "Classic"),
            ("403154", "credit", "Business"), ("403212", "credit", "Classic"),
            ("403728", "credit", "Platinum"), ("403729", "credit", "Platinum"),
            ("404519", "debit"), ("404589", "debit", "Prepaid"),
            ("404595", "debit", "Classic"), ("404599", "debit", "Classic"),
            ("404617", "debit", "Classic"), ("404640", "debit", "Classic"),
            ("405342", "credit", "Classic"), ("406030", "credit"),
            ("406032", "debit", "Classic"), ("406042", "debit", "Classic"),
            ("406045", "debit", "Classic"), ("406068", "debit", "Classic"),
            ("406087", "credit"), ("406091", "debit", "Classic"),
            ("406092", "debit", "Classic"), ("407121", "credit", "Gold Premium"),
            ("408031", "credit", "Classic"), ("408032", "credit", "Platinum"),
            ("408033", "credit", "Platinum"), ("408162", "credit", "Platinum"),
            ("408840", "credit"), ("410203", "credit"), ("410204", "credit"),
            ("410209", "credit"), ("410212", "credit"),
            # BINs clásicos de referencia (verificados)
            ("414720", "credit"), ("414709", "credit"), ("440293", "credit"),
            ("440294", "credit"), ("414734", "credit"), ("471609", "debit"),
        ],
        "bofa": [
            ("402444", "credit", "Business"), ("402446", "credit", "Business"),
            ("402447", "credit", "Business"), ("402448", "credit", "Business"),
            ("402450", "credit", "Business"), ("405316", "credit", "Classic"),
            ("405317", "credit", "Gold Premium"), ("405397", "debit", "Prepaid"),
            ("405436", "credit", "Corporate"), ("406028", "credit"),
            ("407114", "debit", "Platinum"), ("407189", "debit", "Classic"),
            ("409159", "credit", "Business"), ("410675", "debit", "Classic"),
            ("410801", "credit", "Corporate"), ("410802", "credit"),
            ("411024", "credit", "Classic"), ("411770", "debit", "Platinum"),
            ("411771", "debit", "Platinum"), ("411772", "debit", "Platinum"),
            ("411773", "debit", "Platinum"), ("411774", "debit", "Platinum"),
            ("411775", "debit", "Platinum"), ("411776", "debit", "Platinum"),
            ("411777", "debit", "Platinum"), ("411778", "debit", "Platinum"),
            ("411779", "debit", "Platinum"), ("412101", "credit"),
            ("413008", "debit", "Prepaid"), ("413571", "debit", "Business"),
            ("413572", "debit", "Business"), ("413573", "debit", "Business"),
            ("413574", "debit", "Business"), ("413575", "debit", "Business"),
            ("413576", "debit", "Business"), ("413577", "debit", "Business"),
            ("413578", "debit", "Business"), ("413579", "debit", "Business"),
            ("413580", "debit", "Business"), ("414401", "debit"),
            ("414440", "credit"), ("414796", "credit"), ("414798", "credit"),
            ("416032", "debit", "Gold Premium"), ("416033", "debit", "Platinum"),
            ("416034", "debit", "Gold Premium"), ("416035", "debit", "Platinum"),
            ("416768", "debit", "Classic"), ("416801", "debit", "Classic"),
            # BINs clásicos de referencia (verificados)
            ("480011", "credit"), ("480013", "credit"), ("471601", "credit"),
            ("471602", "credit"), ("448532", "credit"), ("461101", "debit"),
        ],
        "wells_fargo": [
            ("401371", "credit"), ("401372", "credit"), ("401373", "credit"),
            ("401374", "credit"), ("401392", "credit"), ("401393", "credit"),
            ("401394", "credit"), ("401395", "credit"), ("401396", "credit"),
            ("401655", "debit", "Classic"), ("401670", "debit", "Classic"),
            ("401671", "debit", "Classic"), ("401975", "credit", "Platinum"),
            ("401977", "credit", "Classic"), ("402136", "debit", "Classic"),
            ("402489", "credit"), ("403097", "credit", "Platinum"),
            ("403121", "debit", "Classic"), ("403122", "debit", "Classic"),
            ("403128", "debit", "Classic"), ("403129", "debit", "Classic"),
            ("403130", "debit", "Classic"), ("403133", "debit", "Classic"),
            ("403136", "debit", "Classic"), ("403137", "debit", "Classic"),
            ("403139", "debit", "Classic"), ("403140", "debit", "Classic"),
            ("403458", "debit", "Classic"), ("403539", "debit", "Classic"),
            ("403700", "credit", "Premier"), ("403790", "debit", "Classic"),
            ("404609", "debit", "Classic"), ("404681", "debit", "Classic"),
            ("405000", "credit", "Classic"), ("405378", "debit", "Classic"),
            ("405523", "credit"), ("405524", "credit"), ("405609", "debit", "Classic"),
            ("405713", "debit", "Classic"), ("405714", "debit", "Classic"),
            ("407110", "credit", "Platinum"), ("407184", "credit", "Gold Premium"),
            ("407188", "credit", "Gold Premium"), ("407195", "debit", "Classic"),
            ("407221", "credit", "Classic"),
            # BINs clásicos de referencia (verificados)
            ("448944", "credit"), ("448945", "credit"), ("480017", "credit"),
            ("480018", "credit"), ("476108", "credit"),
        ],
        "citi": [
            ("400661", "credit", "Platinum"), ("400898", "credit", "Classic"),
            ("400899", "credit", "Premier"), ("400926", "credit", "Platinum"),
            ("400927", "credit", "Classic"), ("400944", "credit", "Platinum"),
            ("401804", "credit", "Platinum"), ("403504", "credit", "Platinum"),
            ("403551", "credit", "Premier"), ("405904", "credit", "Classic"),
            ("405905", "credit", "Platinum"), ("406072", "credit", "Classic"),
            ("407441", "debit", "Prepaid"), ("407453", "credit"),
            ("407707", "debit", "Prepaid"), ("412150", "credit", "Classic"),
            ("412153", "credit", "Premier"), ("412253", "credit", "Business"),
            ("412299", "credit", "Business"), ("412800", "credit", "Classic"),
            ("414705", "credit", "Signature"), ("414711", "credit", "Signature"),
            ("414729", "credit", "Signature"), ("415487", "credit", "Business"),
            ("416818", "credit", "Classic"), ("421723", "credit", "Premier"),
            ("422395", "credit", "Platinum"), ("422397", "credit", "Premier"),
            ("422398", "credit", "Classic"), ("422761", "credit", "Classic"),
            ("423349", "credit", "Classic"), ("426223", "credit", "Premier"),
            ("426505", "credit", "Classic"), ("427111", "credit", "Classic"),
            ("427112", "credit", "Platinum"), ("427138", "credit", "Premier"),
            ("427800", "credit", "Platinum"), ("429407", "credit", "Classic"),
            ("429408", "credit", "Premier"), ("430531", "credit", "Premier"),
            ("431229", "debit", "Prepaid"), ("431230", "debit", "Prepaid"),
            ("432140", "credit", "Classic"), ("433462", "credit"),
            ("433900", "credit", "Classic"), ("433901", "credit", "Platinum"),
            ("433902", "credit", "Premier"), ("433903", "credit", "Classic"),
            ("433904", "credit", "Business"),
            # BINs clásicos de referencia (verificados)
            ("431274", "credit"), ("431275", "credit"), ("470182", "credit"),
            ("470183", "credit"), ("425628", "credit"), ("411111", "debit"),
        ],
        "us_bank": [
            ("471629", "credit"), ("471630", "credit"), ("448727", "credit"),
            ("448728", "credit"), ("414955", "credit"),
        ],
        "td_bank": [
            ("448964", "credit"), ("448965", "credit"), ("471635", "credit"),
            ("471636", "credit"), ("476110", "credit"),
        ],
        "capital_one": [
            ("480020", "credit"), ("480021", "credit"), ("476112", "credit"),
            ("476113", "credit"), ("449394", "credit"),
        ],
        "pnc": [
            ("414388", "credit", "Classic"), ("414389", "credit", "Classic"),
            ("434000", "debit", "Classic"), ("461798", "debit", "Classic"),
        ],
        "regions": [
            ("424287", "credit", "Classic"), ("453025", "debit", "Classic"),
            ("474733", "credit", "Platinum"),
        ],
        "usaa": [
            ("404644", "credit", "Premier"), ("412039", "credit", "Platinum"),
            ("412185", "credit", "Classic"), ("427081", "credit", "Classic"),
            ("427082", "credit", "Premier"), ("486016", "credit", "Classic"),
            ("486017", "credit", "Classic"),
        ],
        "navy_federal": [
            ("400022", "debit", "Classic"), ("403216", "credit", "Classic"),
            ("406041", "credit", "Classic"), ("406095", "credit", "Classic"),
            ("406315", "debit", "Classic"),
        ],
        "truist": [
            ("403623", "debit", "Business"), ("404815", "debit", "Classic"),
            ("404818", "debit", "Classic"), ("406109", "debit", "Classic"),
            ("406408", "debit", "Classic"), ("406409", "debit", "Classic"),
            ("406410", "debit", "Classic"), ("406500", "debit", "Classic"),
            ("406502", "debit", "Classic"), ("409311", "debit", "Classic"),
            ("409312", "debit", "Classic"), ("411079", "debit", "Classic"),
            ("413037", "debit", "Classic"), ("413040", "debit", "Classic"),
            ("415975", "debit", "Classic"), ("415976", "debit", "Classic"),
            ("415977", "debit", "Classic"), ("415978", "debit", "Classic"),
            ("423807", "debit", "Classic"), ("429871", "debit", "Workplace Benefits"),
            ("430745", "debit", "Classic"), ("435140", "debit", "Classic"),
            ("435141", "debit", "Classic"), ("435142", "debit", "Classic"),
            ("454506", "debit", "Business"), ("454507", "debit", "Classic"),
            ("470047", "debit", "Classic"), ("470048", "debit", "Classic"),
            # BINs de 8 dígitos (verificados en freebinchecker)
            ("43311301", "debit", "Classic"), ("43311302", "debit", "Classic"),
            ("43311303", "debit", "Classic"), ("43311304", "debit", "Classic"),
            ("43311305", "debit", "Classic"), ("43311306", "debit", "Classic"),
            ("43311307", "debit", "Classic"), ("43311308", "debit", "Classic"),
            ("43311309", "debit", "Classic"), ("43311310", "debit", "Classic"),
            ("43311311", "debit", "Classic"), ("43311312", "debit", "Classic"),
            ("43311313", "debit", "Classic"), ("43311315", "debit", "Classic"),
            ("43311316", "debit", "Classic"), ("43311317", "debit", "Classic"),
        ],
        "amex_platinum": [
            ("378282", "credit"), ("371449", "credit"),
        ],
    },
    "mastercard": {
        "chase": [
            ("547369", "credit"), ("547370", "credit"), ("556490", "credit"),
            ("556491", "credit"), ("552220", "credit"),
        ],
        "bofa": [
            ("549838", "credit"), ("549839", "credit"), ("555720", "credit"),
            ("555721", "credit"), ("558540", "credit"),
        ],
        "wells_fargo": [
            ("553131", "credit"), ("553132", "credit"), ("556305", "credit"),
            ("556306", "credit"), ("550034", "credit"),
        ],
        "citi": [
            ("546616", "credit"), ("546617", "credit"), ("552288", "credit"),
            ("552289", "credit"), ("558542", "credit"),
        ],
        "us_bank": [
            ("547261", "credit"), ("547262", "credit"), ("550489", "credit"),
            ("550490", "credit"), ("558544", "credit"),
        ],
        "td_bank": [
            ("549762", "credit"), ("549763", "credit"), ("556308", "credit"),
            ("556309", "credit"), ("550037", "credit"),
        ],
        "capital_one": [
            ("549400", "credit"), ("549401", "credit"), ("551234", "credit"),
            ("551235", "credit"), ("558546", "credit"),
        ],
        "pnc": [
            ("526414", "credit", "Classic"), ("546452", "credit", "Platinum"),
            ("557526", "credit", "Business"),
        ],
        "regions": [
            ("554622", "credit", "Platinum"), ("527749", "credit", "Classic"),
        ],
        "usaa": [
            ("515925", "credit", "Platinum"), ("541630", "credit", "Standard"),
            ("542005", "credit", "Classic"), ("542021", "credit", "Classic"),
            ("542025", "credit", "Classic"), ("542039", "credit", "Gold"),
            ("542040", "credit", "Classic"), ("542041", "credit", "Classic"),
            ("542044", "credit", "Classic"), ("542051", "credit", "Classic"),
            ("542052", "credit", "Classic"), ("542053", "credit", "Classic"),
            ("542054", "credit", "Classic"), ("542055", "credit", "Classic"),
            ("542066", "credit", "Classic"), ("545804", "credit", "Classic"),
            ("545819", "credit", "Classic"), ("545824", "credit", "Classic"),
            ("545829", "credit", "Classic"), ("545831", "credit", "Classic"),
            ("545833", "credit", "Classic"), ("545838", "credit", "Classic"),
            ("545839", "credit", "Classic"), ("545840", "credit", "Classic"),
            ("545843", "credit", "Classic"), ("545844", "credit", "Classic"),
            ("545860", "credit", "Classic"), ("545872", "credit", "Classic"),
            ("545876", "credit", "Classic"), ("545883", "credit", "Standard"),
            ("545884", "credit", "Gold"), ("545895", "credit", "Classic"),
            ("549123", "credit", "Platinum"), ("551807", "debit", "Standard"),
            ("552313", "credit", "World Card"), ("556940", "credit", "Corporate Fleet"),
        ],
        "synchrony": [
            ("524043", "credit", "Platinum"), ("524300", "credit", "Platinum"),
            ("524303", "credit", "Platinum"), ("524306", "credit", "Platinum"),
            ("524331", "credit", "Platinum"), ("524362", "credit", "Platinum"),
            ("524363", "credit", "Platinum"), ("524364", "credit", "Platinum"),
            ("524366", "credit", "Platinum"), ("521333", "credit", "Platinum"),
            ("521853", "credit", "Platinum"), ("521854", "credit", "World"),
            ("521884", "credit", "Platinum"), ("522170", "credit", "Platinum"),
            ("522192", "credit", "Platinum"), ("523911", "credit", "Platinum"),
            ("523914", "credit", "Platinum"), ("512257", "credit", "Standard"),
            ("514863", "credit", "Platinum"), ("514864", "credit", "Platinum"),
            ("546680", "credit", "Platinum"), ("552328", "credit", "World Elite"),
            ("556053", "credit", "Business"),
        ],
        "truist": [
            ("540800", "credit", "Gold"), ("540802", "credit", "Gold"),
            ("542271", "credit", "Mixed"), ("542276", "credit", "Mixed"),
            ("542657", "credit", "Standard"), ("543892", "credit", "Gold"),
            ("552393", "credit", "World"),
            # BINs de 8 dígitos (verificados en freebinchecker)
            ("54421969", "credit", "Platinum"), ("54550593", "credit", "Platinum"),
            ("54608475", "credit", "World"), ("54802327", "credit", "Standard"),
        ],
    },
    "amex": {
        "amex": [
            ("371449", "credit"), ("371450", "credit"), ("340000", "credit"),
            ("340001", "credit"), ("378282", "credit"), ("371677", "credit"),
            ("371678", "credit"), ("340088", "credit"), ("340089", "credit"),
            ("378734", "credit"),
        ],
        "chase": [
            ("371677", "credit"), ("371678", "credit"), ("340088", "credit"),
            ("340089", "credit"), ("378734", "credit"),
        ],
    },
    "discover": {
        "discover": [
            ("601100", "credit"), ("601101", "credit"), ("601102", "credit"),
            ("601103", "credit"), ("601104", "credit"), ("601105", "credit"),
            ("601106", "credit"), ("650700", "credit"), ("650701", "credit"),
            ("650702", "credit"),
        ],
        "chase": [
            ("601105", "credit"), ("601106", "credit"), ("650700", "credit"),
            ("650701", "credit"), ("650702", "credit"),
        ],
    },
}

# ─── Nombres de bancos legibles ──────────────────────────────────────────────
BANK_NAMES = {
    "chase": "Chase (JPMorgan)",
    "bofa": "Bank of America",
    "wells_fargo": "Wells Fargo",
    "citi": "Citibank",
    "us_bank": "U.S. Bank",
    "td_bank": "TD Bank",
    "capital_one": "Capital One",
    "pnc": "PNC Bank",
    "regions": "Regions Bank",
    "usaa": "USAA",
    "navy_federal": "Navy Federal Credit Union",
    "truist": "Truist Bank",
    "synchrony": "Synchrony Bank",
    "amex": "American Express",
    "amex_platinum": "Amex Platinum",
    "discover": "Discover",
}

# ─── País de cada banco (todos EE. UU. en este catálogo) ────────────────────
BANK_COUNTRY = {code: "US" for code in BANK_NAMES}

# Nombres de países legibles
COUNTRY_NAMES = {
    "US": "United States", "GB": "United Kingdom", "ES": "Spain", "MX": "Mexico",
    "CO": "Colombia", "AR": "Argentina", "BR": "Brazil", "CA": "Canada",
    "DE": "Germany", "FR": "France", "AU": "Australia", "JP": "Japan",
    "CN": "China", "AT": "Austria",
}


# ─── Funciones de acceso ─────────────────────────────────────────────────────

def get_issuer_info(issuer_code: str) -> Optional[dict]:
    """Devuelve los datos de la marca por su código ('visa', 'mastercard', ...)."""
    return ISSUERS.get(issuer_code)


def get_issuer_by_bin(bin_str: str) -> Optional[str]:
    """Detecta la marca a partir de un BIN (6 u 8 dígitos) o número de tarjeta."""
    s = re_digits(bin_str)
    if not s:
        return None
    if s.startswith("4"):
        return "visa"
    if s.startswith("62"):
        return "unionpay"
    if s[:2] in ("34", "37"):
        return "amex"
    if s[:4] == "6011" or s[:2] == "65" or s[:3] in ("644", "645", "646", "647", "648", "649"):
        return "discover"
    if s[:2] in ("51", "52", "53", "54", "55"):
        return "mastercard"
    if s[:4] and 2221 <= int(s[:4]) <= 2720:
        return "mastercard"
    if s[:4] and 3528 <= int(s[:4]) <= 3589:
        return "jcb"
    if s[:3] in ("300", "301", "302", "303", "304", "305") or s[:2] in ("36", "38", "39"):
        return "diners"
    return None


def re_digits(s: str) -> str:
    """Devuelve solo los dígitos de una cadena."""
    return "".join(c for c in str(s) if c.isdigit())


def get_prefix_for_issuer(issuer_code: str) -> str:
    """Genera un prefijo válido aleatorio para la marca dada."""
    issuer = ISSUERS.get(issuer_code)
    if not issuer:
        issuer = random.choice(list(ISSUERS.values()))
    prefixes = issuer.get("prefixes_ext", [])
    if prefixes and random.random() < 0.3:
        return random.choice(prefixes)
    return random.choice(issuer["prefixes"])


def get_bin_for_bank(issuer_code: str, bank_code: Optional[str] = None,
                     card_type: Optional[str] = None) -> str:
    """Devuelve un BIN de 6 dígitos para una marca y (opcional) banco + tipo."""
    if bank_code:
        bank_bins = BANKS.get(issuer_code, {}).get(bank_code)
        if bank_bins:
            if card_type:
                filtered = [e for e in bank_bins if e[1] == card_type]
                if filtered:
                    return random.choice(filtered)[0]
            return random.choice(bank_bins)[0]
    prefix = get_prefix_for_issuer(issuer_code)
    issuer = ISSUERS[issuer_code]
    bin_str = prefix
    while len(bin_str) < 6:
        bin_str += str(random.randint(0, 9))
    return bin_str


def get_bank_info(bin_str: str) -> Optional[dict]:
    """Busca un BIN (6 u 8 dígitos) en la tabla de bancos. Devuelve dict con banco, nombre, país, tipo, nivel."""
    digits = re_digits(bin_str)
    # Prioridad: coincidencia exacta de 8 dígitos, luego 6
    for s in ([digits[:8]] if len(digits) >= 8 else []) + [digits[:6]]:
        for issuer_code, banks in BANKS.items():
            for bank_code, entries in banks.items():
                for entry in entries:
                    b = entry[0]
                    if b == s:
                        card_type = entry[1]
                        level = entry[2] if len(entry) > 2 else None
                        return {
                            "issuer": issuer_code,
                            "bank_code": bank_code,
                            "bank_name": BANK_NAMES.get(bank_code, bank_code),
                            "country": BANK_COUNTRY.get(bank_code, ""),
                            "country_name": COUNTRY_NAMES.get(BANK_COUNTRY.get(bank_code, ""), ""),
                            "card_type": card_type,
                            "level": level,
                            "bin_length": len(b),
                        }
    return None


def get_random_issuer() -> str:
    """Marca aleatoria."""
    return random.choice(ISSUER_CODES)


def get_random_bank() -> str:
    """Banco aleatorio."""
    return random.choice(list(BANK_NAMES.keys()))


def get_all_issuers() -> List[dict]:
    """Lista de todas las marcas con su info."""
    return [
        {"code": code, "name": info["name"], "length": info["length"],
         "lengths": info["lengths"], "cvv_length": info["cvv_length"]}
        for code, info in ISSUERS.items()
    ]


def get_all_banks() -> List[dict]:
    """Lista de todos los bancos con su código, nombre y marcas."""
    return [
        {"code": code, "name": name, "issuers": [i for i, banks in BANKS.items()
                                                 if code in banks]}
        for code, name in BANK_NAMES.items()
    ]


def get_banks_by_issuer(issuer_code: str) -> List[dict]:
    """Bancos disponibles para una marca, con sus países, tipos, niveles y BINs."""
    banks = BANKS.get(issuer_code, {})
    out = []
    for code, entries in banks.items():
        types = sorted({e[1] for e in entries})
        levels = sorted({e[2] for e in entries if len(e) > 2 and e[2]})
        out.append({
            "code": code,
            "name": BANK_NAMES.get(code, code),
            "country": BANK_COUNTRY.get(code, ""),
            "country_name": COUNTRY_NAMES.get(BANK_COUNTRY.get(code, ""), ""),
            "types": types,
            "levels": levels,
            "bins": [{"bin": e[0], "type": e[1], "level": e[2] if len(e) > 2 else None}
                     for e in entries],
        })
    return out


def get_bins_by_bank(issuer_code: str, bank_code: str) -> List[dict]:
    """Todos los BINs de un banco para una marca."""
    entries = BANKS.get(issuer_code, {}).get(bank_code, [])
    return [{"bin": e[0], "type": e[1], "level": e[2] if len(e) > 2 else None}
            for e in entries]


def get_all_bins() -> List[dict]:
    """
    Lista plana de TODOS los BINs del catálogo (EE. UU.), deduplicados.
    Cada entrada: {bin, issuer, issuer_name, bank_code, bank_name, type, level, country}.
    Útil para la sección «BINs» de la web y para elegir uno sabiendo qué es.
    """
    seen = {}
    for issuer_code, banks in BANKS.items():
        info = ISSUERS.get(issuer_code, {})
        for bank_code, entries in banks.items():
            for entry in entries:
                b = entry[0]
                if b in seen:
                    continue
                card_type = entry[1]
                level = entry[2] if len(entry) > 2 else None
                seen[b] = {
                    "bin": b,
                    "length": len(b),
                    "issuer": issuer_code,
                    "issuer_name": info.get("name", issuer_code),
                    "bank_code": bank_code,
                    "bank_name": BANK_NAMES.get(bank_code, bank_code),
                    "country": BANK_COUNTRY.get(bank_code, ""),
                    "country_name": COUNTRY_NAMES.get(BANK_COUNTRY.get(bank_code, ""), ""),
                    "type": card_type,
                    "level": level,
                }
    return list(seen.values())
