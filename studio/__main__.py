import argparse, json, sys
from pathlib import Path
from .core import Project, create, STAGES, ReviewRequired, StudioError
from .providers import MockProvider, ImportProvider, GatewayProvider

def main(argv=None):
    ap=argparse.ArgumentParser(description="Codex AI Video Studio")
    sub=ap.add_subparsers(dest="cmd",required=True)
    n=sub.add_parser("new")
    n.add_argument("path"); n.add_argument("--image",required=True); n.add_argument("--brief",required=True)
    n.add_argument("--plan",help="Codex 编写的可选结构化创意计划")
    n.add_argument("--product",default="未命名产品"); n.add_argument("--brand",default=""); n.add_argument("--sku",default="default")
    n.add_argument("--audience",default="目标消费者"); n.add_argument("--claim",action="append",default=[])
    n.add_argument("--style",default="电影级商业摄影"); n.add_argument("--duration",type=int,default=30)
    n.add_argument("--shots",type=int,default=6); n.add_argument("--width",type=int,default=1080); n.add_argument("--height",type=int,default=1920)
    n.add_argument("--fps",type=int,default=30); n.add_argument("--budget-cents",type=int,default=0)
    n.add_argument("--attempts",type=int,default=3); n.add_argument("--review",action="store_true")
    n.add_argument("--mode",choices=["mock","import","gateway"],default="mock"); n.add_argument("--import-dir")
    r=sub.add_parser("run"); r.add_argument("path"); r.add_argument("--allow-paid",action="store_true"); r.add_argument("--stop-after",choices=STAGES)
    t=sub.add_parser("status"); t.add_argument("path")
    a=sub.add_parser("approve"); a.add_argument("path"); a.add_argument("stage")
    d=sub.add_parser("redo"); d.add_argument("path"); d.add_argument("shot")
    z=sub.add_parser("reconcile"); z.add_argument("path"); z.add_argument("job"); z.add_argument("actual_cents",type=int)
    args=ap.parse_args(argv); p=None
    try:
        if args.cmd=="new":
            c=vars(args).copy()
            for k in ["cmd","path","image","plan"]: c.pop(k)
            c["name"]=Path(args.path).name; c["claims"]=c.pop("claim")
            if c["mode"]=="import":
                if not c["import_dir"]: raise StudioError("import 模式必须指定授权素材目录")
                c["import_dir"]=str(Path(c["import_dir"]).resolve())
            p=create(args.path,args.image,c,args.plan); print(p.path); return 0
        p=Project(args.path)
        with p.lock():
            if args.cmd=="run":
                if p.config["mode"]=="gateway":
                    if not args.allow_paid: raise StudioError("Gateway 必须使用 --allow-paid 明确授权；没有发起请求")
                    providers={x:GatewayProvider(x) for x in ["image","video","audio"]}
                else:
                    provider=MockProvider() if p.config["mode"]=="mock" else ImportProvider(p.config["import_dir"])
                    providers={x:provider for x in ["image","video","audio"]}
                p.run(providers,args.allow_paid,args.stop_after)
            elif args.cmd=="approve": p.approve(args.stage)
            elif args.cmd=="redo": p.redo(args.shot)
            elif args.cmd=="reconcile": p.reconcile(args.job,args.actual_cents)
            print(json.dumps(p.report(),ensure_ascii=False,indent=2))
        return 0
    except ReviewRequired as e: print(str(e),file=sys.stderr); return 3
    except Exception as e: print(f"ERROR: {e}",file=sys.stderr); return 1
    finally:
        if p: p.close()
if __name__=="__main__": sys.exit(main())
