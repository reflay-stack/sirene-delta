"""Read two Sirene establishment stocks and aggregate their observed changes."""

import csv
import io
import re
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

MISSING_VALUES = {"", "[ND]"}
COLUMNS = (
    "siret",
    "statutDiffusionEtablissement",
    "etatAdministratifEtablissement",
    "codeCommuneEtablissement",
    "activitePrincipaleEtablissement",
    "nomenclatureActivitePrincipaleEtablissement",
)
COMMUNE = re.compile(r"(?:[0-9]{5}|2[AB][0-9]{3})")
SIRET = re.compile(r"[0-9]{14}")
METRICS = (
    "actifs_avant", "actifs_apres", "variation_nette",
    "apparitions_actives", "disparitions_actives", "reprises_observees",
    "fermetures_observees", "transferts_entrants", "transferts_sortants",
    "entrees_diffusion", "sorties_diffusion", "autres_entrees", "autres_sorties",
    "changements_activite", "changements_nomenclature",
)


class StockError(ValueError):
    """An input does not match the supported establishment schema."""


@dataclass(frozen=True, slots=True)
class Establishment:
    diffusion: str
    status: str
    commune: str = ""
    activity: str = ""
    classification: str = ""

    def active_in(self, communes):
        return self.diffusion == "O" and self.status == "A" and self.commune in communes


@contextmanager
def open_stock(path):
    extension = path.suffix.lower()
    if extension == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            yield stream
    elif extension == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = [
                entry for entry in archive.infolist()
                if not entry.is_dir() and entry.filename.lower().endswith(".csv")
            ]
            if len(members) != 1:
                raise StockError(f"{path.name} doit contenir exactement un fichier CSV.")
            with archive.open(members[0]) as raw:
                with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                    yield stream
    else:
        raise StockError(f"{path.name} : format attendu .csv ou .zip.")


def stock_rows(path):
    with open_stock(path) as stream:
        header_line = stream.readline()
        for delimiter in (",", ";"):
            header = next(csv.reader([header_line], delimiter=delimiter), [])
            header = [column.strip() for column in header]
            if set(COLUMNS).issubset(header):
                break
        else:
            raise StockError(f"{path.name} : colonnes StockEtablissement attendues : "
                             + ", ".join(COLUMNS))
        if any(header.count(column) != 1 for column in COLUMNS):
            raise StockError(f"{path.name} : en-têtes Sirene dupliqués.")
        positions = [header.index(column) for column in COLUMNS]
        rows = csv.reader(stream, delimiter=delimiter, strict=True)
        for row in rows:
            if not row:
                continue
            if len(row) != len(header):
                raise StockError(f"{path.name}, ligne {rows.line_num + 1} : "
                                 "nombre de colonnes inattendu.")
            yield tuple(row[position].strip() for position in positions)


def candidate_ids(path, communes):
    candidates = set()
    for siret, diffusion, status, commune, _, _ in stock_rows(path):
        if diffusion == "O" and status == "A" and commune in communes:
            if not SIRET.fullmatch(siret):
                raise StockError(f"{path.name} : SIRET invalide dans le périmètre.")
            candidates.add(siret)
    return candidates


def find_records(path, candidates):
    records = {}
    if not candidates:
        return records
    for siret, diffusion, status, commune, activity, classification in stock_rows(path):
        if siret not in candidates:
            continue
        if siret in records:
            raise StockError(f"{path.name} : SIRET dupliqué dans le périmètre comparé.")
        if diffusion == "O":
            records[siret] = Establishment(
                diffusion, status, commune,
                activity if activity not in MISSING_VALUES else "",
                classification if classification not in MISSING_VALUES else "",
            )
        else:
            records[siret] = Establishment(diffusion, "")
    return records


def scope_event(other, entering):
    if other is None:
        return "apparitions_actives" if entering else "disparitions_actives"
    if other.diffusion == "P":
        return "entrees_diffusion" if entering else "sorties_diffusion"
    if other.diffusion == "O":
        if other.status == "F":
            return "reprises_observees" if entering else "fermetures_observees"
        if other.status == "A" and COMMUNE.fullmatch(other.commune):
            return "transferts_entrants" if entering else "transferts_sortants"
    return "autres_entrees" if entering else "autres_sorties"


def count_changes(rows, before, after):
    previous = before if before and before.active_in(rows) else None
    current = after if after and after.active_in(rows) else None
    if previous:
        rows[previous.commune]["actifs_avant"] += 1
    if current:
        rows[current.commune]["actifs_apres"] += 1

    if previous and current and previous.commune == current.commune:
        same_nomenclature = previous.classification == current.classification
        if previous.classification and current.classification and not same_nomenclature:
            rows[current.commune]["changements_nomenclature"] += 1
        elif (previous.classification and same_nomenclature and previous.activity
              and current.activity and previous.activity != current.activity):
            rows[current.commune]["changements_activite"] += 1
        return

    if previous:
        rows[previous.commune][scope_event(after, entering=False)] += 1
    if current:
        rows[current.commune][scope_event(before, entering=True)] += 1


def compare(before_path, after_path, communes):
    """Return one deterministic aggregate row per selected INSEE commune code."""
    before_path, after_path = Path(before_path), Path(after_path)
    communes = sorted(set(communes))
    if not communes or any(not COMMUNE.fullmatch(code) for code in communes):
        raise StockError("Indiquez au moins un code commune INSEE valide.")

    inputs = (before_path, after_path)
    originals = [path.stat() for path in inputs]
    candidates = candidate_ids(before_path, communes) | candidate_ids(after_path, communes)
    before = find_records(before_path, candidates)
    after = find_records(after_path, candidates)
    for path, original in zip(inputs, originals):
        checked = path.stat()
        if (checked.st_ino, checked.st_size, checked.st_mtime_ns) != (
            original.st_ino, original.st_size, original.st_mtime_ns
        ):
            raise StockError(f"{path.name} a changé pendant la comparaison.")

    rows = {
        commune: {"commune": commune, **dict.fromkeys(METRICS, 0)}
        for commune in communes
    }
    for siret in candidates:
        count_changes(rows, before.get(siret), after.get(siret))
    for row in rows.values():
        row["variation_nette"] = row["actifs_apres"] - row["actifs_avant"]
    return list(rows.values())
