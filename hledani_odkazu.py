from collections import deque
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import requests

# --- NASTAVENÍ ---
START_URL = "https://adnovum.cz"
HLEDANY_TEXT = "ek-mediace.cz"
# -----------------


def najdi_odkazy(start_url, hledany_text):
    zakladni_domena = urlparse(start_url).netloc
    navstivene = set()
    fronta = deque([start_url])
    nalezeno = []

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
    }

    print(f"Spouštím procházení webu: {start_url}")
    print(f"Hledám výraz: '{hledany_text}'\n" + "-" * 50)

    while fronta:
        aktualni_url = fronta.popleft()

        if aktualni_url in navstivene:
            continue

        navstivene.add(aktualni_url)
        print(f"Procházím ({len(navstivene)}): {aktualni_url}")

        try:
            odpoved = requests.get(aktualni_url, headers=headers, timeout=10)
            # Kontrolujeme pouze HTML stránky (ignorujeme PDF, obrázky apod.)
            if "text/html" not in odpoved.headers.get("Content-Type", ""):
                continue

            html_kod = odpoved.text

            # 1. Kontrola celého zdrojového kódu (zachytí odkazy, text i JS)
            if hledany_text.lower() in html_kod.lower():
                print(f"  [!] NALEZENO na stránce: {aktualni_url}")
                nalezeno.append(aktualni_url)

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
                    and plne_url not in navstivene
                ):
                    fronta.append(plne_url)

        except requests.RequestException as e:
            print(f"  [Chyba] Nepodařilo se načíst {aktualni_url}: {e}")

    print("\n" + "=" * 50)
    print(f"HOTOVO. Procházeno celkem {len(navstivene)} stránek.")
    if nalezeno:
        print(f"Výraz '{hledany_text}' byl nalezen na těchto URL:")
        for url in nalezeno:
            print(f" - {url}")
    else:
        print(f"Výraz '{hledany_text}' nebyl nikde nalezen.")


if __name__ == "__main__":
    najdi_odkazy(START_URL, HLEDANY_TEXT)