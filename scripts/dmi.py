"""Render and publish one time-stamped public market forecast. Never logs token."""
import argparse, datetime as dt, json, os, pathlib, re, subprocess, time
import urllib.parse, urllib.request, urllib.error
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parents[1]
KST = ZoneInfo("Asia/Seoul")
ET = ZoneInfo("America/New_York")
TICKERS = ["^NDX","MU","NVDA","TSM","GOOGL"]
NAMES = ["NASDAQ 100","MICRON","NVIDIA","TSMC","ALPHABET"]
LABELS = ["상승","횡보","하락"]
COLORS = ["#66C9A7","#EACB86","#E98F8F"]
BG, GOLD, WHITE, MUTED = "#0C1830","#DAB771","#F5F7FA","#BAC8DD"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
def font(size,bold=False):
    return ImageFont.truetype(BOLD if bold else FONT,size,index=1)
def load(path):
    d=json.loads(path.read_text())
    day=dt.date.fromisoformat(d["target_session_et"])
    assert d["forecast_date"]==str(day)
    issue=dt.datetime.fromisoformat(d["issued_at_kst"])
    if issue.tzinfo is None: issue=issue.replace(tzinfo=KST)
    issue=issue.astimezone(KST)
    opening=dt.datetime.combine(day,dt.time(9,30),ET)
    assert issue<opening and issue.date()==day and day.weekday()<5
    assert d.get("session_confirmed_open") is True
    assert [a["ticker"] for a in d["predictions"]]==TICKERS
    for a in d["predictions"]:
        p=[a[k] for k in ("probability_up","probability_flat","probability_down")]
        assert all(type(v) is int and 0<=v<=100 for v in p) and sum(p)==100
        assert len([k for k,v in enumerate(p) if v==max(p)])==1
        assert a["prediction"]==["UP","FLAT","DOWN"][p.index(max(p))]
        assert a["scoring"] in ("ELIGIBLE","EXCLUDED")
        if a["scoring"]=="ELIGIBLE": assert isinstance(a["reference_close"],(int,float)) and a["reference_close"]>0
        for k in ["catalysts","counter","invalidation","source_label"]: assert isinstance(a[k],str) and 0<len(a[k])<=110
    assert len(d["caption"])<=1800 and len(d["caption"])>0
    return d, opening, issue
def wrap(draw,s,x,y,w,size=38,limit=3):
    f=font(size); lines=[]
    for line in s.splitlines():
        buf=""
        for ch in line:
            if draw.textlength(buf+ch,font=f)>w and buf: lines.append(buf); buf=ch
            else: buf+=ch
        lines.append(buf)
    if len(lines)>limit: raise ValueError("Card text too long; shorten input")
    for i,line in enumerate(lines): draw.text((x,y+i*(size+13)),line,font=f,fill=WHITE)
def layout(d,i):
    im=Image.new("RGB",(1080,1350),BG); q=ImageDraw.Draw(im)
    def t(x,y,s,size=38,color=WHITE,b=False): q.text((x,y),s,font=font(size,b),fill=color)
    q.rounded_rectangle((45,45,1035,1305),radius=30,outline="#31445C",width=2)
    t(90,83,"DAILY MARKET INTELLIGENCE",30,GOLD,True)
    t(90,131,d["forecast_date"].replace("-",".")+"  ·  EVENING FORECAST",29,MUTED)
    q.line((90,194,990,194),fill=GOLD,width=3)
    if i==0:
        t(90,230,"미국 정규장 5개 예측",58,WHITE,True)
        t(90,320,"직전 종가 대비 ±1% 판정 기준",32,MUTED)
        for j,a in enumerate(d["predictions"]):
            y=415+j*143; p=[a[k] for k in ("probability_up","probability_flat","probability_down")]; k=p.index(max(p))
            q.rounded_rectangle((90,y,990,y+112),radius=15,fill="#182944")
            t(120,y+25,NAMES[j],39,WHITE,True)
            s=f"{LABELS[k]} {p[k]}%"
            q.text((955,y+25),s,font=font(42,True),fill=COLORS[k],anchor="ra")
    else:
        a=d["predictions"][i-1]; p=[a[k] for k in ("probability_up","probability_flat","probability_down")]; k=p.index(max(p))
        t(90,234,NAMES[i-1],64,WHITE,True); t(92,324,a["ticker"],36,GOLD)
        close=a.get("reference_close")
        base=("기준 종가 미확인" if close is None else f"기준 종가 {close:,.2f}")
        if a["scoring"]=="EXCLUDED": base+=" · 채점 제외"
        t(90,387,base,32,MUTED)
        for j,v in enumerate(p):
            x=90+j*305; q.rounded_rectangle((x,455,x+290,625),radius=18,fill="#182944")
            q.text((x+145,480),LABELS[j],font=font(33),fill=MUTED,anchor="ma")
            q.text((x+145,535),f"{v}%",font=font(60,True),fill=COLORS[j],anchor="ma")
        t(90,667,LABELS[k]+" 우세",43,COLORS[k],True)
        for y,label,key in [(750,"근거","catalysts"),(908,"반대 시나리오","counter"),(1066,"무효화 조건","invalidation")]:
            t(90,y,label,28,GOLD,True); wrap(q,a[key],90,y+42,900,31,2)
        t(90,1215,a["source_label"],25,MUTED)
    q.line((90,1252,990,1252),fill="#42546E",width=2)
    t(90,1264,"@nasdaq_g.o.d",28,GOLD)
    q.text((990,1264),f"{i+1:02d}/06",font=font(28),fill=MUTED,anchor="ra")
    return im
def render(d,out):
    out.mkdir(parents=True,exist_ok=True)
    for i in range(6):
        p=out/f"{i+1:02d}.jpg"
        layout(d,i).save(p,format="JPEG",quality=94,optimize=True)
        assert Image.open(p).size==(1080,1350)
def api(method,path,params=None):
    token=os.environ["IG_ACCESS_TOKEN"]
    version=os.getenv("IG_GRAPH_VERSION","v27.0")
    if not re.fullmatch(r"v\d+\.\d+",version): raise ValueError("Invalid Graph version")
    if not re.fullmatch(r"[0-9]+(?:/(?:media|media_publish))?",path): raise ValueError("Invalid Graph path")
    enc=urllib.parse.urlencode(params or {}).encode()
    url=f"https://graph.facebook.com/{version}/{path}"+("?" + enc.decode() if method=="GET" and enc else "")
    req=urllib.request.Request(url,data=enc if method=="POST" else None,method=method,headers={"Authorization":"Bearer "+token,"Content-Type":"application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req,timeout=35) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: err=json.load(e)["error"]; codes=(err.get("code"),err.get("error_subcode"))
        except Exception: codes=(e.code,None)
        raise RuntimeError(f"Graph request failed: HTTP {e.code}, codes {codes}") from None
def wait_ready(ident):
    for _ in range(30):
        st=api("GET",str(ident),{"fields":"status_code"}).get("status_code")
        if st=="FINISHED": return
        if st in ("ERROR","EXPIRED"): raise RuntimeError("Media container "+st)
        time.sleep(5)
    raise RuntimeError("Media processing timeout")
def ensure_fresh(opening,issue):
    now=dt.datetime.now(KST)
    if not issue<=now<opening: raise ValueError("Forecast is not in the permitted pre-market publishing window")
def publish(d,opening,issue,urls):
    ensure_fresh(opening,issue)
    account=os.environ["IG_ACCOUNT_ID"]
    if not re.fullmatch(r"\d+",account): raise ValueError("Invalid account ID")
    me=api("GET",account,{"fields":"id,username"})
    if me.get("username")!="nasdaq_g.o.d": raise RuntimeError("Wrong Instagram account")
    marker=f"DMI-{d['forecast_date']}-EVENING"
    recent=api("GET",account+"/media",{"fields":"id,caption,permalink","limit":50})["data"]
    for p in recent:
        if marker in p.get("caption",""):
            print("Already published:",p["id"],p.get("permalink","")); return
    for url in urls:
        with urllib.request.urlopen(url,timeout=30) as r:
            if r.status!=200 or not r.headers.get_content_type().startswith("image/"): raise RuntimeError("Image is not publicly accessible")
    children=[]
    for url in urls:
        ensure_fresh(opening,issue)
        ident=api("POST",account+"/media",{"image_url":url,"is_carousel_item":"true"})["id"]
        wait_ready(ident); children.append(ident)
    caption=d["caption"].strip()+"\n\n"+marker+"\n주관적 시나리오 확률이며 통계 보정 모델이 아닙니다."
    parent=api("POST",account+"/media",{"media_type":"CAROUSEL","children":",".join(children),"caption":caption})["id"]
    wait_ready(parent); ensure_fresh(opening,issue)
    # Never automatically retry the non-idempotent publication request.
    published=api("POST",account+"/media_publish",{"creation_id":parent})["id"]
    verified=api("GET",str(published),{"fields":"id,permalink,caption"})
    if marker not in verified.get("caption",""): raise RuntimeError("Published media verification failed")
    print("Published and verified:",published,verified.get("permalink",""))
def main():
    p=argparse.ArgumentParser(); p.add_argument("manifest",type=pathlib.Path); p.add_argument("--render-only",action="store_true"); p.add_argument("--require-fresh",action="store_true"); p.add_argument("--sha"); p.add_argument("--repo")
    args=p.parse_args(); d,opening,issue=load(args.manifest)
    if args.require_fresh:
        ensure_fresh(opening,issue)
        if args.manifest.stem != d["forecast_date"]: raise ValueError("Manifest filename/date mismatch")
    dest=ROOT/"public"/d["forecast_date"]
    if args.render_only: render(d,dest); print("Rendered 6 images"); return
    ensure_fresh(opening,issue)
    if not args.sha or not re.fullmatch("[0-9a-f]{40}",args.sha) or not args.repo or not re.fullmatch(r"[\w.-]+/[\w.-]+",args.repo): raise ValueError("Repository and immutable SHA required")
    publish(d,opening,issue,[f"https://raw.githubusercontent.com/{args.repo}/{args.sha}/public/{d['forecast_date']}/{i:02d}.jpg" for i in range(1,7)])
if __name__=="__main__": main()
