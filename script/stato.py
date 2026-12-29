"""3. Segna per ogni decreto in quali elenchi successivi manca ancora (serve pdftotext)."""

import html
import json
import pathlib
import re
import subprocess

QUI = pathlib.Path(__file__).resolve().parents[1]
FONTI = QUI / "fonti"
NUMERO = r"(?:\d{1,3}(?:\.\d{3})+|0)"
PDF_2025 = {"feb25": "2025-02", "mag25": "2025-05", "nov25": "2025-11"}
# Totali stampati nei dossier: numero di decreti e somma sul 2025, in euro.
ATTESI = {
    "feb25": (63, 3_025_818_400),
    "mag25": (52, 1_365_278_400),
    "nov25": (33, 604_150_000),
    "feb26": (26, 172_650_000),
    "mag26": (21, 161_750_000),
}


def elenco_2026(file: str, prima: int, ultima: int) -> dict[int, int]:
    """Nei dossier del 2026 la tabella si legge dal testo: qui le righe dell'allegato."""
    testo = subprocess.run(["pdftotext", "-layout", FONTI / file, "-"], capture_output=True, check=True, text=True).stdout
    trovati = {}
    for riga in testo.split("\n")[prima - 1 : ultima]:
        m = re.match(rf"\s*\d{{1,2}}\s.*?comma\s+(\d+).*?({NUMERO})\s+{NUMERO}\s+{NUMERO}\s*$", riga)
        if m:
            trovati[int(m[1])] = int(m[2].replace(".", ""))
    return trovati


def comma(riga: dict) -> int:
    numero = int(re.search(r"\d+", riga["comma"])[0])
    # Il comma 403 porta attaccato il numero della nota a piè di pagina.
    return 403 if numero in (4031, 4035) else numero


def main() -> None:
    dossier = json.loads((QUI / "dati/decreti_nei_dossier.json").read_text(encoding="utf-8"))
    letti = {nome: {comma(r): r["v"][0] for r in dossier[quando]} for nome, quando in PDF_2025.items()}
    letti["feb26"] = elenco_2026("CP0226A.pdf", 7515, 7849)
    letti["mag26"] = elenco_2026("CP0526a.pdf", 7577, 7839)
    for nome in ("feb26", "mag26"):
        # Per il comma 225 i dossier del 2026 stampano 1.000.000 nella riga ma ne sommano 400.000,
        # l'importo del dossier di febbraio 2025 e del rendiconto.
        if letti[nome][225] != 1_000_000:
            raise SystemExit(f"{nome}: il comma 225 è cambiato")
        letti[nome][225] = letti["feb25"][225]
    for nome, atteso in ATTESI.items():
        trovato = (len(letti[nome]), sum(letti[nome].values()))
        if trovato != atteso:
            raise SystemExit(f"{nome}: letti {trovato}, il dossier stampa {atteso}")
    pagina = (FONTI / "CP1126A.htm").read_bytes().decode("utf-8", errors="replace")
    pagina = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", pagina)))
    elenchi = {nome: set(letti[nome]) for nome in ("mag25", "nov25", "feb26", "mag26")}
    elenchi["nov26"] = {int(x) for x in re.findall(r"L\. 207/2024, art\. 1, comma (\d+)", pagina)}
    fondi = []
    for riga in sorted(dossier["2025-02"], key=comma):
        c = comma(riga)
        mancante = [quando for quando, commi in elenchi.items() if c in commi]
        fondi.append(
            {"comma": c, "ogg": riga["ogg"], "prop": riga["prop"], "scad": riga["scad"], "v": riga["v"], "mancante": mancante}
        )
    (QUI / "dati/fondi_2025.json").write_text(json.dumps(fondi, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(fondi), "decreti, totali uguali a quelli stampati nei cinque dossier in PDF")


if __name__ == "__main__":
    main()
