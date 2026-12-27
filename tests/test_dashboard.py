"""Smoke test the actual Streamlit entry point, including filter interactions."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

class DashboardTest(unittest.TestCase):
    def test_load_and_filter(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"SALES_DB": str(Path(tmp) / "test.sqlite3")}):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=25)
            self.assertFalse(app.exception, list(app.exception))
            self.assertEqual(len(app.metric), 4)
            self.assertEqual(app.metric[2].value, "1,800")
            app.multiselect[0].set_value(["South"]).run()
            self.assertFalse(app.exception, list(app.exception))
            self.assertGreater(int(app.metric[2].value.replace(",", "")), 0)
            self.assertLess(int(app.metric[2].value.replace(",", "")), 1800)
            app.multiselect[0].set_value([]).run()
            self.assertFalse(app.exception, list(app.exception))
            self.assertTrue(any("No orders" in str(w.value) for w in app.warning))

if __name__ == "__main__":
    unittest.main()
