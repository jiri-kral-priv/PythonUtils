import argparse
from collections import deque
from contextlib import ExitStack
import re
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import requests

# --- NASTAVENÍ ---
START_URL = "https://adnovum.cz"
HLEDANY_TEXT = "ek-mediace.cz ~ rodina"
IGNOROVAT_MULTIMEDIA = True
ZOBRAZIT_UKAZKU = True
DELKA_KONTEXTU = 80
MAX_UKAZEK = 3
VYSTUPNI_SOUBOR = "nalezeno.txt"
# -----------------

MULTIMEDIA_PRIPONY = (
    "jpg", "jpeg", "jpe", "jfif", "png", "gif", "webp", "svg", "svgz",
    "bmp", "ico", "cur", "tif", "tiff", "avif", "heic", "heif", "apng",
    "mp4", "m4v", "webm", "ogv", "mov", "avi", "mkv", "wmv", "flv",
    "3gp", "mpeg", "mpg",
    "mp3", "wav", "ogg", "oga", "opus", "aac", "flac", "m4a", "wma",
    "weba", "mid", "midi",
)
_PRIPONY_RE = "(?:" + "|".join(MULTIMEDIA_PRIPONY) + ")"
_MULTIMEDIA_KONCOVKY = tuple(f".{pripona}" for pripona in MULTIMEDIA_PRIPONY)
_ATRIBUT_MEDIA_RE = re.compile(
    rf'(?i)(\b(?:src|href|poster|data-src|data-lazy-src|data-original|data-bg|data-background|data-background-image|background)\s*=\s*)'
    rf'(?:"[^"?#]*\.{_PRIPONY_RE}(?=[?#"])|\'[^\'?#]*\.{_PRIPONY_RE}(?=[?#\']))'
)
_URL_CSS_RE = re.compile(
    rf'(?i)(\burl\(\s*)(?:"[^"?#]*\.{_PRIPONY_RE}(?=[?#"])|\'[^\'?#]*\.{_PRIPONY_RE}(?=[?#\'])|[^)"\'?#\s][^)?#]*\.{_PRIPONY_RE}(?=[?#)\s]))'
)
_QUOTED_PATH_MEDIA_RE = re.compile(
    rf'(?i)(["\'])(?:https?:\\?/\\?/|\\?/\\?/|\.\.?\\?/|\\?/)[^\s"\'?#&\r\n]*\.{_PRIPONY_RE}(?=[?#&"\'\\])'
)
_URL_MEDIA_RE = re.compile(
    rf'(?i)(?:https?:\\?/\\?/|\\?/\\?/)[^\s"\'`<>\(\)\[\]\{{}}?#&;]+\.{_PRIPONY_RE}(?=$|[\s"\'`<>\(\)\[\]\{{}},;?&#=\\])'
)
_TOKEN_MEDIA_RE = re.compile(
    rf'(?i)[^\s"\'`<>\(\)\[\]\{{}},;?&#=]+\.{_PRIPONY_RE}(?=$|[\s"\'`<>\(\)\[\]\{{}},;?&#=\\])'
)


def _maskuj_hodnotu_s_prefixem(match):
    prefix = match.group(1)
    hodnota = match.group(0)[len(prefix):]
    if hodnota[0] in ('"', "'"):
        return prefix + hodnota[0] + " " * (len(hodnota) - 1)
    return prefix + " " * len(hodnota)


def odstran_multimedialni_cesty(html_kod):
    """Nahradí multimediální cesty a názvy souborů v HTML mezerami se zachováním délek."""
    text = _ATRIBUT_MEDIA_RE.sub(_maskuj_hodnotu_s_prefixem, html_kod)
    text = _URL_CSS_RE.sub(_maskuj_hodnotu_s_prefixem, text)
    text = _QUOTED_PATH_MEDIA_RE.sub(_maskuj_hodnotu_s_prefixem, text)
    text = _URL_MEDIA_RE.sub(lambda m: " " * len(m.group(0)), text)
    return _TOKEN_MEDIA_RE.sub(lambda m: " " * len(m.group(0)), text)


def _vytvor_ukazku(html_kod, start, end, delka_kontextu=DELKA_KONTEXTU):
    """Vrátí krátký jednořádkový výřez HTML kolem nalezeného výskytu."""
    od = max(0, start - delka_kontextu)
    do = min(len(html_kod), end + delka_kontextu)
    vyrez = " ".join(html_kod[od:do].split())
    prefix = "..." if od > 0 else ""
    suffix = "..." if do < len(html_kod) else ""
    return f"{prefix}{vyrez}{suffix}"


def najdi_shody(
    html_kod,
    hledany_text,
    ignorovat_multimedia=True,
    delka_kontextu=DELKA_KONTEXTU,
    max_ukazek=MAX_UKAZEK,
):
    """Vrátí dvojici (počet_nálezů, seznam_ukázek) v HTML (volitelně mimo multimédia)."""
    if not hledany_text:
        return 0, []

    prohledavany_text = (
        odstran_multimedialni_cesty(html_kod) if ignorovat_multimedia else html_kod
    )
    shody = list(
        re.finditer(re.escape(hledany_text), prohledavany_text, re.IGNORECASE)
    )
    ukazky = [
        _vytvor_ukazku(
            prohledavany_text, m.start(), m.end(), delka_kontextu=delka_kontextu
        )
        for m in shody[:max_ukazek]
    ]
    return len(shody), ukazky


def obsahuje_hledany_text(html_kod, hledany_text, ignorovat_multimedia=True):
    """Vrátí True, pokud HTML obsahuje hledaný text (volitelně mimo multimédia)."""
    pocet, _ = najdi_shody(
        html_kod,
        hledany_text,
        ignorovat_multimedia=ignorovat_multimedia,
        max_ukazek=0,
    )
    return pocet > 0


def je_multimedialni_url(url):
    """Vrátí True, pokud cesta v URL končí příponou multimediálního souboru."""
    return urlparse(url).path.lower().endswith(_MULTIMEDIA_KONCOVKY)


def _formatuj_nalez_radky(aktualni_url, pocet_nalezu, ukazky, zobrazit_ukazku):
    """Sestaví výstupní řádky pro jeden nalezený výskyt na stránce."""
    radky = [f"  [!] NALEZENO na stránce: {aktualni_url}"]
    if zobrazit_ukazku:
        for i, ukazka in enumerate(ukazky, start=1):
            radky.append(f"      [{i}] {ukazka}")
        doplnek = (
            f" (zobrazeno prvních {len(ukazky)})"
            if pocet_nalezu > len(ukazky)
            else ""
        )
        radky.append(f"      Celkem nálezů na stránce: {pocet_nalezu}{doplnek}")
    return radky


def _formatuj_souhrn_radky(hledany_text, pocet_navstivenych, nalezeno):
    """Sestaví závěrečný souhrn pro konzoli i výstupní soubor."""
    radky = [
        "=" * 50,
        f"HOTOVO. Procházeno celkem {pocet_navstivenych} stránek.",
    ]
    if nalezeno:
        celkem_vsech = sum(pocet for _, pocet in nalezeno)
        radky.append(
            f"Výraz '{hledany_text}' byl nalezen na {len(nalezeno)} stránkách "
            f"(celkem nálezů: {celkem_vsech}):"
        )
        for url, pocet in nalezeno:
            radky.append(f" - {url} (nálezů: {pocet})")
    else:
        radky.append(f"Výraz '{hledany_text}' nebyl nikde nalezen.")
    return radky


def _formatuj_nenalezeno_radky(nenalezeno):
    """Sestaví seznam testovaných stránek bez nálezu pro výstupní soubor."""
    radky = ["", f"Testované stránky bez nálezu ({len(nenalezeno)}):"]
    if nenalezeno:
        for url in nenalezeno:
            radky.append(f" - {url}")
    else:
        radky.append(" (žádné)")
    return radky


def najdi_odkazy(
    start_url,
    hledany_text,
    ignorovat_multimedia=IGNOROVAT_MULTIMEDIA,
    zobrazit_ukazku=ZOBRAZIT_UKAZKU,
    delka_kontextu=DELKA_KONTEXTU,
    max_ukazek=MAX_UKAZEK,
    vystupni_soubor=VYSTUPNI_SOUBOR,
):
    zakladni_domena = urlparse(start_url).netloc
    navstivene = set()
    fronta = deque([start_url])
    nalezeno = []
    nenalezeno = []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
    }

    print(f"Spouštím procházení webu: {start_url}")
    print(f"Hledám výraz: '{hledany_text}'")
    print(f"Ignorovat multimediální soubory: {'ano' if ignorovat_multimedia else 'ne'}")
    print(f"Zobrazit ukázky okolí nálezů: {'ano' if zobrazit_ukazku else 'ne'}")
    if vystupni_soubor:
        print(f"Výstupní soubor: {vystupni_soubor}")
    print("-" * 50)

    with ExitStack() as stack:
        soubor = (
            stack.enter_context(open(vystupni_soubor, "w", encoding="utf-8"))
            if vystupni_soubor
            else None
        )
        if soubor is not None:
            soubor.write(f"URL: {start_url}\n")
            soubor.write(f"Hledaný text: {hledany_text}\n")
            soubor.write(
                "Ignorovat multimediální soubory: "
                f"{'ano' if ignorovat_multimedia else 'ne'}\n"
            )
            soubor.write(
                "Zobrazit ukázky okolí nálezů: "
                f"{'ano' if zobrazit_ukazku else 'ne'}\n"
            )
            soubor.write("=" * 50 + "\n\n")
            soubor.flush()

        while fronta:
            aktualni_url = fronta.popleft()

            if aktualni_url in navstivene or je_multimedialni_url(aktualni_url):
                continue

            navstivene.add(aktualni_url)
            print(f"Procházím ({len(navstivene)}): {aktualni_url}")

            try:
                odpoved = requests.get(aktualni_url, headers=headers, timeout=10)
                # Kontrolujeme pouze HTML stránky (ignorujeme PDF, obrázky apod.)
                if "text/html" not in odpoved.headers.get("Content-Type", ""):
                    continue

                html_kod = odpoved.text

                # 1. Kontrola zdrojového kódu (zachytí odkazy, text i JS)
                pocet_nalezu, ukazky = najdi_shody(
                    html_kod,
                    hledany_text,
                    ignorovat_multimedia=ignorovat_multimedia,
                    delka_kontextu=delka_kontextu,
                    max_ukazek=max_ukazek if zobrazit_ukazku else 0,
                )
                if pocet_nalezu > 0:
                    radky_nalezu = _formatuj_nalez_radky(
                        aktualni_url, pocet_nalezu, ukazky, zobrazit_ukazku
                    )
                    for radek in radky_nalezu:
                        print(radek)
                    if soubor is not None:
                        soubor.write("\n".join(radky_nalezu) + "\n\n")
                        soubor.flush()
                    nalezeno.append((aktualni_url, pocet_nalezu))
                else:
                    nenalezeno.append(aktualni_url)

                # 2. Extrakce dalších interních odkazů k projití
                soup = BeautifulSoup(html_kod, "html.parser")
                for a_tag in soup.find_all("a", href=True):
                    odkaz = a_tag["href"]
                    plne_url = urljoin(aktualni_url, odkaz)
                    # Odstranění kotvy (#sekce) z URL
                    plne_url = plne_url.split("#")[0]

                    parsovane = urlparse(plne_url)

                    # Přidáme do fronty jen odkazy ze stejné domény (http/https)
                    if (
                        parsovane.netloc == zakladni_domena
                        and parsovane.scheme in ("http", "https")
                        and not je_multimedialni_url(plne_url)
                        and plne_url not in navstivene
                    ):
                        fronta.append(plne_url)

            except requests.RequestException as e:
                print(f"  [Chyba] Nepodařilo se načíst {aktualni_url}: {e}")

        souhrn = _formatuj_souhrn_radky(hledany_text, len(navstivene), nalezeno)
        print()
        for radek in souhrn:
            print(radek)
        if soubor is not None:
            radky_souboru = souhrn + _formatuj_nenalezeno_radky(nenalezeno)
            soubor.write("\n".join(radky_souboru) + "\n")
            print(f"Výsledky uloženy do souboru: {vystupni_soubor}")


def parse_args(argv=None):
    """Zpracuje argumenty příkazové řádky."""
    parser = argparse.ArgumentParser(
        description="Prohledá web a najde stránky obsahující hledaný text."
    )
    parser.add_argument(
        "--ignore-multimedia",
        action=argparse.BooleanOptionalAction,
        default=IGNOROVAT_MULTIMEDIA,
        help=(
            "Ignorovat hledaný text v cestách a názvech multimediálních "
            "souborů (výchozí: zapnuto)."
        ),
    )
    parser.add_argument(
        "--snippet",
        action=argparse.BooleanOptionalAction,
        default=ZOBRAZIT_UKAZKU,
        help=(
            "Zobrazit krátkou ukázku okolí prvních 3 nálezů a jejich počet "
            "(výchozí: zapnuto)."
        ),
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    najdi_odkazy(
        START_URL,
        HLEDANY_TEXT,
        ignorovat_multimedia=args.ignore_multimedia,
        zobrazit_ukazku=args.snippet,
    )