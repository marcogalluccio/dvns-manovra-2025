"""5. Controlla i dati e le cifre del README senza rete. Esce con errore se qualcosa non torna."""

import csv
import io
import pathlib
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

import tabella

QUI = pathlib.Path(__file__).resolve().parents[1]


def controlla(vero: bool, messaggio: str) -> None:
    if not vero:
        raise SystemExit(messaggio)


def centesimi(testo: str) -> int:
    intero, decimali = testo.split(".")
    controlla(len(decimali) == 2, f"importo senza centesimi: {testo}")
    return int(intero + decimali)


def mln(valore: float) -> str:
    """Centesimi in milioni con una cifra decimale, scritti all'italiana."""
    milioni = (Decimal(valore) / 10**8).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return f"{milioni:,}".replace(",", " ").replace(".", ",").replace(" ", ".")


def controlla_rendiconto(righe: list[dict[str, str]]) -> None:
    controlla(len(righe) == 5395, "il rendiconto non ha 5.395 righe")
    for r in righe:
        v = {nome: centesimi(r[colonna]) for nome, colonna in tabella.VOCI.items()}
        controlla(v["definitivo"] == v["iniziale"] + v["variazioni"], "iniziale più variazioni non dà il definitivo")
        controlla(v["impegnato"] == v["pagato"] + v["da_pagare"], "pagato più da pagare non dà l'impegnato")
        controlla(v["economie"] == v["impegnato"] - v["definitivo"], "le economie non tornano")


def controlla_tabella(righe: list[dict[str, str]], fondi: list[dict[str, str]]) -> None:
    """Ricalcola ogni importo dal rendiconto, in centesimi e senza usare tabella.py per le somme."""
    usati = [k for f in fondi if f["legame"] == "capitolo proprio" for k in f["capitolo"].split("+")]
    controlla(len(usati) == len(set(usati)), "un capitolo è usato due volte")
    somme = defaultdict(int)
    for r in righe:
        for nome, colonna in tabella.VOCI.items():
            somme[r["Stato di Previsione"] + "/" + r["Numero Capitolo di Spesa"], nome] += centesimi(r[colonna])
    for f in fondi:
        if f["legame"] != "capitolo proprio":
            controlla(f["pagato"] == "", f"comma {f['comma']}: importi senza un capitolo proprio")
            continue
        for nome in tabella.IMPORTI:
            voce, segno = ("economie", -1) if nome == "non_usato" else (nome, 1)
            atteso = segno * sum(somme[k, voce] for k in f["capitolo"].split("+"))
            controlla(centesimi(f[nome]) == atteso, f"comma {f['comma']}: {nome} diverso dal rendiconto")


def righe_readme(righe: list[dict[str, str]], fondi: list[dict[str, str]]) -> list[str]:
    attese = []
    for legame in dict.fromkeys(f["legame"] for f in fondi):
        gruppo = [f for f in fondi if f["legame"] == legame]
        soldi = mln(sum(int(f["stanziato_manovra"]) * 100 for f in gruppo))
        attese.append(f"| {legame[0].upper()}{legame[1:]} | {len(gruppo)} | {soldi} |")
    propri = [f for f in fondi if f["legame"] == "capitolo proprio"]
    for nome, dentro in (("Ancora nell'elenco", True), ("Non più nell'elenco", False)):
        gruppo = [f for f in propri if ("feb26" in f["mancante_a"].split()) == dentro]
        cifre = [mln(sum(centesimi(f[c]) for f in gruppo)) for c in ("iniziale", "pagato", "non_usato")]
        zero = sum(centesimi(f["impegnato"]) == 0 and centesimi(f["non_usato"]) > 0 for f in gruppo)
        attese.append(f"| {nome} | {len(gruppo)} | {' | '.join(cifre)} | {zero} |")
    for f in propri:
        if centesimi(f["impegnato"]) == 0 and centesimi(f["non_usato"]) > 0:
            attese.append(f"({f['capitolo']}) | {mln(centesimi(f['iniziale']))} | {mln(centesimi(f['non_usato']))}")
    somme = {c: mln(sum(centesimi(f[c]) for f in propri)) for c in ("iniziale", "impegnato", "pagato", "non_usato")}
    attese.append("{iniziale} milioni stanziati, {impegnato} impegnati, {pagato} pagati e {non_usato} non usati".format(**somme))
    livelli = defaultdict(int)
    for f in propri:
        livelli[f["livello"]] += 1
    attese += [f"| {nome[0].upper()}{nome[1:]} | {numero} |" for nome, numero in livelli.items()]
    fermi = [f for f in propri if centesimi(f["impegnato"]) > 0 and centesimi(f["pagato"]) == 0]
    attese.append(f"{len(fermi)} fondi, {mln(sum(centesimi(f['impegnato']) for f in fermi))} milioni")
    girati = [f for f in propri if f["nome"].startswith("SOMMA DA TRASFERIRE ALLA PRESIDENZA") and centesimi(f["pagato"]) > 0]
    girati = [f for f in girati if f["comma"] != "900"]
    attese.append(f"{len(girati)} fondi, {mln(sum(centesimi(f['pagato']) for f in girati))} milioni")
    categorie = defaultdict(int)
    capitoli = []
    for r in righe:
        if r["Codice Titolo"] in ("1", "2"):
            economia = -centesimi(r["Economie-Maggiori Spese CP"])
            categorie[r["Categoria"]] += economia
            capitoli.append(economia)
    totale = sum(capitoli)
    attese.append(f"{mln(totale / 1000)} miliardi")
    attese += [f"{100 * v / totale:.1f}%".replace(".", ",") for v in sorted(categorie.values(), reverse=True)[:3]]
    return attese


def main() -> None:
    righe = tabella.rendiconto()
    testo = (QUI / "dati/fondi_manovra_2025.csv").read_text(encoding="utf-8")
    fondi = list(csv.DictReader(io.StringIO(testo), delimiter=";"))
    controlla_rendiconto(righe)
    controlla_tabella(righe, fondi)
    readme = (QUI / "README.md").read_text(encoding="utf-8")
    for riga in righe_readme(righe, fondi):
        controlla(riga in readme, f"README.md: manca «{riga}»")
    print("dati, importi e cifre del README: tutto torna")


if __name__ == "__main__":
    main()
