"""No cluster, no loopback sockets. HTTPX transports in memory only."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infrastructure/scripts"))
from demo_observer import app, collect, APPS


class Cloudscape(unittest.IsolatedAsyncioTestCase):
    async def test_boundary(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:9093") as client:
            page = await client.get("/dashboard/")
            self.assertIn('data-view="observer"', page.text)
            self.assertNotIn("cdn.", page.text)
            for url in ("/api/status", "/api/logs", "/api/results/runs", "/dashboard/results.html",
                        "/dashboard/../main.py", "/openapi.json", "/api/reset"):
                self.assertEqual(404, (await client.get(url)).status_code, url)
            self.assertEqual(400, (await client.get("/dashboard/", headers={"host": "foreign"})).status_code)
            self.assertEqual(405, (await client.post("/api/observation")).status_code)
            self.assertEqual(403, (await client.get("/api/observation")).status_code)
            with patch("demo_observer.collect", return_value={"source": {"status": "ERROR"}}):
                result = await client.get("/api/observation", headers={"X-ZD-View": "observation"})
                self.assertEqual("ERROR", result.json()["source"]["status"])
                self.assertEqual("no-store", result.headers["cache-control"])

    async def test_read_only_data(self):
        def reply(req):
            self.assertEqual((req.method, req.url.host), ("GET", "127.0.0.1"))
            if req.url.port == 18080:
                self.assertEqual(req.url.path, "/_healthz")
                return httpx.Response(200)
            if req.url.port == 3000:
                return httpx.Response(200, json={"database": "ok"})
            self.assertEqual(req.url.port, 9090)
            query = req.url.params["query"]
            def row(v, **labels):
                return {"metric": labels, "value": [1, v]}
            if "replicas_ready" in query:
                rows = [row("0" if name == "cartservice" else "1", deployment=name) for name in APPS]
            elif "cpu_usage" in query:
                rows = [row("0.007",pod="frontend-hash-pod"), row("NaN",pod="paymentservice-h-p")]
            else:
                rows = [row("0")]
            return httpx.Response(200, json={"status":"success","data":{"result":rows}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            data = await collect(client)
        self.assertEqual(len(data["services"]), 9)
        self.assertEqual(data["services"]["cartservice"]["replicas"], 0)
        self.assertIsNone(data["services"]["paymentservice"]["cpu"])
        self.assertAlmostEqual(data["services"]["frontend"]["cpu"], .007)
        self.assertEqual(data["requests"], 0)
        self.assertTrue(data["boutique"])
        self.assertTrue(data["grafana"])

    async def test_fail_closed_without_metrics(self):
        for response in (httpx.Response(200, json={"status":"success","data":{"result":[]}}),
                         httpx.Response(503), httpx.Response(200, text="not JSON")):
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: response)) as client:
                data = await collect(client)
            self.assertEqual("ERROR", data["source"]["status"])
            self.assertIsNone(data["requests"])
            self.assertFalse(data["grafana"])
            self.assertTrue(all(row["replicas"] is None for row in data["services"].values()))

    async def test_chain_has_separate_trace(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:9093") as client:
            with patch("demo_observer.CHAIN") as chain, patch("demo_observer.DISPLAY") as old:
                chain.read_bytes.return_value = (
                    b'{"benchmark_eligible":false,"run":"new","event":"evt_demo","started":"a","updated":"b",'
                    b'"model":"example","calls":2,"tokens":100,"state":"DONE","steps":[],"trace":"private"}')
                result = await client.get("/api/agents?chain=true", headers={"X-ZD-View":"observation"})
                self.assertEqual(result.json()["event"], "evt_demo")
                self.assertEqual(result.json()["platform"], "k3d")
                self.assertNotIn("private", result.text)
                old.read_bytes.assert_not_called()

    async def test_checkout_has_its_own_read_only_view(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:9093") as client:
            url = "/api/agents?checkout=true"
            self.assertEqual(403, (await client.get(url)).status_code)
            self.assertEqual(405, (await client.post(url)).status_code)
            with patch("demo_observer.CHECKOUT") as file, patch("demo_observer.CHAIN") as chain:
                file.read_bytes.return_value = (
                    b'{"scenario":"checkout","benchmark_eligible":false,"run":"new","event":"evt_shop",'
                    b'"started":"a","updated":"b","model":"example","calls":2,"tokens":90,'
                    b'"state":"DONE","steps":[],"metrics":{"verified":23.1,"secret":"redacted"}}')
                result = await client.get(url,headers={"X-ZD-View":"observation"})
                self.assertEqual(result.json()["metrics"]["verified"],23.1)
                self.assertNotIn("redacted",result.text)
                chain.read_bytes.assert_not_called()

    async def test_agent_view_is_read_only_and_excludes_private_traces(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:9093") as client:
            self.assertEqual(403, (await client.get("/api/agents")).status_code)
            self.assertEqual(405, (await client.post("/api/agents")).status_code)
            headers = {"X-ZD-View": "observation"}
            with patch("demo_observer.DISPLAY") as file:
                file.read_bytes.side_effect = FileNotFoundError
                self.assertIsNone((await client.get("/api/agents", headers=headers)).json())
                file.read_bytes.side_effect = None
                file.read_bytes.return_value = (
                    b'{"benchmark_eligible":false,"run":"demo","started":"a","updated":"b",'
                    b'"model":"example","calls":1,"tokens":null,"state":"STOP","private":"hidden",'
                    b'"steps":[{"stage":"Gaia","label":"STOP","detail":"timeout","trace":"hidden"}]}')
                result = await client.get("/api/agents", headers=headers)
                self.assertEqual(result.json()["steps"][0]["stage"], "Gaia")
                self.assertNotIn("hidden", result.text)
                self.assertEqual("no-store", result.headers["cache-control"])

    async def test_late_orders_never_change_the_recorded_stop_or_cross_runs(self):
        import json
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://127.0.0.1:9093") as client:
            with patch("demo_observer.CHECKOUT") as file, patch("demo_observer.FOLLOWUP") as note:
                file.read_bytes.return_value = json.dumps(dict(scenario="checkout",run="a",event="e",
                    state="STOP",started="a",updated="b",model="example",calls=2,tokens=11,
                    metrics={},steps=[],benchmark_eligible=False)).encode()
                note.exists.return_value = True
                for run,event in [("b","e"),("a","f"),("a","e")]:
                    note.read_bytes.return_value = json.dumps(dict(run=run,event=event,confirmed=2,
                        after_ready=[49.385,49.74],initial_status=500)).encode()
                    response = await client.get("/api/agents?checkout=true",headers={"X-ZD-View":"observation"})
                    self.assertEqual(response.json()["state"],"STOP")
                    self.assertEqual("followup" in response.json(),(run,event)==("a","e"))


if __name__ == "__main__":
    unittest.main()
