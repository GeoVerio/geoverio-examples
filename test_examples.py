import unittest
from http.client import HTTPConnection
from threading import Thread
from unittest.mock import patch
import server


class ExampleTest(unittest.TestCase):
    def test_defaults(self):
        with patch("server.fetch") as fetch:
            self.assertEqual(len(server.lookup("/demo/address", "100")["suggestions"]), 2)
            self.assertEqual(server.lookup("/demo/address", "unknown")["suggestions"], [])
            self.assertAlmostEqual(server.lookup("/demo/tax", "100 Main St, Chico, CA 95928")["rate"], .0925)
            self.assertIsNone(server.lookup("/demo/network", "8.8.8.8")["city"])
            fetch.assert_not_called()

    def test_live_adapter_without_external_traffic(self):
        with patch("server.fetch") as fetch:
            fetch.return_value = {"rate": {"status": "unknown", "total_rate": 0}}
            with self.assertRaises(ValueError):
                server.lookup("/demo/tax", "Test", "fixture")
            fetch.return_value = {"rate": {"status": "resolved", "total_rate": 0}}
            self.assertEqual(server.lookup("/demo/tax", "Test", "fixture"), {"rate": 0})
            fetch.return_value = {"suggestions": [dict(house="1", street="Test", city="Demo",
                                                        state="MA", zip="01234")]}
            self.assertEqual(server.lookup("/demo/address", "A&B", "fixture")["suggestions"][0]["zip"], "01234")
            self.assertIn("A%26B", fetch.call_args.args[1])
            fetch.return_value = {"ip": "8.8.8.8", "location": {"scope": "anycast", "city": "Town"}}
            self.assertIsNone(server.lookup("/demo/network", "8.8.8.8", "fixture")["city"])

    def test_local_server(self):
        with server.create(0) as app:
            worker = Thread(target=app.serve_forever, daemon=True)
            worker.start()
            try:
                def get(url, status, **headers):
                    conn = HTTPConnection("127.0.0.1", app.server_port, timeout=4)
                    conn.request("GET", url, headers=headers)
                    response = conn.getresponse()
                    self.assertEqual(response.status, status)
                    body = response.read()
                    conn.close()
                    return body
                for url in ("/", "/network"):
                    self.assertIn(b"Offline", get(url, 200))
                get("/server.py", 404)
                get("/", 403, Host="example.invalid")
                get("/demo/address?q=100", 403)
                get("/demo/network?ip=127.0.0.1", 422, **{"X-Demo": "1"})
                self.assertIn(b"Google", get("/demo/network?ip=8.8.8.8", 200, **{"X-Demo": "1"}))
            finally:
                app.shutdown()
                worker.join()
