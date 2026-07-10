import unittest

from fetcher import validate_skyscanner_url


class ValidateSkyscannerUrlTests(unittest.TestCase):
    def test_accepts_japanese_search_url(self):
        url = "https://www.skyscanner.jp/transport/flights/bkkt/tyoa/"
        self.assertEqual(validate_skyscanner_url(url), url)

    def test_accepts_skyscanner_com_subdomain(self):
        url = "https://www.skyscanner.com/transport/flights/bkkt/tyoa/"
        self.assertEqual(validate_skyscanner_url(url), url)

    def test_rejects_non_https(self):
        with self.assertRaisesRegex(ValueError, "https"):
            validate_skyscanner_url("http://www.skyscanner.jp/flights")

    def test_rejects_lookalike_domain(self):
        with self.assertRaisesRegex(ValueError, "Skyscanner"):
            validate_skyscanner_url("https://skyscanner.jp.example.com/flights")

    def test_rejects_credentials(self):
        with self.assertRaisesRegex(ValueError, "ユーザー情報"):
            validate_skyscanner_url("https://user@skyscanner.jp/flights")


if __name__ == "__main__":
    unittest.main()

