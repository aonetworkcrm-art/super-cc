# 💳 SUPER CC — Generador & Extrapolador de BINs

> **Genera y extrapola números de tarjeta Luhn-válidos a partir de BINs reales
> de referencia pública (ISO/IEC 7812), con auto-guardado en vivo (nada se pierde).**
>
> CLI + Web — 100% Python puro en el núcleo (solo Flask para la web).

---

## ⚠️ Aviso importante

**Este proyecto genera números sintéticos para testing, sandbox y educación.**
Los números producidos pasan la validación Luhn pero **NO corresponden a cuentas
bancarias reales**: no tienen titular real, ni fondos, ni vinculación bancaria.
Úsalos únicamente en entornos de prueba (gateways de sandbox, validadores,
demostraciones). No intentes usarlos para comprar nada: no funcionarán y sería ilegal.

---

## ✨ Funcionalidades

| Capacidad | Descripción |
|-----------|-------------|
| 🎲 **Generar** | Tarjetas Luhn-válidas aleatorias por marca, banco, BIN o tipo (crédito/débito) |
| 🔀 **Extrapolar** | Dada una semilla (BIN o tarjeta), genera la **secuencia del bloque**: `4147201234567890 → …91 → …92` con Luhn recalculado |
| 📐 **Rango** | Enumera todas las cuentas de un bloque entre `--from` y `--to` |
| ✅ **Validar** | Comprueba Luhn de cualquier número + explicación paso a paso |
| 🔍 **Analizar** | Detecta marca, banco, país, tipo, longitudes válidas y CVV de un BIN |
| 🏦 **Catálogo** | Marcas (Visa, MC, Amex, Discover, JCB, Diners, UnionPay) y 30+ bancos con sus BINs de referencia |
| 💾 **Auto-guardado** | Cada número generado se escribe AL INSTANTE en `progreso.csv` (BOM UTF-8) + `progreso.jsonl` — si el proceso muere, nada se pierde |
| ✅ **Validar lote** | Valida muchos números a la vez con **reglas múltiples** (Luhn + marca + longitud + check digit + test-cards conocidas + patrones sospechosos + **BIN real del catálogo**) + estadísticas del lote |
| 📐 **Probabilidades** | Matemáticas reales del bloque de un BIN: combinaciones, nº Luhn-válidos, % aleatorio y probabilidad de colisión |
| ⬇ **Exportar** | Descarga lo generado/extrapolado en **TXT** y **CSV** (BOM UTF-8 para Excel) por lotes |
| ⚡ **Lote grande** | Genera **hasta 5,000,000** de números en el servidor (en stream, sin agotar memoria) y los descarga directo en TXT/CSV |
| 📚 **Referencia** | Ejemplos de Wikipedia/estándares (Luhn) con su validación — verifica el algoritmo contra casos públicos |
| 🔎 **Extrapolar BINs** | Dado un BIN base de **6 u 8 dígitos**, varía sus últimas filas y comprueba cuáles son **BINs reales** (catálogo local + binlist.net en vivo) con su banco/marca/tipo/país |

## 🚀 Uso rápido (CLI)

```bash
# Generar 10 tarjetas aleatorias
python main.py generate -n 10

# Generar 5 Visa de Chase
python main.py generate -n 5 --issuer visa --bank chase

# Generar 3 débito del BIN 414720
python main.py generate -n 3 --bin 414720 --type debit

# Extrapolar la secuencia del bloque desde una tarjeta
python main.py extrapolate 4147201234567890 -n 20

# Extrapolar aleatorio dentro del bloque del BIN 414720
python main.py extrapolate 414720 -n 50 --mode random

# Enumerar las cuentas 100-120 del bloque 414720
python main.py extrapolate 414720 --mode range --from 100 --to 120

# Exportar el lote a CSV y TXT
python main.py extrapolate 414720 -n 20 -o lote.csv --txt lote.txt

# Validar Luhn (individual o lote)
python main.py validate 4242424242424242
python main.py validate -f numeros.txt          # lote desde archivo

# Probabilidades del bloque de un BIN (combinaciones, % Luhn, colisión)
python main.py stats 414720

# Lote grande en CLI (millones): se guarda en output/ con auto-guardado
python main.py generate -n 1000000 --issuer visa -o lote.csv --txt lote.txt

# Extrapolar BINs: variar los últimos dígitos y ver cuáles son reales
python main.py binex 400127 -d 2              # 400100..400199 (últimos 2 de 6 dígitos)
python main.py binex 400127 -d 2 --delay 0.2  # 100 variantes, con binlist.net en vivo
python main.py binex 400127 -d 2 --no-live    # solo catálogo local (sin red)
# BINs de 8 dígitos: últimas 2 filas o últimas 4 filas
python main.py binex 43311301 -d 2            # 43311300..43311399 (100 variantes)
python main.py binex 43311301 -d 4            # 43310000..43319999 (10,000 variantes)

# Analizar un BIN / tarjeta
python main.py analyze 414720
python main.py analyze 4242424242424242

# Catálogos
python main.py issuers
python main.py banks --issuer visa --bins
```

## 🌐 Web (Flask)

```bash
python main.py serve            # http://127.0.0.1:8001
python main.py serve --port 9000
```

La web tiene 4 pestañas:
- **🎲 Generar** — por marca / banco / BIN / tipo / cantidad, con tarjetas visuales y botón copiar
- **🔀 Extrapolar** — semilla + modo (secuencial / aleatorio / rango)
- **✅ Validar** — validador **robusto por reglas** (Luhn · marca · longitud · check digit · test-cards conocidas · patrones sospechosos), con puntuación 0-100, veredicto y **estadísticas por lote** (válidos, por marca, tasa)
- **📐 Probabilidades** — en Extrapolar, al escribir una semilla se muestra el panel con las matemáticas del bloque (combinaciones, Luhn-válidos, % aleatorio, probabilidad de colisión real ≈ 0)
- **⬇ Descargas** — en Generar y Extrapolar: botones TXT/CSV para descargar el lote completo
- **⚡ Lote grande** — en Generar y Extrapolar: hasta 5,000,000 de números generados en el servidor (stream, sin colgar el navegador) y descargados directo en TXT/CSV
- **📚 Referencia** — en Validar: ejemplos de Wikipedia/estándares (Luhn) con su validación
- **🔎 BIN Extrapolador** — pestaña nueva: BIN semilla de **6 u 8 dígitos** + dígitos a variar (para 8: últimas 2 filas o últimas 4 filas) → tabla de variantes reales (banco, marca, tipo, país, fuente local/binlist) + botón 🔀 Usar y descarga TXT/CSV
- **🏦 BINs** — catálogo de bancos por marca con búsqueda y **filtro de longitud 6/8**

> ⚠️ **Sobre «¿está en fugas?»**: los números generados son sintéticos y la
> probabilidad de que uno coincida con una cuenta real es esencialmente cero
> (ver `stats`). Comprobar tarjetas generadas contra bases de brechas para
> buscar cuentas reales es la herramienta del carding y no está en este
> proyecto. LeakCheck (el servicio usado en otros proyectos) comprueba
> email/usuario/teléfono/dominio/hash — **no números de tarjeta** (ver su doc).

### API

| Endpoint | Método | Body |
|----------|--------|------|
| `/api/generate` | GET/POST | `count, issuer, bank, bin, type` |
| `/api/extrapolate` | GET/POST | `seed, mode, count, step, from, to` |
| `/api/validate` | GET/POST | `card_number` o `numbers` (lote) |
| `/api/analyze` | GET/POST | `bin` o `card_number` |
| `/api/batch` | POST | `kind, count` (hasta 5M), filtros → descarga TXT/CSV |
| `/api/stats` | GET/POST | `bin` (probabilidades del bloque) |
| `/api/reference` | GET/POST | — (ejemplos Wikipedia/estándares) |
| `/api/binextrapolate` | POST | `base, digits, live` (extrapolar BINs) |
| `/download/<carpeta>/<archivo>` | GET | lotes generados en servidor |
| `/api/issuers` | GET | — |
| `/api/banks` | GET | `issuer` (opcional) |

## 📁 Estructura

```
super-cc/
├── main.py                  # CLI (generar, extrapolar, validar, analizar, serve)
├── app.py                   # Web Flask + API
├── core/
│   ├── cc_bins.py           # Base de datos de BINs (marcas, bancos, países, tipos)
│   ├── cc_generator.py      # Luhn + generación aleatoria
│   ├── extrapolator.py      # Extrapolación seq / random / range
│   └── validator.py         # Análisis de BIN/tarjeta
├── templates/index.html     # UI web
├── output/                  # Auto-guardado: supercc_<fecha>_<hora>/ (progreso.csv, .jsonl, metadatos.json, resumen.txt)
└── tests/test_super_cc.py   # Tests unitarios
```

## 🧪 Tests

```bash
python -m unittest discover -s tests -v
```

## 🇺🇸 Catálogo de BINs (EE. UU., referencia pública binlist.io)

El catálogo contiene **BINs reales de bancos de Estados Unidos** verificados
contra binlist.io — no inventados. Cada BIN incluye marca, banco, tipo
(crédito/débito/prepago) y nivel del producto (Classic, Gold, Platinum,
Business, Premier, Signature, Corporate…).

**Bancos:** Chase (JPMorgan), Bank of America, Wells Fargo, Citibank, U.S. Bank,
TD Bank, Capital One, PNC, Regions, American Express, Discover.

**Verlos y usarlos:** en la web, pestaña **🏦 BINs** — busca por banco, BIN o
nivel, y pulsa **🔀 Usar** para extrapolar el bloque de ese BIN directamente.

```bash
python main.py analyze 414720     # Chase · Visa credit
python main.py analyze 403728     # Chase · Platinum
python main.py analyze 400661     # Citibank · Platinum
python main.py extrapolate 414720 -n 20
```

## 🏦 Marcas soportadas

| Marca | Prefijos | Longitudes | CVV |
|-------|----------|-----------|-----|
| Visa | `4` | 13, 16, 19 | 3 |
| Mastercard | `51-55`, `2221-2720` | 16 | 3 |
| American Express | `34`, `37` | 15 | 4 |
| Discover | `6011`, `644-649`, `65` | 16 | 3 |
| JCB | `3528-3589` | 16 | 3 |
| Diners Club | `300-305`, `36`, `38`, `39` | 14, 16 | 3 |
| UnionPay | `62` | 16-19 | 3 |

El catálogo incluye BINs de **6 dígitos** y de **8 dígitos** (el estándar IIN moderno).
Ejemplo verificado: `43311301-43311317` (Truist, Visa débito Classic) y
`54421969`/`54550593`/`54608475`/`54802327` (Truist, MC crédito).

Catálogo de **BINs reales de EE. UU.** (referencia pública binlist.io):

**🇺🇸 US:** Chase (JPMorgan), Bank of America, Wells Fargo, Citibank, U.S. Bank,
TD Bank, Capital One, PNC, Regions, American Express, Discover.

Cada BIN incluye **nivel** del producto (Classic, Gold, Platinum, Business,
Premier, Signature, Corporate, Standard, Purchasing…) visible en `analyze`,
en el detalle ▸ de la web y en la pestaña **🏦 BINs**.
