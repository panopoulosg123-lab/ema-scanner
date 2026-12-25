"""Release smoke test on checked-in snapshots. Never send a Telegram message."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from scanner_version import RELEASE, READABLE_VERSIONS

ROOT = Path(__file__).resolve().parents[1]

class Dashboard(unittest.TestCase):
    def test_both_snapshots(self):
        for tf,name in [('1D','latest'),('H4','latest_h4')]:
            data = json.loads((ROOT / 'data' / (name+'.json')).read_text())
            self.assertIn(data['version'],READABLE_VERSIONS)
            self.assertEqual(data['timeframe'],tf)
            self.assertEqual(len(data['rows']),data['successful'])
            self.assertTrue(data['successful']>0)
            self.assertTrue(all(r['Version']==data['version'] for r in data['rows']))
            self.assertIsInstance(data['opportunities'],list)
            self.assertTrue(all(h['Timeframe'] in (('1D','1W') if tf=='1D' else ('H4',)) for h in data['opportunities']))
        with patch('requests.get',side_effect=OSError('use release snapshots')), patch('requests.post') as send:
            app=AppTest.from_file(str(ROOT / 'app.py'),default_timeout=30).run()
            for tf in ('1D','H4'):
                if tf=='H4':
                    app.radio[0].set_value(tf).run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertIn(RELEASE,app.title[0].value)
                self.assertTrue(any('MACD Hook' in h.value for h in app.subheader))
                self.assertTrue(any('Elliott' in h.value for h in app.subheader))
                self.assertGreaterEqual(len(app.dataframe),2)
                app.checkbox[0].uncheck().run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertGreater(len(app.dataframe[-2].value),0)
                app.checkbox[0].check().run()
            send.assert_not_called()
