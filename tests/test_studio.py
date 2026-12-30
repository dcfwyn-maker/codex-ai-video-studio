import tempfile, unittest, sqlite3, json, os
from pathlib import Path
from PIL import Image
from unittest.mock import patch, MagicMock
from studio.core import create, Project, STAGES, GATES, ReviewRequired, StudioError, BudgetError, sha, probe, validate, ROOT
from studio.providers import MockProvider, Provider, GatewayProvider
from jsonschema import Draft202012Validator, ValidationError

class Paid(Provider):
    name="paid-test"; paid=True
    def __init__(self,fail=False): self.calls=0; self.fail=fail
    def quote(self,kind,request): return 20
    def generate(self,kind,request,target,job_id):
        self.calls+=1
        if self.fail: raise RuntimeError("simulated gateway timeout")
        Image.new("RGB",(64,64)).save(target)

class Flaky(MockProvider):
    name="flaky"
    def __init__(self): self.calls=0
    def generate(self,kind,r,target,job_id):
        self.calls+=1
        if self.calls==1: raise RuntimeError("temporary failure")
        return super().generate(kind,r,target,job_id)

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name)
        self.image=self.base/"asset.png"; Image.new("RGB",(128,160),"#ab8866").save(self.image)
        self.config={"name":"test","brief":"测试广告","product":"测试商品","brand":"Test","sku":"A",
                     "audience":"用户","claims":["已确认卖点"],"style":"电影","duration":2,"shots":2,
                     "width":160,"height":240,"fps":12,"review":False,"mode":"mock","import_dir":None,
                     "budget_cents":0,"attempts":3}
        self.p=None
    def tearDown(self):
        if self.p: self.p.close()
        self.tmp.cleanup()
    def make(self,**kw):
        self.p=create(self.base/"project",self.image,{**self.config,**kw})
        return self.p
    def providers(self,provider=None):
        provider=provider or MockProvider()
        return {x:provider for x in ["image","video","audio"]}
    def test_schema_and_skills(self):
        for f in (ROOT/"schemas").glob("*.schema.json"):
            Draft202012Validator.check_schema(json.loads(f.read_text()))
        self.assertEqual(len(list((ROOT/".agents/skills").glob("*/SKILL.md"))),13)
        self.assertEqual(len(list((ROOT/"templates").glob("*.md"))),13)
    def test_reject_invalid_config(self):
        with self.assertRaises((ValidationError,StudioError)):
            self.make(width=161)
    def test_refuse_overwrite_and_asset_mutation(self):
        p=self.make()
        with self.assertRaises(StudioError): create(p.path,self.image,self.config)
        p.source.write_bytes(b"changed")
        with self.assertRaises(StudioError): p.run(self.providers())
    def test_approval_resume_full_pipeline_redo(self):
        p=self.make(review=True); providers=self.providers()
        for gate in ["storyboard-design","keyframe-generation","quality-control"]:
            with self.assertRaises(ReviewRequired): p.run(providers)
            self.assertTrue(p.valid(gate)); p.approve(gate)
            if gate=="storyboard-design":
                p.close(); self.p=p=Project(self.base/"project")
        p.run(providers)
        for s in STAGES: self.assertTrue(p.valid(s),s)
        final=p.path/"output/final.mp4"
        self.assertAlmostEqual(float(probe(final)["format"]["duration"]),2,delta=.15)
        old=p.get("video-generation")["clips"]; other=p.path/old[1]["path"]; h=sha(other)
        count=len(p.report()["jobs"])
        p.run(providers); self.assertEqual(len(p.report()["jobs"]),count)
        p.redo("S01"); self.assertFalse(final.exists())
        with self.assertRaises(ReviewRequired): p.run(providers)
        p.approve("keyframe-generation")
        with self.assertRaises(ReviewRequired): p.run(providers)
        p.approve("quality-control"); p.run(providers)
        self.assertEqual(sha(other),h)
        self.assertEqual(p.get("video-generation")["clips"][1],old[1])
        self.assertEqual(p.get("video-generation")["clips"][0]["revision"],1)
        self.assertEqual(len(p.report()["jobs"]),count+3)
        self.assertTrue(json.loads((p.path/"output/delivery.json").read_text())["mock"])
    def test_budget_authorization_and_cache(self):
        p=self.make(budget_cents=30); provider=Paid()
        out=p.path/"image.png"; req={"shot":"S01"}
        with self.assertRaises(BudgetError): p.job(provider,"image","S01",req,out,3,False)
        self.assertEqual(provider.calls,0)
        p.job(provider,"image","S01",req,out,3,True)
        p.job(provider,"image","S01",req,out,3,True)
        self.assertEqual(provider.calls,1)
        with self.assertRaises(BudgetError): p.job(provider,"image","S02",req,p.path/"other.png",3,True)
        self.assertEqual(provider.calls,1); self.assertEqual(p.budget()["committed_cents"],20)
    def test_uncertain_paid_failure_and_reconcile(self):
        p=self.make(budget_cents=100); provider=Paid(True); out=p.path/"image.png"
        with self.assertRaises(StudioError): p.job(provider,"image","S01",{},out,3,True)
        with self.assertRaises(StudioError): p.job(provider,"image","S01",{},out,3,True)
        with self.assertRaises(BudgetError): p.job(provider,"image","S02",{},p.path/"other.png",3,True)
        self.assertEqual(provider.calls,1)
        job=p.report()["jobs"][0]["id"]; p.reconcile(job,5)
        provider.fail=False
        p.job(provider,"image","S01",{},out,3,True)
        self.assertEqual(p.budget()["committed_cents"],25)
    def test_mock_retry(self):
        p=self.make(); f=Flaky()
        r={"source":str(p.source),"shot":"S01","frame":"first","width":160,"height":240}
        p.job(f,"image","S01",r,p.path/"image.png",3,False)
        self.assertEqual(f.calls,2)
        self.assertEqual([x["status"] for x in p.report()["jobs"]],["failed","done"])
    def test_gateway_requires_explicit_env(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(StudioError): GatewayProvider("image")
    def test_gateway_protocol_and_settlement_offline(self):
        import base64
        p=self.make(budget_cents=100)
        environment={"VIDEO_STUDIO_GATEWAY_URL":"https://gateway.example/v1/generate",
                     "VIDEO_STUDIO_GATEWAY_TOKEN":"test-token","VIDEO_STUDIO_IMAGE_MODEL":"test-model",
                     "VIDEO_STUDIO_IMAGE_MAX_CENTS":"40"}
        body=json.dumps({"status":"succeeded","artifact_base64":base64.b64encode(self.image.read_bytes()).decode(),
                         "actual_cost_cents":17}).encode()
        with patch.dict(os.environ,environment,clear=True), patch("urllib.request.build_opener") as opener:
            response=MagicMock(); response.__enter__.return_value.read.return_value=body
            opener.return_value.open.return_value=response
            provider=GatewayProvider("image")
            req={"source":str(p.source),"source_sha256":sha(p.source),"shot":"S01"}
            p.job(provider,"image","S01",req,p.path/"img.png",3,True)
            sent=opener.return_value.open.call_args.args[0]
            payload=json.loads(sent.data)
            self.assertEqual(payload["model"],"test-model")
            self.assertEqual(payload["max_cost_cents"],40)
            self.assertNotIn("source",payload["parameters"])
            self.assertIn("source",payload["inputs_base64"])
            self.assertEqual(p.budget()["committed_cents"],17)
            self.assertEqual(p.report()["jobs"][0]["quoted_cents"],40)
    def test_codex_authored_plan(self):
        plan=self.base/"plan.json"
        plan.write_text(json.dumps({"storyboard-design":{"duration":2,"shots":[
            {"id":"S01","start":0,"duration":1,"role":"hero","motion":"static","visual":"product","caption":"First","transition":"cut"},
            {"id":"S02","start":1,"duration":1,"role":"ending","motion":"static","visual":"product","caption":"Second","transition":"cut"}]}}))
        self.p=create(self.base/"project",self.image,self.config,plan)
        self.p.run(self.providers(),stop_after="storyboard-design")
        self.assertEqual(self.p.get("storyboard-design")["shots"][0]["caption"],"First")
        (self.p.path/"input/plan.json").write_text("{}")
        with self.assertRaises(StudioError): self.p.run(self.providers())
    def test_run_lock(self):
        p=self.make(); other=Project(p.path)
        try:
            with p.lock():
                with self.assertRaises(StudioError):
                    with other.lock(): pass
        finally: other.close()

if __name__=="__main__": unittest.main()
