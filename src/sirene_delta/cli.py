"""Command-line entry point for Sirene Delta."""

import argparse
import csv
import json
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

from . import __version__
from .core import METRICS, StockError, compare


def render(stream, report, output_format):
    if output_format == "json":
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        return
    if output_format == "csv":
        writer = csv.DictWriter(
            stream, fieldnames=("date_avant", "date_apres", "commune", *METRICS),
            lineterminator="\n",
        )
        writer.writeheader()
        for row in report["communes"]:
            writer.writerow({
                "date_avant": report["date_avant"], "date_apres": report["date_apres"], **row,
            })
        return

    stream.write(f"# Sirene Delta — {report['date_avant']} au {report['date_apres']}\n\n")
    for row in report["communes"]:
        stream.write(f"## Commune {row['commune']}\n\n")
        stream.write("| Indicateur | Valeur |\n| --- | ---: |\n")
        for key in METRICS:
            stream.write(f"| {key.replace('_', ' ').capitalize()} | {row[key]} |\n")
        stream.write("\n")


def write_file(path, report, output_format):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            render(stream, report, output_format)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="sirene-delta",
        description="Comparer deux fichiers StockEtablissement et agréger les changements observés.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("avant", type=Path, help="Fichier CSV ou ZIP de l'édition la plus ancienne")
    parser.add_argument("apres", type=Path, help="Fichier CSV ou ZIP de l'édition la plus récente")
    parser.add_argument("--date-avant", type=date.fromisoformat, required=True, metavar="AAAA-MM-JJ")
    parser.add_argument("--date-apres", type=date.fromisoformat, required=True, metavar="AAAA-MM-JJ")
    parser.add_argument("--commune", action="append", required=True, metavar="CODE_INSEE")
    parser.add_argument("--format", choices=("json", "csv", "md"), default="json")
    parser.add_argument("--sortie", type=Path, metavar="CHEMIN", help="Fichier de rapport")
    args = parser.parse_args(argv)
    if args.date_avant >= args.date_apres:
        parser.error("--date-avant doit précéder --date-apres.")
    if args.sortie and any(args.sortie.resolve() == p.resolve() for p in (args.avant, args.apres)):
        parser.error("Le rapport doit utiliser un chemin distinct des fichiers d'entrée.")

    try:
        report = {
            "version_schema": 1,
            "date_avant": args.date_avant.isoformat(),
            "date_apres": args.date_apres.isoformat(),
            "communes": compare(args.avant, args.apres, [code.upper() for code in args.commune]),
        }
        if args.sortie:
            write_file(args.sortie, report, args.format)
        else:
            render(sys.stdout, report, args.format)
    except (OSError, EOFError, UnicodeError, csv.Error, StockError, zipfile.BadZipFile) as error:
        parser.exit(2, f"sirene-delta : {error}\n")
    return 0
