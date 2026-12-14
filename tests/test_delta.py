import csv
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from sirene_delta.cli import main
from sirene_delta.core import COLUMNS, StockError, compare

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
BEFORE = EXAMPLES / "avant.csv"
AFTER = EXAMPLES / "apres.csv"
COMMUNES = ["74281", "74119"]
ENTRIES = (
    "apparitions_actives", "reprises_observees", "transferts_entrants",
    "entrees_diffusion", "autres_entrees",
)
EXITS = (
    "disparitions_actives", "fermetures_observees", "transferts_sortants",
    "sorties_diffusion", "autres_sorties",
)


class DeltaTest(unittest.TestCase):
    def test_example_classes_and_balances(self):
        evian, thonon = compare(BEFORE, AFTER, COMMUNES)
        self.assertEqual((evian["commune"], thonon["commune"]), ("74119", "74281"))
        self.assertEqual((evian["actifs_avant"], evian["actifs_apres"]), (2, 4))
        self.assertEqual((thonon["actifs_avant"], thonon["actifs_apres"]), (7, 4))
        for key in ("reprises_observees", "transferts_entrants",
                    "changements_activite", "changements_nomenclature"):
            self.assertEqual(evian[key], 1, key)
        for key in ("fermetures_observees", "transferts_sortants", "disparitions_actives",
                    "entrees_diffusion", "sorties_diffusion", "apparitions_actives",
                    "autres_sorties"):
            self.assertEqual(thonon[key], 1, key)
        for row in (evian, thonon):
            self.assertEqual(
                row["variation_nette"],
                sum(row[key] for key in ENTRIES) - sum(row[key] for key in EXITS),
            )

    def test_tracks_transfer_outside_selected_commune(self):
        row, = compare(BEFORE, AFTER, ["74281"])
        self.assertEqual(row["transferts_sortants"], 1)
        self.assertEqual(row["disparitions_actives"], 1)

    def test_inactive_or_out_of_scope_gives_zero_row(self):
        row, = compare(BEFORE, AFTER, ["01001", "01001"])
        self.assertEqual(row["commune"], "01001")
        self.assertTrue(all(value == 0 for key, value in row.items() if key != "commune"))

    def test_zip_utf8_bom_and_semicolon(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stock.zip"
            with zipfile.ZipFile(archive, "w") as data:
                data.writestr("nested/StockEtablissement.csv",
                              BEFORE.read_text().replace(",", ";").encode("utf-8-sig"))
            self.assertEqual(compare(archive, AFTER, COMMUNES), compare(BEFORE, AFTER, COMMUNES))

    def test_ambiguous_zip_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stock.zip"
            with zipfile.ZipFile(archive, "w") as data:
                data.writestr("a.csv", "")
                data.writestr("b.csv", "")
            with self.assertRaisesRegex(StockError, "exactement un fichier CSV"):
                compare(archive, AFTER, COMMUNES)

    def test_duplicate_watched_siret_across_diffusion_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            stock = Path(directory) / "stock.csv"
            stock.write_text(BEFORE.read_text() + "00000000000001,P,A,[ND],[ND],[ND]\n")
            with self.assertRaisesRegex(StockError, "SIRET dupliqué"):
                compare(stock, AFTER, COMMUNES)

    def test_malformed_stock_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            stock = Path(directory) / "stock.csv"
            stock.write_text(",".join(COLUMNS) + "\n00000000000001,O\n")
            with self.assertRaisesRegex(StockError, "nombre de colonnes inattendu"):
                compare(stock, AFTER, COMMUNES)

    def test_same_nomenclature_requires_two_valid_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            before = Path(directory) / "before.csv"
            after = Path(directory) / "after.csv"
            header = ",".join(COLUMNS) + "\n"
            before.write_text(header + "00000000000001,O,A,2A004,[ND],NAFRev2\n")
            after.write_text(header + "00000000000001,O,A,2A004,43.22A,NAFRev2\n")
            row, = compare(before, after, ["2A004"])
            self.assertEqual(row["changements_activite"], 0)


class CliTest(unittest.TestCase):
    args = [
        str(BEFORE), str(AFTER),
        "--date-avant", "2026-10-31", "--date-apres", "2026-11-30",
        "--commune", "74281",
    ]

    def test_json_is_aggregated_and_deterministic(self):
        outputs = []
        for _ in range(2):
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(main(self.args), 0)
            outputs.append(stream.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        self.assertNotIn("00000000000001", outputs[0])
        report = json.loads(outputs[0])
        self.assertEqual(report["version_schema"], 1)
        self.assertEqual(report["communes"][0]["actifs_apres"], 4)

    def test_csv_report_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.csv"
            self.assertEqual(main([*self.args, "--format", "csv", "--sortie", str(output)]), 0)
            with output.open() as stream:
                row, = csv.DictReader(stream)
            self.assertEqual(row["date_avant"], "2026-10-31")
            self.assertEqual(row["commune"], "74281")
            self.assertEqual(row["variation_nette"], "-3")
            self.assertEqual(list(output.parent.iterdir()), [output])

    def test_markdown_and_invalid_dates(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main([*self.args, "--format", "md"]), 0)
        self.assertIn("## Commune 74281", stream.getvalue())
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main([*self.args, "--date-apres", "2026-01-01"])
        self.assertEqual(error.exception.code, 2)

    def test_output_cannot_replace_the_input(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main([*self.args, "--sortie", str(BEFORE)])
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
