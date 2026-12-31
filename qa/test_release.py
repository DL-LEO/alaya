import json
import sys
import unittest
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from knowledge import configure, scan, SWITCHES
from lib.runtime import knowledge_paths, load_effective_config, AlayaError
from lib.tree import category_path, discover_categories
from lib.yaml_utils import get_all_cards
from lib.import_engine import plan_import, apply_import_plan
from lib.link_utils import scan_links
from perfume_knowledge import plan_boost_cards, plan_decay_all
from perfume import run_xunxi
from build_index import build
from health_check import check_structure


class Release(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.p = knowledge_paths(t.name)
        for k in ("wiki", "memory", "manas", "raw"):
            self.p[k].mkdir(parents=True)
        self.p["config"].write_text('{"knowledge":{"sleep_counter":780}}')
        self.w = self.p["wiki"]
        self.card = self.w/"人物/学者/示例/old.md"
        self.card.parent.mkdir(parents=True)
        self.card.write_text("---\ntitle: old\ndescription: valid description\nstrength: 0.01\nstrength_updated_at: 2001-01-01\n---\nneedle\n",encoding="utf8")

    def cfg(self):
        return load_effective_config(self.root)

    def test_layout(self):
        from lib.runtime import resolve_kb_root
        from lib.link_utils import build_link_index, resolve_link
        self.assertEqual([self.p[k].name for k in ("alaya","wiki","raw")],
                         ["alaya-roles-config","wiki-knowledge","raw-materials"])
        self.assertEqual(resolve_kb_root(self.root),self.root.resolve())
        idx=build_link_index(self.w)
        for prefix in ("wiki/","wiki-knowledge/"):
            key=prefix+"人物/学者/示例/old"
            self.assertEqual(resolve_link(idx,self.card,key)["status"],"ok")
        with self.assertRaises(AlayaError): category_path(self.w,"raw-materials")
        legacy=self.root/"legacy"
        (legacy/"alaya").mkdir(parents=True)
        (legacy/"alaya/config.json").write_text("{}")
        self.assertEqual(knowledge_paths(legacy)["wiki"],legacy/"wiki")
        self.assertEqual(resolve_kb_root(legacy),legacy.resolve())
        (legacy/"raw-materials").mkdir()
        with self.assertRaises(AlayaError): knowledge_paths(legacy)

    def test_default_and_all_active(self):
        before = self.card.read_bytes()
        k = self.cfg()["knowledge"]
        self.assertFalse(any(k[x+"_enabled"] for x in SWITCHES))
        self.assertTrue(list(scan(self.w,k,"needle"))[0][1]["active"])
        self.assertFalse(run_xunxi(self.p,self.cfg(),True))
        self.assertFalse(plan_boost_cards(self.w,[self.card],k,date.today(),"a")[0])
        configure(self.p,{"sleep":True})
        self.assertFalse(list(scan(self.w,self.cfg()["knowledge"]))[0][1]["active"])
        configure(self.p,dict.fromkeys(SWITCHES,False))
        self.assertTrue(list(scan(self.w,self.cfg()["knowledge"]))[0][1]["active"])
        self.assertEqual(self.card.read_bytes(),before)

    def test_toggle(self):
        configure(self.p,{"boost":True,"decay":True})
        k = self.cfg()["knowledge"]
        self.assertEqual(plan_decay_all(self.w,k,date.today())[2],0)
        writes, dirty = plan_boost_cards(self.w,[self.card],k,date.today(),"a")
        self.assertEqual(dirty,["人物/学者/示例"])
        self.assertEqual(len(writes),1)
        k["decay_since"]="2020-01-01"
        self.assertEqual(plan_decay_all(self.w,k,date(2020,1,2))[2],1)
        self.card.write_text(writes[0][1],encoding="utf8")
        self.assertFalse(plan_boost_cards(self.w,[self.card],k,date.today(),"a")[0])

    def test_switch_matrix(self):
        from itertools import product
        from lib.yaml_utils import get_field_float, split_frontmatter
        for boost,decay,sleep in product([False,True],repeat=3):
            configure(self.p,dict(boost=boost,decay=decay,sleep=sleep))
            k=self.cfg()["knowledge"]
            k.update(decay_since="2025-01-01",strength_decay=0.5)
            hits=list(scan(self.w,k,"needle"))
            self.assertEqual(len(hits),1)
            self.assertEqual(hits[0][1]["active"],not sleep)
            writes,_=plan_boost_cards(self.w,[self.card],k,"2025-01-02","cite")
            self.assertEqual(bool(writes),boost)
            if boost:
                value=get_field_float(split_frontmatter(writes[0][1])[0],"strength")
                self.assertAlmostEqual(value,0.035 if decay else 0.04)
            self.assertEqual(plan_decay_all(self.w,k,"2025-01-02")[2],int(decay))

    def test_mixed_nested_index(self):
        (self.w/"人物/old.md").write_bytes(self.card.read_bytes())
        build(self.p,self.cfg())
        build(self.p,self.cfg(),category="人物/学者/示例")
        findings,stats=[],{}
        check_structure(self.p,findings,stats)
        self.assertEqual(findings,[])
        self.assertEqual(stats["cards"],2)
        self.assertEqual(scan_links(self.w)[1],[])
        self.assertFalse((self.w/"人物/学者/学者_category.md").exists())

    def test_hidden(self):
        for d in ["raw",".archive","assets","_data","personal-memory/life","personal-memory/private"]:
            (self.w/d).mkdir(parents=True)
            (self.w/d/"test.md").write_bytes(self.card.read_bytes())
        (self.card.parent/"secret.md").write_text("---\nsensitivity: private\n---\nhidden")
        self.assertEqual(len(get_all_cards(self.w)),1)
        self.assertEqual(discover_categories(self.w),["人物/学者/示例"])
        for bad in ["../bad","C:/file","a//b","/a","x/./y","personal-memory/life","raw","a/.x","a\\..\\b"]:
            with self.assertRaises(AlayaError): category_path(self.w,bad,True)

    def test_import(self):
        f=self.root/"paper.txt"
        f.write_text("A demonstrative paper with content that can be read.")
        plan=plan_import(self.p,f,"人物/学者/新建",True)
        self.assertEqual(apply_import_plan(self.p,plan)["created"],1)
        self.assertTrue((self.w/"人物/学者/新建/paper.md").is_file())
        self.assertEqual(plan_import(self.p,f,"人物/学者/新建",True)["items"][0]["action"],"duplicate")

    def test_memory(self):
        p=self.w/"personal-memory/preferences"
        p.mkdir(parents=True)
        (p/"work.md").write_bytes(self.card.read_bytes())
        configure(self.p,dict.fromkeys(SWITCHES,True))
        k=self.cfg()["knowledge"]
        self.assertEqual(list(scan(self.w,k,"personal-memory")),[])
        self.assertEqual(plan_boost_cards(self.w,[p/"work.md"],k,date.today(),"a")[0],[])

    def test_separate_personal_tree(self):
        from import_paper import info, parse_args
        p=self.p["personal"]/"cards"/"preferences"
        p.mkdir(parents=True)
        test=p/"example.md"
        test.write_bytes(self.card.read_bytes())
        self.assertEqual(len(list(scan(self.w,self.cfg()["knowledge"]))),1)
        self.assertEqual(plan_boost_cards(self.w,[test],self.cfg()["knowledge"],date.today(),"a")[0],[])
        for source in [test,p,self.root]:
            with self.assertRaises(AlayaError):
                plan_import(self.p,source,"Docs",True)
        with self.assertRaises(AlayaError):
            info(parse_args([str(test),"--kb-root",str(self.root)]))
        with self.assertRaises(AlayaError):
            category_path(self.w,"personal-memory/preferences")

    def test_public_filter(self):
        from unittest.mock import patch
        from knowledge import public_matches
        base=dict(domain="preferences",scope="global",content="sample",
                  evidence=["example"],sensitivity="normal",source_ref="hidden")
        rows=[base,dict(base,scope="other"),dict(base,domain="life"),dict(base,sensitivity="private")]
        with patch("pathlib.Path.is_file",return_value=True),patch("knowledge.subprocess.run") as run:
            run.return_value.stdout=json.dumps(rows)
            out=public_matches(self.root,"test","--private",10)
            self.assertEqual(len(out),1)
            self.assertNotIn("source_ref",out[0])
            self.assertIn("--query=--private",run.call_args.args[0])

    def test_sources(self):
        self.card.write_text("---\nsource_file: a\nsource_pdf: b\nsource_path: c\n---\nX")
        findings,stats=[],{}
        check_structure(self.p,findings,stats)
        self.assertEqual(stats["broken_source_files"],3)


if __name__=="__main__":
    unittest.main()
