import re, json, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

SOURCES = [
 "https://rss-bridge.org/bridge01/?action=display&bridge=MinecraftBridge&category=News&format=Atom",
 "https://www.minecraft.net/en-us/feeds/community-content/rss",
]
NS = "http://www.w3.org/2005/Atom"
MEDIA = "http://search.yahoo.com/mrss/"
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; MinecraftNewsFeed/1.0)"})
    with urllib.request.urlopen(req,timeout=25) as r: return r.read()
def local(tag): return tag.rsplit("}",1)[-1]
def first(e,names):
    for x in e:
        if local(x.tag) in names and x.text: return x.text.strip()
    return ""
def image_in(text, base):
    text=html.unescape(text or "")
    m=re.search(r'<img\b[^>]*(?:src|data-src)=["\']([^"\']+)',text,re.I)
    return urljoin(base,m.group(1)) if m else ""
def page_image(url):
    try:
        page=fetch(url)[:350000].decode("utf-8","replace")
        for pattern in [r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)',r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']']:
            m=re.search(pattern,page,re.I)
            if m: return urljoin(url,html.unescape(m.group(1)))
    except Exception: pass
    return ""
def date(s):
    try: return datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError:
        try: return parsedate_to_datetime(s)
        except Exception: return datetime.now(timezone.utc)
items={}
for source in SOURCES:
    try:
        root=ET.fromstring(fetch(source))
        for e in root.iter():
            if local(e.tag) not in ("item","entry"): continue
            title=first(e,("title",))
            url=first(e,("guid","id"))
            for x in e:
                if local(x.tag)=="link" and (x.get("href") or x.text):
                    url=x.get("href") or x.text
                    if x.get("rel","alternate")=="alternate": break
            if not title or not url.startswith("http"): continue
            desc=first(e,("description","summary","content","encoded"))
            img=""
            for x in e.iter():
                if local(x.tag) in ("imageURL","thumbnail","content","enclosure"):
                    candidate=x.get("url") or (x.text or "")
                    if candidate.startswith("http") and (local(x.tag)!="content" or x.get("medium")=="image"):
                        img=candidate; break
            img=img or image_in(desc,url)
            if not img: img=page_image(url)
            if not img: continue
            d=date(first(e,("pubDate","published","updated")))
            if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
            if url not in items or not items[url]["image"]:
                items[url]=dict(title=title,url=url,image=img,date=d)
    except Exception as exc: print(source,exc)
if not items: raise RuntimeError("No illustrated news found; retaining previous feed")
rss=ET.Element("rss",{"version":"2.0","xmlns:media":MEDIA})
channel=ET.SubElement(rss,"channel")
for k,v in {"title":"Minecraft News","link":"https://www.minecraft.net/en-us","description":"Official Minecraft news with cover images"}.items(): ET.SubElement(channel,k).text=v
for item in sorted(items.values(),key=lambda x:x["date"],reverse=True)[:30]:
    e=ET.SubElement(channel,"item")
    for k,v in {"title":item["title"],"link":item["url"],"guid":item["url"],"pubDate":item["date"].strftime("%a, %d %b %Y %H:%M:%S GMT"),"description":f'<img src="{html.escape(item["image"],quote=True)}" />'}.items(): ET.SubElement(e,k).text=v
    ET.SubElement(e,"enclosure",{"url":item["image"],"type":"image/jpeg","length":"0"})
    ET.SubElement(e,"media:thumbnail",{"url":item["image"]})
    ET.SubElement(e,"media:content",{"url":item["image"],"medium":"image"})
Path("docs").mkdir(exist_ok=True)
ET.ElementTree(rss).write("docs/minecraft.xml",encoding="utf-8",xml_declaration=True)
print(f"Published {len(items)} illustrated stories")
