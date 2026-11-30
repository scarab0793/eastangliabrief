import unittest,json,importlib.util
from pathlib import Path
root=Path(__file__).resolve().parent.parent
def load(name):return json.loads((root/"data"/name).read_text())
spec=importlib.util.spec_from_file_location("gate",root/"scripts/editorial_gate.py")
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
class Geography(unittest.TestCase):
    def test_coverage(self):
        reg=load("sources.json");news=load("news.json");cfg=load("collector-config.json")
        expected={t["id"] for t in reg["towns"] if t["active"]}
        self.assertEqual(len(expected),28)
        self.assertEqual(expected,{c["id"] for c in news["cities"]})
        self.assertEqual(expected,set(cfg["regions"]))
        self.assertEqual(expected,set(cfg["county_by_town"]))
        for county,code in [("norfolk","NFK"),("suffolk","SFK")]:
            self.assertEqual(len([c for c in news["cities"] if c["county"]==code]),14)
            self.assertEqual({c["id"] for c in news["cities"] if c["county"]==code},{t["id"] for t in reg["towns"] if t["county"]==county})
        for c in news["cities"]: self.assertTrue(c["sources"])
    def test_ambiguous_new_town(self):
        cfg=load("collector-config.json");names={c["id"]:c["name"] for c in load("news.json")["cities"]}
        title="Work begins on flood defences in Newmarket"
        with self.assertRaises(g.Hold):g.claim(title,["Construction has begun on flood defences in Newmarket."],"Construction has begun on flood defences in Newmarket.",cfg,names)
        sentence="Construction has begun on flood defences in Newmarket, Suffolk."
        self.assertEqual(g.claim(title,[sentence],sentence,cfg,names)["town"],"newmarket")
if __name__=="__main__":unittest.main()
