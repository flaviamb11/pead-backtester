"""Optional integration check using Streamlit's own application-test harness."""
import importlib.util
import unittest
from pathlib import Path

@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit not installed")
class DashboardSmoke(unittest.TestCase):
    def test_default_dashboard(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"dashboard.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.error), 0)
        self.assertEqual(len(app.metric), 4)
        self.assertGreater(len(app.warning), 0)

if __name__ == "__main__":
    unittest.main()
