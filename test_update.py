import unittest
from update import extract,iso_date,due
import datetime as dt
class ParserTest(unittest.TestCase):
    def test_cass(self):
        s=dict(name='Cassazione',url='https://example.org/civile.page',mode='cass',area='')
        h='<article><a href="/dettaglio.page?contentId=ABC">Sentenza n. 12 del 11/12/2026</a><a href="/dettaglio.page?contentId=ABC">Vai al documento Responsabilità civile e limiti del risarcimento del danno del 12/12/26</a></article><article><a href="/dettaglio.page?contentId=DEF">Processo penale e imputati: motivazione della sentenza</a></article>'
        a=extract(s,h);self.assertEqual(len(a),1);self.assertEqual(a[0]['kind'],'Legittimità');self.assertEqual(a[0]['published'],'2026-12-12');self.assertEqual(a[0]['decision_date'],'2026-12-11')
    def test_editorial(self):
        s=dict(name='Rivista',url='https://example.org/news',mode='editorial',area='')
        h='<article><a href="/a">Tribunale di Lecce, sentenza 10 dicembre 2026: contratti e danno</a></article><article><a href="/b">La nuova legge di bilancio e le novità del settore</a></article><article><a href="https://other.org/a">Cassazione, sentenza sulla responsabilità civile</a></article>'
        a=extract(s,h);self.assertEqual(len(a),1);self.assertEqual(a[0]['kind'],'Merito');self.assertTrue(a[0]['local']);self.assertEqual(a[0]['decision_date'],'2026-12-10')
    def test_invalid_date(self):self.assertIsNone(iso_date('32/12/26'))
    def test_schedule(self):
        now=dt.datetime(2026,12,14,12,tzinfo=dt.timezone.utc)
        self.assertTrue(due({},now))
        for hours,status,wanted in [(6,'OK',False),(12,'OK',True),(6,'failed',True),(1,'failed',False)]:
            db={'last_attempt':(now-dt.timedelta(hours=hours)).isoformat(),'health':[{'status':status}]}
            self.assertEqual(due(db,now),wanted)
if __name__=='__main__':unittest.main()
