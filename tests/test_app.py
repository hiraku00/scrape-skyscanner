import csv
import io
import unittest

from app import flights_to_csv, serialize_flights


SAMPLE_FLIGHTS = [
    {
        "airlines": "Example Air",
        "price": "¥12,345",
        "booking_url": "/transport/flights/booking",
        "legs": [
            {
                "departure_time": "08:00",
                "departure_airport": "BKK",
                "arrival_time": "16:00",
                "arrival_airport": "NRT",
                "duration": "6時間",
                "stops": "直行便",
            }
        ],
    }
]


class AppFormattingTests(unittest.TestCase):
    def test_csv_has_one_row_per_leg(self):
        rows = list(csv.reader(io.StringIO(flights_to_csv(SAMPLE_FLIGHTS))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][4:8], ["BKK", "08:00", "NRT", "16:00"])

    def test_serialization_expands_booking_url(self):
        result = serialize_flights(SAMPLE_FLIGHTS)
        self.assertEqual(
            result[0]["booking_url"],
            "https://www.skyscanner.jp/transport/flights/booking",
        )


if __name__ == "__main__":
    unittest.main()

