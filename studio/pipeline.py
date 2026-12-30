from pathlib import Path
from PIL import Image
from .core import LOCKED, STAGES, ff, probe, sha, write, StudioError, load

ROLES=["悬念开场","产品细节","核心卖点","使用氛围","主视觉","品牌收尾"]
MOTIONS=["缓慢推进","微距横移","缓慢推近","轻微环绕","缓慢拉远","固定镜头"]
CAPTIONS=["Discover","Details","Product focus","Experience","Hero shot","Brand"]
def execute(p,s,providers,allow_paid):
    c=p.config; base=p.path; files=[]; mode=c["mode"]
    def make(kind,shot,req,path):
        return p.job(providers[kind],kind,shot,req,base/path,c["attempts"],allow_paid)
    def rel(path): return str(Path(path).relative_to(base))
    def data(x): return p.get(x)
    plan=load(base/c["plan"]) if c.get("plan") else {}
    if s in plan:
        override=plan[s]
        if s in ("creative-planning","script-writing"):
            claimkey="confirmed_claims" if s=="creative-planning" else "claims"
            if not set(override[claimkey]).issubset(c["claims"]): raise StudioError("计划含未确认的卖点")
        if s=="script-writing" and override["duration"]!=c["duration"]: raise StudioError("剧本时长错误")
        if s=="visual-style" and (override["resolution"]!=[c["width"],c["height"]] or override["fps"]!=c["fps"]):
            raise StudioError("视觉规范尺寸或帧率与项目不匹配")
        if s=="storyboard-design":
            t=0
            if len(override["shots"])!=c["shots"]: raise StudioError("镜头数不匹配")
            for i,sh in enumerate(override["shots"],1):
                if sh["id"]!=f"S{i:02}" or sh["start"]!=t or any(x in sh["caption"] for x in ("\n","\r")):
                    raise StudioError("镜头编号、时间线或字幕不合法")
                t+=sh["duration"]
            if t!=c["duration"] or override["duration"]!=t: raise StudioError("分镜总时长错误")
        if s=="motion-prompt" and [x["id"] for x in override["prompts"]]!=[x["id"] for x in data("storyboard-design")["shots"]]:
            raise StudioError("运镜提示词与镜头不匹配")
        return override,[]
    if s=="creative-planning":
        return {"concept":c["brief"],"audience":c["audience"],"confirmed_claims":c["claims"],
                "product":c["product"],"brand":c["brand"],"style":c["style"],
                "strategy":"产品导向：引入、细节、卖点、体验、品牌收尾","source":"用户输入；未验证的卖点不写入"},[]
    if s=="script-writing":
        return {"duration":c["duration"],"narrative":" / ".join(ROLES),
                "voiceover":f'{c["brand"]} {c["product"]}。'+"。".join(c["claims"]),
                "claims":c["claims"],"note":"离线模板脚本；Codex 可在下一版替换为真实创意"},[]
    if s=="storyboard-design":
        n=c["shots"]; q,r=divmod(c["duration"],n); t=0; shots=[]
        for i in range(n):
            j=round(i*5/max(1,n-1)); d=q+(i<r)
            shots.append({"id":f"S{i+1:02}","start":t,"duration":d,"role":ROLES[j],"motion":MOTIONS[j],
                          "visual":f'{c["style"]}；{c["product"]}；{ROLES[j]}；仅使用已确认卖点',
                          "caption":CAPTIONS[j],"transition":"cut"})
            t+=d
        return {"shots":shots,"duration":t},[]
    if s=="visual-style":
        return {"style":c["style"],"palette":["深灰","暖白","琥珀点缀"],"lighting":"柔和轮廓光；不改变产品颜色",
                "composition":"原始产品比例、清晰文字、中心安全区","fps":c["fps"],"resolution":[c["width"],c["height"]]},[]
    if s=="asset-consistency":
        with Image.open(p.source) as im: dims=list(im.size)
        return {"source":c["image"],"sha256":sha(p.source),"source_dimensions":dims,"sku":c["sku"],
                "locked":LOCKED,"allowed":["灯光","背景","镜头运动"],"verification":"原图哈希已验证；语义一致性须人工检查"},[]
    if s=="keyframe-generation":
        out=[]
        for sh in data("storyboard-design")["shots"]:
            sid=sh["id"]; v=p.revision(sid); entry={"id":sid,"revision":v}
            for frame in ["first","last"]:
                req={"source":str(p.source),"source_sha256":c["image_sha256"],"shot":sid,"frame":frame,
                     "width":c["width"],"height":c["height"],"prompt":sh["visual"],
                     "asset_lock":data("asset-consistency"),"style":data("visual-style"),"revision":v}
                f=make("image",sid+"_"+frame,req,f"keyframes/{sid}_r{v}_{frame}.png")
                with Image.open(f) as im:
                    if im.size!=(c["width"],c["height"]): raise StudioError(f"{f.name} 分辨率错误")
                files.append(f); entry[frame]=rel(f)
            out.append(entry)
        return {"frames":out,"provider":providers["image"].name},files
    if s=="motion-prompt":
        return {"prompts":[{"id":sh["id"],"prompt":f'{sh["visual"]}；{sh["motion"]}；保持原图结构、比例、颜色、文字、LOGO、SKU；禁止变形、闪烁。'} for sh in data("storyboard-design")["shots"]]},[]
    if s=="video-generation":
        frames={x["id"]:x for x in data("keyframe-generation")["frames"]}
        prompts={x["id"]:x["prompt"] for x in data("motion-prompt")["prompts"]}
        clips=[]
        for sh in data("storyboard-design")["shots"]:
            sid=sh["id"]; k=frames[sid]; v=k["revision"]
            first,last=base/k["first"],base/k["last"]
            req={"shot":sid,"first":str(first),"last":str(last),"first_sha256":sha(first),"last_sha256":sha(last),
                 "duration":sh["duration"],"fps":c["fps"],"width":c["width"],"height":c["height"],"prompt":prompts[sid],"revision":v}
            f=make("video",sid,req,f"clips/{sid}_r{v}.mp4"); files.append(f)
            clips.append({"id":sid,"path":rel(f),"duration":sh["duration"],"revision":v})
        return {"clips":clips,"provider":providers["video"].name},files
    if s=="audio-production":
        f=make("audio","master",{"duration":c["duration"],"voiceover":data("script-writing")["voiceover"],
               "music_policy":"只允许授权音频或原创素材；Mock 静音；禁止抓取受保护音乐"},
               "audio/mix.wav")
        return {"mix":rel(f),"provider":providers["audio"].name,"note":"Mock 静音占位" if providers["audio"].name=="mock" else "授权导入音频或配置的供应商输出"},[f]
    if s=="auto-editing":
        dest=base/"editing"; dest.mkdir(exist_ok=True)
        shots=data("storyboard-design")["shots"]; clips=data("video-generation")["clips"]
        # Normalize every clip to exact target geometry/rate and duration, using last-frame padding when short.
        norm=[]
        for sh,clip in zip(shots,clips):
            f=dest/f'{sh["id"]}_normalized.mp4'
            ff("-i",base/clip["path"],"-an","-vf",
               f'scale={c["width"]}:{c["height"]}:force_original_aspect_ratio=decrease,pad={c["width"]}:{c["height"]}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={c["fps"]},tpad=stop_mode=clone:stop_duration={sh["duration"]},format=yuv420p',
               "-t",sh["duration"],"-c:v","libx264","-threads","2","-preset","ultrafast","-crf","22",f)
            norm.append(f)
        concat=dest/"concat.txt"
        concat.write_text("".join(f"file '{f.name}'\n" for f in norm),encoding="utf-8")
        srt=dest/"captions.srt"
        def stamp(t): return f"{t//3600:02}:{t//60%60:02}:{t%60:02},000"
        srt.write_text("\n".join(f'{i+1}\n{stamp(x["start"])} --> {stamp(x["start"]+x["duration"])}\n{x["caption"]}\n' for i,x in enumerate(shots)),encoding="utf-8")
        rough=dest/"rough.mp4"
        ff("-f","concat","-safe","1","-i",concat,"-i",base/data("audio-production")["mix"],"-i",srt,
           "-map","0:v:0","-map","1:a:0","-map","2:s:0","-c:v","copy","-c:a","aac","-af","apad","-c:s","mov_text","-t",c["duration"],"-movflags","+faststart",rough)
        return {"rough":rel(rough),"subtitles":rel(srt),"shots":shots,"audio":data("audio-production")["mix"],
                "transitions":"hard cuts","note":"SRT 为软字幕，兼容 MP4；可用剪辑软件精修"},[rough,srt,concat,*norm]
    if s=="quality-control":
        f=base/data("auto-editing")["rough"]; info=probe(f)
        vs=next((a for a in info["streams"] if a["codec_type"]=="video"),{})
        duration=float(info["format"]["duration"])
        checks={"duration":abs(duration-c["duration"])<=.15,"dimensions":(vs.get("width"),vs.get("height"))==(c["width"],c["height"]),
                "fps":vs.get("r_frame_rate")==f'{c["fps"]}/1',"audio_track":any(a["codec_type"]=="audio" for a in info["streams"]),
                "source_hash":sha(p.source)==c["image_sha256"],"all_clips_present":all((base/x["path"]).is_file() for x in data("video-generation")["clips"])}
        # Decode whole video to catch corruption.
        ff("-i",f,"-map","0:v:0","-f","null","-")
        checks["decodable"]=True
        result={"technical_pass":all(checks.values()),"checks":checks,"semantic_review":"pending_human" if mode!="mock" else "not_applicable_mock",
                "human_checklist":LOCKED+["闪烁","运动连贯","字幕","音频版权与音量"],"duration":duration}
        return result,[]
    if s=="final-export":
        if not data("quality-control")["technical_pass"]: raise StudioError("质检失败，禁止导出")
        import shutil
        output=base/"output"; output.mkdir(exist_ok=True)
        f=output/"final.mp4"; shutil.copy2(base/data("auto-editing")["rough"],f)
        manifest=output/"delivery.json"
        write(manifest,{"mode":mode,"mock":mode=="mock","video":rel(f),"sha256":sha(f),"budget":p.budget(),
                        "reviewed":p.approved("quality-control"),"technical_report":"stages/quality-control.json",
                        "disclosure":"Mock 是静态测试画面和静音，不是真实 AI 成片。" if mode=="mock" else "用户须核验视觉和授权；供应商结果不保证产品完全一致。"})
        return {"video":rel(f),"manifest":rel(manifest),"mock":mode=="mock"},[f,manifest]
    raise StudioError("unknown stage")
