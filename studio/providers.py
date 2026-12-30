from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import shutil, wave
from .core import ff, StudioError

class Provider:
    name="base"; paid=False
    def quote(self,kind,request): raise NotImplementedError
    def generate(self,kind,request,target,job_id): raise NotImplementedError

class MockProvider(Provider):
    name="mock"
    def quote(self,kind,request): return 0
    def generate(self,kind,r,target,job_id):
        if kind=="image":
            w,h=r["width"],r["height"]
            im=Image.new("RGB",(w,h),(19,25,33))
            d=ImageDraw.Draw(im)
            # Test fixture only: show the exact provided image as a flat card, no hallucinated geometry.
            d.rectangle((int(w*.07),int(h*.12),int(w*.93),int(h*.85)),outline=(105,126,143),width=max(2,w//250))
            with Image.open(r["source"]) as src:
                product=ImageOps.contain(ImageOps.exif_transpose(src).convert("RGBA"),(int(w*.70),int(h*.58)))
                x=(w-product.width)//2; y=(h-product.height)//2
                im.paste(product,(x,y),product)
            def font(size):
                try: return ImageFont.truetype("DejaVuSans.ttf",size)
                except OSError: return ImageFont.load_default(size=size)
            d.text((w//2,int(h*.065)),"MOCK  |  NOT AI-GENERATED",font=font(max(14,w//28)),anchor="mm",fill="#edbf70")
            d.text((w//2,int(h*.91)),f'{r["shot"]}  /  {r["frame"].upper()}  /  TEST ONLY',font=font(max(12,w//32)),anchor="mm",fill="#e5e9ee")
            im.save(target)
        elif kind=="video":
            # Exact duration, hard cut from start to end keyframe halfway through.
            half=r["duration"]/2
            ff("-loop","1","-framerate",r["fps"],"-t",half,"-i",r["first"],
               "-loop","1","-framerate",r["fps"],"-t",r["duration"]-half,"-i",r["last"],
               "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0,format=yuv420p[v]","-map","[v]",
               "-r",r["fps"],"-t",r["duration"],"-c:v","libx264","-threads","2","-preset","ultrafast","-crf","25",target)
        elif kind=="audio":
            with wave.open(str(target),"wb") as f:
                f.setnchannels(2); f.setsampwidth(2); f.setframerate(48000)
                f.writeframes(b"\0"*int(r["duration"]*48000*4))
        else: raise StudioError("未知素材类型")

class ImportProvider(Provider):
    """User supplies authorized finished assets. No network or fees."""
    name="import"
    def __init__(self,folder): self.folder=Path(folder).resolve()
    def quote(self,kind,request): return 0
    def generate(self,kind,r,target,job_id):
        name=({"image":lambda:f'{r["shot"]}_{r["frame"]}.png',
               "video":lambda:f'{r["shot"]}.mp4',
               "audio":lambda:"mix.wav"}[kind])()
        p=self.folder/name
        if not p.is_file(): raise StudioError(f"缺少授权导入素材 {name}")
        shutil.copyfile(p,target)

class GatewayProvider(Provider):
    """Generic HTTPS adapter for a user's own model gateway; not a vendor-specific API."""
    paid=True
    def __init__(self,kind):
        import os, hashlib
        from urllib.parse import urlsplit
        self.kind=kind
        self.url=os.environ.get("VIDEO_STUDIO_GATEWAY_URL","")
        self.token=os.environ.get("VIDEO_STUDIO_GATEWAY_TOKEN","")
        self.model=os.environ.get("VIDEO_STUDIO_"+kind.upper()+"_MODEL","")
        cap=os.environ.get("VIDEO_STUDIO_"+kind.upper()+"_MAX_CENTS","")
        u=urlsplit(self.url)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment or u.query or not self.token or not self.model:
            raise StudioError("Gateway 需要 HTTPS endpoint、token 和明确模型")
        try: self.cap=int(cap)
        except ValueError: raise StudioError("Gateway 必须配置每请求费用上限（整数分）")
        if self.cap<1: raise StudioError("付费 Gateway 的每请求上限必须为正")
        # Provider identity distinguishes model, route and configured ceiling without storing API token.
        self.name="gateway-"+hashlib.sha256(f"{self.url}|{self.model}|{kind}|{self.cap}".encode()).hexdigest()[:12]
    def quote(self,kind,request):
        if kind!=self.kind: raise StudioError("供应商类型不匹配")
        return self.cap
    def generate(self,kind,r,target,job_id):
        import base64, json, urllib.request
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs): return None
        # Upload only explicit project input asset(s), never local private paths or credentials in body.
        args={k:v for k,v in r.items() if k not in ("source","first","last")}
        assets={}
        for name in ("source","first","last"):
            if name in r:
                f=Path(r[name])
                if f.stat().st_size>20*1024*1024: raise StudioError("单张输入超过20 MiB")
                assets[name]=base64.b64encode(f.read_bytes()).decode("ascii")
        body=json.dumps({"kind":kind,"model":self.model,"idempotency_key":job_id,
                         "max_cost_cents":self.cap,"parameters":args,"inputs_base64":assets},ensure_ascii=False).encode()
        req=urllib.request.Request(self.url,data=body,method="POST",headers={
            "Authorization":"Bearer "+self.token,"Content-Type":"application/json","Idempotency-Key":job_id})
        opener=urllib.request.build_opener(NoRedirect)
        with opener.open(req,timeout=300) as res:
            raw=res.read(128*1024*1024+1)
        if len(raw)>128*1024*1024: raise StudioError("Gateway 响应体过大")
        response=json.loads(raw)
        if response.get("status")!="succeeded": raise StudioError("Gateway 未返回成功状态；费用需核对")
        actual=response.get("actual_cost_cents")
        if type(actual) is not int or not 0<=actual<=self.cap: raise StudioError("Gateway 费用不符合约定上限")
        media=base64.b64decode(response["artifact_base64"],validate=True)
        target.write_bytes(media)
        return actual
