import csv
from datetime import date
from pathlib import Path
import tempfile
import unittest

from analytics import (FIELDS, initialize, generated_rows, replace_dataset, dimensions,
                       import_csv, query_sales, summary, monthly, by_dimension, display_rows)

class AnalyticsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "sales.sqlite3"
        self.rows = [
            ("A", "2025-01-10", "South", "Online", "Home", "Lamp", 2, 15000, 10000),
            ("B", "2025-02-10", "North", "Retail", "Office", "Pen", 3, 5000, 2000),
            ("C", "2025-02-12", "South", "Retail", "Home", "Lamp", 1, 15000, 10000),
        ]
        replace_dataset(self.db, self.rows, "Test fixture")

    def tearDown(self):
        self.tmp.cleanup()

    def all(self):
        return query_sales(self.db, date(2025,1,1), date(2025,12,31),
                           ["North","South"], ["Retail","Online"], ["Home","Office"])

    def test_known_totals_and_grouping(self):
        data = self.all()
        result = summary(data)
        self.assertEqual(result["orders"], 3)
        self.assertEqual(result["units"], 6)
        self.assertEqual(result["revenue"], 600)
        self.assertEqual(result["profit"], 240)
        self.assertAlmostEqual(result["margin"], 40)
        self.assertEqual(result["aov"], 200)
        self.assertEqual(monthly(data).loc["2025-01", "Revenue (INR)"], 300)
        self.assertEqual(by_dimension(data, "region").loc["South", "Revenue (INR)"], 450)
        self.assertEqual(display_rows(data).iloc[0].revenue_inr, 300)

    def test_filters_and_injection_like_string(self):
        data = query_sales(self.db, date(2025,2,1), date(2025,2,28),
                           ["South"], ["Retail"], ["Home"])
        self.assertEqual(data.order_id.tolist(), ["C"])
        empty = query_sales(self.db, date(2025,1,1), date(2025,12,31),
                            ["' OR 1=1 --"], ["Online"], ["Home"])
        self.assertEqual(summary(empty)["revenue"], 0)
        self.assertEqual(summary(empty)["margin"], 0)
        empty = query_sales(self.db, date(2025,1,1), date(2025,12,31),
                            [], ["Online"], ["Home"])
        self.assertTrue(empty.empty)

    def test_csv_validation_and_rollback(self):
        path = Path(self.tmp.name) / "input.csv"
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerow(self.rows[0])
            writer.writerow(self.rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate order_id"):
            import_csv(self.db, path)
        self.assertEqual(summary(self.all())["orders"], 3)
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows(self.rows[:1])
        self.assertEqual(import_csv(self.db, path), 1)
        self.assertEqual(summary(self.all())["orders"], 1)
        self.assertEqual(dimensions(self.db)["source"], "User-imported CSV")

    def test_seed_reproducible_and_preserves_existing(self):
        self.assertEqual(generated_rows(20), generated_rows(20))
        self.assertEqual(dimensions(self.db)["source"], "Test fixture")
        initialize(self.db)
        self.assertEqual(summary(self.all())["orders"], 3)
        new_db = Path(self.tmp.name) / "new.sqlite3"
        initialize(new_db)
        initialize(new_db)
        dim = dimensions(new_db)
        data = query_sales(new_db, dim["start"], dim["end"], dim["region"], dim["channel"], dim["category"])
        self.assertEqual(len(data), 1800)
        self.assertIn("Synthetic", dim["source"])

if __name__ == "__main__":
    unittest.main()
