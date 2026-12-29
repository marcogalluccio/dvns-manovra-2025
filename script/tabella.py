"""4. Unisce decreti, legami e rendiconto in dati/fondi_manovra_2025.csv."""

import csv
import gzip
import hashlib
import io
import json
import pathlib
from collections import defaultdict
from decimal import Decimal

QUI = pathlib.Path(__file__).resolve().parents[1]
SHA_RENDICONTO = "2887db4905d30445abc795083f2861f969173baf235a56917932c9fcc242e368"
VOCI = {
    "iniziale": "Previsioni Iniziali CP",
    "variazioni": "Variazioni CP",
    "definitivo": "Previsioni Definitive CP",
    "impegnato": "Totale CP",
    "pagato": "Pagato CP",
    "da_pagare": "Rimasto da Pagare CP",
    "economie": "Economie-Maggiori Spese CP",
}
CAMPI = ["comma", "oggetto", "stanziato_manovra", "mancante_a", "legame", "livello", "prova", "url", "capitolo", "nome"]
IMPORTI = ["iniziale", "variazioni", "definitivo", "impegnato", "pagato", "da_pagare", "non_usato"]


def rendiconto() -> list[dict[str, str]]:
    dati = gzip.open(QUI / "dati/rendiconto_2025.csv.gz").read()
    if hashlib.sha256(dati).hexdigest() != SHA_RENDICONTO:
        raise SystemExit("il rendiconto non è quello atteso")
    return list(csv.DictReader(io.StringIO(dati.decode("cp1252"), newline=""), delimiter=";"))


def capitoli(righe: list[dict[str, str]]) -> tuple[dict, dict]:
    """Somma i piani di gestione di ogni capitolo. La chiave è 'stato di previsione/capitolo'."""
    somme = defaultdict(lambda: dict.fromkeys(VOCI, Decimal(0)))
    nomi = {}
    for riga in righe:
        chiave = f"{riga['Stato di Previsione']}/{riga['Numero Capitolo di Spesa']}"
        nomi[chiave] = riga["Capitolo di Spesa"]
        for voce, colonna in VOCI.items():
            somme[chiave][voce] += Decimal(riga[colonna])
    return somme, nomi


def costruisci() -> list[dict]:
    somme, nomi = capitoli(rendiconto())
    fondi = json.loads((QUI / "dati/fondi_2025.json").read_text(encoding="utf-8"))
    with open(QUI / "dati/legami.csv", encoding="utf-8", newline="") as file:
        legami = {int(r["comma"]): r for r in csv.DictReader(file, delimiter=";")}
    if set(legami) != {f["comma"] for f in fondi}:
        raise SystemExit("legami.csv e fondi_2025.json non hanno gli stessi commi")
    tabella = []
    for fondo in fondi:
        riga = dict(legami[fondo["comma"]])
        riga.update(oggetto=fondo["ogg"], stanziato_manovra=fondo["v"][0], mancante_a=" ".join(fondo["mancante"]))
        if riga["legame"] == "capitolo proprio":
            suoi = riga["capitolo"].split("+")
            conto = {voce: sum(somme[k][voce] for k in suoi) for voce in VOCI}
            if conto["iniziale"] != fondo["v"][0]:
                raise SystemExit(f"comma {fondo['comma']}: lo stanziamento iniziale non è quello del dossier")
            riga.update(conto, nome=nomi[suoi[0]], non_usato=-conto["economie"])
        tabella.append(riga)
    return tabella


def main() -> None:
    tabella = costruisci()
    with open(QUI / "dati/fondi_manovra_2025.csv", "w", encoding="utf-8", newline="") as file:
        scrittore = csv.DictWriter(file, CAMPI + IMPORTI, delimiter=";", extrasaction="ignore", lineterminator="\n")
        scrittore.writeheader()
        scrittore.writerows(tabella)
    print(len(tabella), "fondi scritti")


if __name__ == "__main__":
    main()
