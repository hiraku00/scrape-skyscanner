import unittest

from fetcher import validate_skyscanner_url
from scraper import SkyscannerScraper, build_source_markdown_header


class ValidateSkyscannerUrlTests(unittest.TestCase):
    def test_accepts_japanese_search_url(self):
        url = "https://www.skyscanner.jp/transport/flights/bkkt/tyoa/"
        self.assertEqual(validate_skyscanner_url(url), url)

    def test_accepts_japanese_search_url_with_query(self):
        url = (
            "https://www.skyscanner.jp/transport/flights/bkkt/tyoa/260809/260828/"
            "?adultsv2=1&sortby=cheapest"
        )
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


class BuildSourceMarkdownHeaderTests(unittest.TestCase):
    def test_builds_one_way_flights_header(self):
        url = (
            "https://www.skyscanner.jp/transport/flights/bkkt/tyoa/260809/"
            "?adultsv2=1&sortby=cheapest"
        )
        self.assertEqual(
            build_source_markdown_header(url),
            (
                "# 8/9(日) : BKK -> TYO\n"
                "[URL](https://www.skyscanner.jp/transport/flights/bkkt/tyoa/260809/"
                "?adultsv2=1&sortby=cheapest)"
            ),
        )

    def test_builds_multi_city_header(self):
        url = (
            "https://www.skyscanner.jp/transport/d/bkkt/2026-08-07/tpet/"
            "tpet/2026-08-11/sdj/tyoa/2026-08-26/sgn/"
            "sgn/2026-08-30/bkkt/?adultsv2=1"
        )
        self.assertEqual(
            build_source_markdown_header(url),
            (
                "# 8/7(金) : BKK -> TPE\n"
                "8/11(火) : TPE -> SDJ\n"
                "8/26(水) : TYO -> SGN\n"
                "8/30(日) : SGN -> BKK\n"
                "[URL](https://www.skyscanner.jp/transport/d/bkkt/2026-08-07/tpet/"
                "tpet/2026-08-11/sdj/tyoa/2026-08-26/sgn/"
                "sgn/2026-08-30/bkkt/?adultsv2=1)"
            ),
        )


class SkyscannerScraperAirlineTests(unittest.TestCase):
    def test_extracts_leg_airline_with_fallback(self):
        source = """
        <html>
          <div class="FlightsTicket_container">
            <div class="LogoImage_label">Fallback Air</div>
            <span class="Price_ticketStubPrice">¥10,000</span>
            <a class="BookingPanelLink_link" href="/booking"></a>
            <div class="LegDetails_container">
              <span class="LogoImage_label">Air One</span>
              <div class="RoutePartial_routePartialDepart">
                <span class="bpk-text--subheading">10:00</span>
                <span class="BpkText_bpk-text--body-default">BKK</span>
              </div>
              <div class="RoutePartial_routePartialArrive">
                <span class="bpk-text--subheading">18:00</span>
                <span class="BpkText_bpk-text--body-default">TYO</span>
              </div>
            </div>
            <div class="LegDetails_container">
              <div class="RoutePartial_routePartialDepart">
                <span class="bpk-text--subheading">20:00</span>
                <span class="BpkText_bpk-text--body-default">TYO</span>
              </div>
              <div class="RoutePartial_routePartialArrive">
                <span class="bpk-text--subheading">23:00</span>
                <span class="BpkText_bpk-text--body-default">BKK</span>
              </div>
            </div>
          </div>
        </html>
        """
        scraper = SkyscannerScraper(source)
        flights = scraper.parse()

        self.assertEqual(flights[0]["legs"][0]["airline"], "Air One")
        self.assertEqual(flights[0]["legs"][1]["airline"], "Fallback Air")
        self.assertIn("|No|価格|航空会社|出発地|出発時刻|到着地|到着時刻|詳細|", scraper.to_markdown_table())
        self.assertIn("|1|¥10,000|Air One|BKK|10:00|TYO|18:00|", scraper.to_markdown_table())
        self.assertIn("|||Fallback Air|TYO|20:00|BKK|23:00|", scraper.to_markdown_table())

    def test_normalizes_airline_aliases_in_default_table(self):
        source = """
        <html>
          <div class="FlightsTicket_container">
            <span class="Price_ticketStubPrice">¥10,000</span>
            <div class="LegDetails_container">
              <span class="LogoImage_label">タイ・エアアジア X</span>
              <div class="RoutePartial_routePartialDepart">
                <span class="bpk-text--subheading">10:00</span>
                <span class="BpkText_bpk-text--body-default">BKK</span>
              </div>
              <div class="RoutePartial_routePartialArrive">
                <span class="bpk-text--subheading">18:00</span>
                <span class="BpkText_bpk-text--body-default">TYO</span>
              </div>
            </div>
          </div>
        </html>
        """
        scraper = SkyscannerScraper(source, airline_aliases={"タイ・エアアジア X": "エアアジア"})
        flights = scraper.parse()

        self.assertEqual(flights[0]["legs"][0]["airline"], "エアアジア")
        self.assertIn("|1|¥10,000|エアアジア|BKK|10:00|TYO|18:00|", scraper.to_markdown_table())


if __name__ == "__main__":
    unittest.main()
