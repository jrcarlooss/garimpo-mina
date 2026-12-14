import json, io, textwrap, urllib.request, os
from PIL import Image, ImageDraw, ImageFont
BASE=os.path.expanduser('~/workspace/storefront-netlify/garimpo-mina')
d=json.load(open(f'{BASE}/products.json')); ps=d if isinstance(d,list) else d.get('products',[])
for p in ps: p['desc']=round((1-p['price']/p['old'])*100) if p.get('old') and p['old']>p['price'] else 0
cand=[p for p in ps if p.get('img','').startswith('http') and 25<=p['desc']<=65 and p.get('affiliate')]
seen={}; sel=[]
for p in sorted(cand,key=lambda x:-x['desc']):
    if seen.get(p['cat'],0)>=2: continue
    seen[p['cat']]=seen.get(p['cat'],0)+1; sel.append(p)
    if len(sel)==10: break
def font(sz,bold=True):
    for f in ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if os.path.exists(f): return ImageFont.truetype(f,sz)
    return ImageFont.load_default()
PURPLE=(168,85,247); ORANGE=(251,146,60); DARK=(24,16,38); WHITE=(255,255,255)
out=[]
for i,p in enumerate(sel,1):
    img=Image.new('RGB',(1000,1500),DARK); dr=ImageDraw.Draw(img)
    dr.rectangle([0,0,1000,150],fill=PURPLE)
    dr.text((60,45),'MINA DO GARIMPO',font=font(52),fill=WHITE)
    dr.rounded_rectangle([60,185,470,265],radius=40,fill=ORANGE)
    dr.text((95,202),'ACHADO DO DIA',font=font(42),fill=DARK)
    try:
        req=urllib.request.Request(p['img'],headers={'User-Agent':'Mozilla/5.0'})
        ph=Image.open(io.BytesIO(urllib.request.urlopen(req,timeout=20).read())).convert('RGB')
        ph.thumbnail((880,720))
        card=Image.new('RGB',(880,720),WHITE); card.paste(ph,((880-ph.width)//2,(720-ph.height)//2))
        img.paste(card,(60,300))
    except Exception as e:
        dr.rectangle([60,300,940,1020],fill=(60,45,90)); dr.text((90,620),'Foto do produto',font=font(48),fill=WHITE)
    name=p['name'][:70]
    y=1060
    for line in textwrap.wrap(name,26)[:3]:
        dr.text((60,y),line,font=font(54),fill=WHITE); y+=66
    dr.text((60,1280),f"Cerca de {p['desc']}% off em 14/12",font=font(44),fill=ORANGE)
    dr.rounded_rectangle([60,1350,940,1450],radius=50,fill=PURPLE)
    dr.text((330,1378),'Ver oferta',font=font(52),fill=WHITE)
    fn=f"{BASE}/pinterest/pins/pin-{i:02d}-{p['id']}.png"; img.save(fn)
    out.append({**{k:p[k] for k in ('id','name','store','cat','desc','url')},'file':fn})
    print(i,p['cat'],p['desc'],p['name'][:60])
json.dump(out,open('/tmp/pins.json','w'),ensure_ascii=False,indent=1)
