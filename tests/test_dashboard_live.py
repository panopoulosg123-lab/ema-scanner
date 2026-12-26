import unittest
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):
    @patch("requests.get", side_effect=OSError)
    def test_dashboard_strategies(self, offline):
        root = Path(__file__).resolve().parents[1]
        app = AppTest.from_file(str(root / "app.py"), default_timeout=45).run()
        for tf, count in [('1D', 36), ('H4', 10)]:
            app.radio[0].set_value(tf).run()
            self.assertFalse(app.exception, str(app.exception))
            summary, = [x.value for x in app.dataframe if 'LONG' in x.value.columns and 'Στρατηγική' in x.value.columns]
            self.assertEqual(len(summary), count)
            self.assertFalse({'ema_warning','ema_confirmed'} & set(summary['Στρατηγική']))
