"""Streamlit regression tests: python -m unittest test_web_app -v."""
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

HERE = Path(__file__).resolve().parent


class WebAppTests(unittest.TestCase):
    def setup_app(self):
        app = AppTest.from_file(str(HERE / "app.py"), default_timeout=20).run()
        self.assertFalse(app.exception)
        return app

    def test_sample_and_clear(self):
        app = self.setup_app()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "95/100")
        self.assertEqual(app.metric[1].value, "17")
        next(b for b in app.button if b.label == "Clear results").click().run()
        self.assertFalse(app.metric)

    def test_target_role(self):
        app = self.setup_app()
        app.radio[0].set_value("Target role").run()
        app.selectbox[0].set_value("Data Scientist").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("Data Scientist", [m.label for m in app.metric])

    def test_job_description_sample(self):
        app = self.setup_app()
        app.radio[0].set_value("Job description").run()
        app.radio[2].set_value("Sample job description").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("Job description text similarity", [m.label for m in app.metric])

    def test_catalog(self):
        app = self.setup_app()
        app.radio[0].set_value("Role skill catalog").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 10)

    def test_upload(self):
        app = self.setup_app()
        app.radio[1].set_value("Upload resume").run()
        app.button[0].click().run()
        self.assertTrue(app.error)
        app.get("file_uploader")[0].upload(
            "resume.txt", (HERE / "sample_resume.txt").read_bytes(), "text/plain"
        ).run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.metric[0].value, "95/100")


if __name__ == "__main__":
    unittest.main()
