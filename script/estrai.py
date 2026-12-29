"""2. Legge le tabelle dei decreti dai dossier della Camera (serve pdfplumber)."""

import json
import pathlib
import re
from concurrent.futures import ProcessPoolExecutor

import pdfplumber

QUI = pathlib.Path(__file__).resolve().parents[1]
DOSSIER = {
    "2025-02": "CP0225A.pdf",
    "2025-05": "CP0525A.pdf",
    "2025-11": "CP1125a.pdf",
    "2026-02": "CP0226A.pdf",
    "2026-05": "CP0526a.pdf",
}


def righe_con_commi(quando: str) -> tuple[str, list]:
    trovate = []
    with pdfplumber.open(QUI / "fonti" / DOSSIER[quando]) as pdf:
        # Gli allegati con i decreti stanno nell'ultima parte del dossier.
        for numero in range(int(len(pdf.pages) * 0.78), len(pdf.pages)):
            for tabella in pdf.pages[numero].extract_tables():
                for riga in tabella:
                    celle = [re.sub(r"\s+", " ", cella or "").strip() for cella in riga]
                    if re.search(r"comm[ai] ?\d", " ".join(celle)):
                        trovate.append((numero + 1, celle))
    return quando, trovate


def importo(testo: str) -> int | None:
    testo = testo.replace(" ", "")
    if testo == "-":
        return 0
    # Una nota a piè di pagina resta attaccata all'importo: "30.000.0004" è 30.000.000 con la nota 4.
    testo = re.sub(r"^(\d{1,3}(?:\.\d{3})+)\d$", r"\1", testo)
    return int(testo.replace(".", "")) if re.fullmatch(r"\d{1,3}(\.\d{3})*|\d+", testo) else None


def decreti(righe: list) -> list[dict]:
    """Tiene il primo allegato: nei dossier del 2026 la numerazione riparte con il secondo."""
    tenuti, precedente = [], 0
    for pagina, celle in righe:
        if len(celle) < 9:
            continue
        valori = [importo(cella) for cella in celle[-3:]]
        if None in valori or not celle[3].startswith("comm"):
            continue
        numero = int(re.sub(r"\D", "", celle[0]) or precedente + 1)
        if numero <= precedente:
            break
        precedente = numero
        chiavi = ("n", "prop", "scad", "comma", "ogg", "tipo", "area")
        tenuti.append({"pg": pagina, **dict(zip(chiavi, celle)), "v": valori})
    return tenuti


def main() -> None:
    with ProcessPoolExecutor() as gruppo:
        esito = {quando: decreti(righe) for quando, righe in gruppo.map(righe_con_commi, DOSSIER)}
    (QUI / "dati/decreti_nei_dossier.json").write_text(json.dumps(esito, ensure_ascii=False), encoding="utf-8")
    for quando, righe in esito.items():
        print(quando, len(righe), "decreti")


if __name__ == "__main__":
    main()
