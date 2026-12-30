import unittest
from updates import parse_release, RELEASES


class UpdateTests(unittest.TestCase):
    def test_numeric_order(self):
        result = parse_release(RELEASES + "tag/v2.10.0", "", "2.9.9")
        self.assertEqual(result["version"], "v2.10.0")
        self.assertTrue(result["notes"])

    def test_skip_non_updates(self):
        for tag in ("v2.0", "2.0.5", "v2.0.5.0", "v2.1.0-beta", "main"):
            self.assertIsNone(parse_release(RELEASES + "tag/" + tag, "", "2.0.5"))

    def test_notes_only(self):
        html = 'outside<div data-test-selector="body-content"><h2>变化</h2><div><li>A &amp; B</li></div></div>footer'
        result = parse_release(RELEASES + "tag/v3.0", html, "2.0.5")
        self.assertEqual(result["notes"], "变化\n• A & B")

    def test_wrong_site(self):
        with self.assertRaises(ValueError):
            parse_release("https://example.org/tag/v3.0", "")
