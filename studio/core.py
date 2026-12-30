from __future__ import annotations
import hashlib, json, os, shutil, sqlite3, subprocess, time, uuid
from pathlib import Path
from contextlib import contextmanager
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STAGES = ["creative-planning","script-writing","storyboard-design","visual-style",
          "asset-consistency","keyframe-generation","motion-prompt","video-generation",
          "audio-production","auto-editing","quality-control","final-export"]
GATES = {"storyboard-design", "keyframe-generation", "quality-control"}
LOCKED = ["结构","比例","颜色","包装文字","品牌LOGO","SKU"]
class StudioError(Exception): pass
class ReviewRequired(StudioError): pass
class BudgetError(StudioError): pass

def sha(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1<<20), b""): h.update(b)
    return h.hexdigest()

def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

def write(p, data):
    p=Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    q=p.with_name(p.name+".tmp")
    q.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    os.replace(q,p)

def validate(name, obj):
    location=ROOT/"schemas"/f"{name}.schema.json"
    schemas=ROOT/"schemas"
    registry=Registry().with_resources(
        (x.resolve().as_uri(),Resource.from_contents(load(x))) for x in schemas.glob("*.schema.json"))
    definition=load(location); definition["$id"]=location.resolve().as_uri()
    Draft202012Validator(definition,registry=registry).validate(obj)

def command(args):
    try:
        r=subprocess.run(args,check=True,capture_output=True,text=True,timeout=600)
        return r.stdout
    except subprocess.CalledProcessError as e:
        raise StudioError(f"{args[0]} failed: {e.stderr[-1500:]}") from e

def ff(*args):
    command(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y",*map(str,args)])

def probe(path):
    return json.loads(command(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))

def safe_path(base, rel):
    p=(base/rel).resolve()
    if not p.is_relative_to(base.resolve()): raise StudioError("非法项目路径")
    return p

class Project:
    def __init__(self, path):
        self.path=Path(path).resolve()
        self.config=load(self.path/"project.json"); validate("project",self.config)
        self.db=sqlite3.connect(self.path/"state.sqlite", timeout=15)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS stages(name TEXT PRIMARY KEY,status TEXT NOT NULL, digest TEXT, error TEXT);
        CREATE TABLE IF NOT EXISTS approvals(stage TEXT PRIMARY KEY,digest TEXT NOT NULL, approved_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, kind TEXT, shot TEXT, provider TEXT, status TEXT, amount INTEGER, detail TEXT, artifact TEXT, digest TEXT);
        CREATE TABLE IF NOT EXISTS revisions(shot TEXT PRIMARY KEY, n INTEGER NOT NULL);
        """)
        if "quoted_cents" not in {r[1] for r in self.db.execute("PRAGMA table_info(jobs)")}:
            self.db.execute("ALTER TABLE jobs ADD COLUMN quoted_cents INTEGER")
            self.db.execute("UPDATE jobs SET quoted_cents=amount WHERE quoted_cents IS NULL")
        self.db.commit()
    def close(self): self.db.close()
    @contextmanager
    def lock(self):
        # OS-level sqlite exclusive transaction in separate lock DB; released automatically on crash.
        lock=sqlite3.connect(self.path/"runlock.sqlite",timeout=1,isolation_level=None)
        try:
            try: lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as e: raise StudioError("项目正在运行，请稍后重试") from e
            yield
        finally: lock.close()
    @property
    def source(self): return safe_path(self.path,self.config["image"])
    def stage_file(self,s): return self.path/"stages"/(s+".json")
    def get(self,s): return load(self.stage_file(s))["data"]
    def status(self,s):
        return self.db.execute("SELECT * FROM stages WHERE name=?",(s,)).fetchone()
    def set_stage(self,s,status,digest=None,error=None):
        self.db.execute("INSERT OR REPLACE INTO stages VALUES(?,?,?,?)",(s,status,digest,error)); self.db.commit()
    def valid(self,s):
        r=self.status(s); p=self.stage_file(s)
        if not r or r["status"]!="done" or not p.is_file() or sha(p)!=r["digest"]: return False
        obj=load(p); validate(s,obj)
        return all((f:=safe_path(self.path,a["path"])).is_file() and sha(f)==a["sha256"] for a in obj["artifacts"])
    def approved(self,s):
        r=self.db.execute("SELECT digest FROM approvals WHERE stage=?",(s,)).fetchone()
        return bool(r and self.valid(s) and r["digest"]==sha(self.stage_file(s)))
    def approve(self,s):
        if s not in GATES or not self.valid(s): raise StudioError("审核节点尚未完成或文件已更改")
        if s=="quality-control" and not self.get(s)["technical_pass"]: raise StudioError("技术质检未通过，不能批准")
        self.db.execute("INSERT OR REPLACE INTO approvals VALUES(?,?,datetime('now'))",(s,sha(self.stage_file(s)))); self.db.commit()
    def invalidate(self,start):
        for s in STAGES[STAGES.index(start):]:
            self.db.execute("DELETE FROM stages WHERE name=?",(s,))
            self.db.execute("DELETE FROM approvals WHERE stage=?",(s,))
        self.db.commit()
        # Never expose a stale final result as current.
        for p in (self.path/"output"/"final.mp4",self.path/"output"/"delivery.json"):
            if p.exists(): p.unlink()
    def redo(self,shot):
        if not self.valid("storyboard-design") or shot not in [x["id"] for x in self.get("storyboard-design")["shots"]]:
            raise StudioError("未知镜头")
        self.db.execute("INSERT INTO revisions VALUES(?,1) ON CONFLICT(shot) DO UPDATE SET n=n+1",(shot,))
        self.db.commit()
        self.invalidate("keyframe-generation")
    def revision(self,shot):
        r=self.db.execute("SELECT n FROM revisions WHERE shot=?",(shot,)).fetchone()
        return r["n"] if r else 0
    def budget(self):
        total=self.db.execute("SELECT COALESCE(SUM(amount),0) FROM jobs").fetchone()[0]
        return {"limit_cents":self.config["budget_cents"],"committed_cents":total,
                "remaining_cents":self.config["budget_cents"]-total,"currency":"CNY","note":"保守计费上限；未对账不等于真实账单"}
    def job(self,provider,kind,shot,request,out,max_attempts,allow_paid):
        """Cache successful assets, reserve quoted maximum before invoking paid provider."""
        # Paths are transport details; content hashes make caches portable.
        stable={k:v for k,v in request.items() if not (k in ("source","first","last") and f"{k}_sha256" in request)}
        fingerprint=hashlib.sha256(json.dumps(stable,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:20]
        namespace=self.config.get("project_id",self.config["image_sha256"][:24])
        key=f"{namespace}:{provider.name}:{kind}:{shot}:{fingerprint}"
        out=Path(out); out.parent.mkdir(parents=True,exist_ok=True)
        for a in range(1,max_attempts+1):
            jid=f"{key}:{a}"
            r=self.db.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
            if r and r["status"]=="done":
                f=safe_path(self.path,r["artifact"])
                if f.is_file() and sha(f)==r["digest"]: return f
                if provider.paid: raise StudioError("已计费素材丢失，请先核对供应商并显式重做")
            if r and r["status"] in ("running","uncertain"):
                if provider.paid: raise StudioError("存在费用不确定任务；请先对账，禁止盲目重试: "+jid)
            if r and r["status"]=="failed": continue
            amount=provider.quote(kind,request)
            if type(amount) is not int or amount<0: raise BudgetError("供应商报价必须为非负整数分")
            if provider.paid and not allow_paid: raise BudgetError("未显式授权付费调用")
            if provider.paid and self.db.execute("SELECT 1 FROM jobs WHERE status IN ('running','uncertain') AND amount>0 LIMIT 1").fetchone():
                raise BudgetError("项目中存在尚未核实的付费任务，请先对账")
            if amount>self.budget()["remaining_cents"]: raise BudgetError("超过预算，未调用供应商")
            self.db.execute("INSERT OR REPLACE INTO jobs(id,kind,shot,provider,status,amount,detail,artifact,digest,quoted_cents) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (jid,kind,shot,provider.name,"running",amount,"",None,None,amount)); self.db.commit()
            tmp=out.with_name(out.stem+".part"+out.suffix)
            try:
                bill=provider.generate(kind,request,tmp,jid)
                if bill is not None and (type(bill) is not int or not 0<=bill<=amount):
                    raise StudioError("费用回执超出约定上限")
                settled=amount if bill is None else bill
                if not tmp.is_file() or tmp.stat().st_size==0: raise StudioError("供应商未返回素材")
                if kind=="image":
                    with Image.open(tmp) as im: im.verify()
                elif kind in ("video","audio"): probe(tmp)
                os.replace(tmp,out)
                self.db.execute("UPDATE jobs SET status='done',artifact=?,digest=?,amount=? WHERE id=?",
                    (str(out.relative_to(self.path)),sha(out),settled,jid)); self.db.commit()
                return out
            except Exception as e:
                tmp.unlink(missing_ok=True)
                st="uncertain" if provider.paid else "failed"
                self.db.execute("UPDATE jobs SET status=?,detail=? WHERE id=?",
                    (st,type(e).__name__,jid)); self.db.commit()
                if provider.paid: raise StudioError("付费任务状态不明确，已冻结保守预算，先对账") from e
                if a==max_attempts: raise
                time.sleep(.1)
        raise StudioError(f"{kind}/{shot} 已用尽重试次数；请显式重做或检查素材")
    def reconcile(self,job,actual):
        r=self.db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
        if not r or r["status"] not in ("running","uncertain") or not 0<=actual<=r["amount"]:
            raise StudioError("仅能对账不确定任务；金额不得超过保留上限")
        self.db.execute("UPDATE jobs SET status='failed',amount=?,detail='manual reconciliation' WHERE id=?",(actual,job)); self.db.commit()
    def run(self,providers,allow_paid=False,stop_after=None):
        from .pipeline import execute
        if sha(self.source)!=self.config["image_sha256"]: raise StudioError("原始资产已变化，请创建新项目")
        if self.config.get("plan") and sha(safe_path(self.path,self.config["plan"]))!=self.config["plan_sha256"]:
            raise StudioError("计划已变动，请创建新项目，以免破坏审批和缓存")
        for s in STAGES:
            if not self.valid(s):
                # Failed/running stage can resume using cached per-shot jobs.
                self.invalidate(s)
                self.set_stage(s,"running")
                try:
                    contract=load(ROOT/"schemas"/f"{s}-input.schema.json")
                    inputs={k:self.config if k=="project" else load(self.stage_file(k)) for k in contract["required"]}
                    validate(s+"-input",inputs)
                    data, files=execute(self,s,providers,allow_paid)
                    artifact=[{"path":str(Path(p).relative_to(self.path)),"sha256":sha(p)} for p in files]
                    obj={"stage":s,"mode":self.config["mode"],"data":data,"artifacts":artifact}
                    validate(s,obj)
                    write(self.stage_file(s),obj)
                    self.set_stage(s,"done",sha(self.stage_file(s)))
                except Exception as e:
                    self.set_stage(s,"failed",error=str(e)[:500]); raise
            must_review=self.config["review"] or (self.config["mode"]!="mock" and s!="storyboard-design")
            if s in GATES and must_review and not self.approved(s):
                raise ReviewRequired(f"等待人工审核: {s}")
            if stop_after==s: return
    def report(self):
        return {"project":self.config["name"],"mode":self.config["mode"],"budget":self.budget(),
                "stages":[{"name":s,"status":self.status(s)["status"] if self.status(s) else "pending",
                "approved":self.approved(s) if s in GATES else None} for s in STAGES],
                "jobs":[dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY rowid")]}

def create(path,image,config,plan=None):
    path=Path(path).resolve(); image=Path(image).resolve()
    if path.exists(): raise StudioError("项目目录已存在，拒绝覆盖")
    with Image.open(image) as im: im.verify()
    config={**config,"project_id":uuid.uuid4().hex,"image":"input/product"+image.suffix.lower(),"image_sha256":sha(image)}
    if config["duration"]<config["shots"]: raise StudioError("镜头数不可超过秒数")
    if config["width"]%2 or config["height"]%2: raise StudioError("宽高必须为偶数")
    if plan:
        plan=Path(plan).resolve()
        validate("plan",load(plan))
        config.update(plan="input/plan.json",plan_sha256=sha(plan))
    validate("project",config)
    path.mkdir(parents=True)
    (path/"input").mkdir()
    shutil.copy2(image,path/config["image"])
    if plan: shutil.copy2(plan,path/config["plan"])
    write(path/"project.json",config)
    return Project(path)
