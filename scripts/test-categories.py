import unittest,json
from copy import deepcopy
from categories import TAXONOMY,IDS,classify,validate_article,validate_archive,ROOT
class Categories(unittest.TestCase):
    def test_taxonomy(self):
        sections=TAXONOMY["sections"]
        self.assertEqual(len(sections),14)
        self.assertEqual(len(IDS),13)
        self.assertEqual({s["id"] for s in sections},set(json.loads((ROOT/"data/sources.json").read_text())["categories"]))
    def test_archive(self):
        data=json.loads((ROOT/"data/news.json").read_text())
        self.assertGreaterEqual(validate_archive(data),1)
        self.assertGreaterEqual(data.get('archive_total',62),62)
        self.assertTrue(any(len(i["categories"])>1 for c in data["cities"] for i in c["items"]))
    def test_multi(self):self.assertEqual(classify("property","affordable housing"),["property","community"])
    def test_no_inference(self):self.assertEqual(classify("business","unknown"),["business"])
    def test_invalid(self):
        for tags in [[],["latest"],["business","business"],["unknown"],["sport"]]:
            with self.assertRaises(ValueError):validate_article({"category":"business","categories":tags})
    def test_duplicate(self):
        data=json.loads((ROOT/"data/news.json").read_text())
        c=next(c for c in data["cities"] if c["items"])
        c["items"].append(deepcopy(c["items"][0]))
        with self.assertRaises(ValueError):validate_archive(data)
    def test_evidence(self):
        with self.assertRaises(ValueError):validate_article({"category":"business","categories":["business","sport"],"category_classification":"verified_subject_v1","collector":{"topic":"broadband infrastructure"}})
if __name__=="__main__":unittest.main()
