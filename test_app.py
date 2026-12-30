import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from app import BASE, inspect_csv, Handler

HEAD = "invoice_id,date,customer,amount,status\n"


class TestSheetGuard(unittest.TestCase):
    def test_sample(self):
        r = inspect_csv((BASE/"sample.csv").read_text())
        self.assertEqual((r["rows"],r["valid"],r["rejected"],len(r["issues"])), (16,10,6,7))
        self.assertEqual(r["totals"], {"paid":"2645.25","pending":"1270.00","overdue":"345.50"})
        self.assertEqual(r["total"], "4260.75")
    def test_duplicates(self):
        r = inspect_csv(HEAD+"A,2026-11-01,Fictional,1,paid\na,2026-11-01,Fictional,1,paid")
        self.assertEqual(r["valid"],0)
        self.assertEqual([x["reason"] for x in r["issues"]], ["Duplicate invoice ID"]*2)
    def test_quoted(self):
        r=inspect_csv(HEAD+'A,2026-11-01,"Fictional, Inc.",0.10,PAID\nB,2026-11-01,Fictional,0.20,paid')
        self.assertEqual(r["total"],"0.30")
        self.assertEqual(r["clean"][0]["customer"],"Fictional, Inc.")
    def test_nonfinite(self):
        for value in ["NaN","Infinity","1e4","-10","0","1.234"]:
            self.assertEqual(inspect_csv(HEAD+f"A,2026-11-01,Fictional,{value},paid")["valid"],0)
    def test_bad_header(self):
        with self.assertRaises(ValueError):
            inspect_csv("x,y\n1,2")
    def test_bad_row_shape(self):
        with self.assertRaises(ValueError):
            inspect_csv(HEAD+"A,2026-11-01")
    def test_empty(self):
        self.assertEqual(inspect_csv(HEAD)["rows"],0)
    def test_http(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        root=f"http://127.0.0.1:{server.server_port}"
        try:
            self.assertIn(b"SheetGuard",urlopen(root+"/").read())
            sample=urlopen(root+"/sample").read()
            output=json.load(urlopen(Request(root+"/inspect", data=sample, method="POST")))
            self.assertEqual(output["valid"],10)
            with self.assertRaises(HTTPError) as cm:
                urlopen(Request(root+"/inspect", data=b"x,y",method="POST"))
            self.assertEqual(cm.exception.code,400)
        finally:
            server.shutdown(); server.server_close(); thread.join()

if __name__=="__main__":
    unittest.main()
