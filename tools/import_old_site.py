# -*- coding: utf-8 -*-
"""ייבוא תוכן מהאתר הישן (BrandWiz) לקובץ נתונים של Astro.

הרצה: python -X utf8 tools/import_old_site.py <raw_dir>
<raw_dir> = תיקייה עם קובצי HTML שנשמרו מהאתר הישן (category__X.html / page__X.html).
יוצר: src/data/pages.json, public/img/u/*.webp, public/editor/assets/*.pdf
"""
import hashlib, html, io, json, os, re, sys, urllib.parse, urllib.request
from html.parser import HTMLParser

from PIL import Image

B = "https://www.agrekal.co.il"
RAW = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMGDIR = os.path.join(ROOT, "public", "img", "u")
os.makedirs(IMGDIR, exist_ok=True)

# עמודים כפולים / שבורים באתר הישן -> הפניה
REDIRECTS = {
    "/category/גלריה": "/category/תמונות",
    "/category/ורמיקולייט-פתרון": "/category/ורמיקוליט",
    "/page/מצע-ורמיקוליט-100-ליטר": "/page/ורמיקולייט-2-100-ליטר-U",
}
EXISTING = set()
for fn in os.listdir(RAW):
    EXISTING.add("/" + fn[:-5].replace("__", "/"))


def fetch(url):
    q = B + urllib.parse.quote(urllib.parse.unquote(url.replace(B, "")), safe="/()")
    return urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()


IMGCACHE = {}


def local_img(src, maxw=1100):
    """מוריד תמונה, ממיר ל-WebP ומחזיר נתיב יחסי לבסיס."""
    src = html.unescape(src.strip())
    if src in IMGCACHE:
        return IMGCACHE[src]
    name = urllib.parse.unquote(src.split("/")[-1]).rsplit(".", 1)[0]
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-").lower() or "img"
    slug = f"{slug}-{hashlib.md5(src.encode()).hexdigest()[:6]}"
    out = os.path.join(IMGDIR, slug + ".webp")
    if not os.path.exists(out):
        try:
            im = Image.open(io.BytesIO(fetch(src)))
        except Exception as e:  # תמונה חסרה באתר הישן
            print("  ✖ img", src, e)
            IMGCACHE[src] = None
            return None
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        if im.width > maxw:
            im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=78, method=6)
    w, h = Image.open(out).size
    IMGCACHE[src] = {"src": f"/img/u/{slug}.webp", "w": w, "h": h}
    return IMGCACHE[src]


def local_pdf(href):
    path = urllib.parse.unquote(href.replace(B, ""))
    out = os.path.join(ROOT, "public", *path.strip("/").split("/"))
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(fetch(path))
    return path


def norm_link(href):
    href = html.unescape(href.strip())
    if href in ("", "#") or href.startswith("javascript"):
        return None
    if href.startswith(("tel:", "mailto:")):
        return href
    if href.startswith("/cdn-cgi/l/email-protection#"):
        return "mailto:" + cf_email(href.split("#")[1])
    if href.startswith(B):
        href = href[len(B):]
    elif href.startswith("http"):
        return href
    elif not href.startswith("/"):
        href = "/category/" + href  # קישור יחסי שבור באתר הישן
    p = urllib.parse.unquote(href).rstrip("/") or "/"
    if p.lower().endswith(".pdf"):
        return local_pdf(p)
    p = REDIRECTS.get(p, p)
    if p == "/" or p in EXISTING or p.startswith("/userfiles/"):
        return p
    return None  # יעד לא קיים באתר הישן


def cf_email(hexs):
    k = int(hexs[:2], 16)
    return "".join(chr(int(hexs[i:i + 2], 16) ^ k) for i in range(2, len(hexs), 2))


class Clean(HTMLParser):
    """HTML נקי: כותרות, פסקאות, רשימות, טבלאות, קישורים. בלי מחלקות וסגנונות."""
    KEEP = {"h2", "h3", "h4", "p", "br", "ul", "ol", "li", "strong", "b", "em", "a", "table", "thead", "tbody", "tr", "td", "th", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "span" and "__cf_email__" in (a.get("class") or ""):
            self.out.append(cf_email(a.get("data-cfemail", "")))
            self.stack.append("skipcf")
            return
        if tag == "div":
            self.out.append("<br>")
            return
        if tag not in self.KEEP:
            return
        if tag == "a":
            h = norm_link(a.get("href", ""))
            if h is None:
                self.stack.append("a-drop")
                return
            self.out.append(f'<a href="{html.escape(h)}">')
            self.stack.append("a")
            return
        if tag == "h2":
            tag = "h2"
        self.out.append(f"<{tag}>" if tag not in ("br", "hr") else f"<{tag}>")
        if tag not in ("br", "hr"):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "div":
            self.out.append("<br>")
            return
        if tag == "span" and self.stack and self.stack[-1] == "skipcf":
            self.stack.pop()
            return
        if tag == "a" and self.stack and self.stack[-1] in ("a", "a-drop"):
            t = self.stack.pop()
            if t == "a":
                self.out.append("</a>")
            return
        if tag in self.KEEP and tag not in ("br", "hr") and tag in self.stack:
            while self.stack:
                t = self.stack.pop()
                if t in ("a",):
                    self.out.append("</a>")
                elif t in self.KEEP:
                    self.out.append(f"</{t}>")
                if t == tag:
                    break

    def handle_data(self, data):
        if self.stack and self.stack[-1] == "skipcf":
            return
        data = re.sub(r"[\x00-\x08\x0b-\x1f\u200b]", "", data.replace("\xa0", " "))
        self.out.append(html.escape(data))

    def result(self):
        s = "".join(self.out)
        s = re.sub(r"\s+", " ", s)
        s = re.sub(r"(\s*<br>\s*){3,}", "<br><br>", s)
        # פסקאות לפי שבירה כפולה
        parts = [p.strip() for p in re.split(r"(?:\s*<br>\s*){2,}", s)]
        out = []
        for p in parts:
            p = re.sub(r"^(\s*<br>\s*)+|(\s*<br>\s*)+$", "", p).strip()
            if not p or p in ("<hr>",):
                continue
            if re.match(r"^<(h[234]|ul|ol|table|hr)", p) and re.search(r"</(h[234]|ul|ol|table)>$|<hr>$", p):
                out.append(p)
            else:
                out.append(f"<p>{p}</p>")
        s = "".join(out)
        s = re.sub(r"<p>\s*(<h[234]>)", r"\1", s)
        s = re.sub(r"(</h[234]>)\s*(<br>\s*)*", r"\1<p>", s)
        s = re.sub(r"<p>\s*</p>", "", s)
        s = re.sub(r"<p>\s*<br>\s*", "<p>", s)
        s = s.replace("<p><hr>", "<hr><p>")
        s = re.sub(r"<p>\s*</p>", "", s)
        s = re.sub(r"<p>\s*(<p>)", r"\1", s)
        for _ in range(3):
            s = re.sub(r"<(h[234]|li|ul|ol|p|strong|b)>(\s|<br>)*</\1>", "", s)
        s = re.sub(r"<p>\s*<ul>\s*</p>", "", s)
        s = re.sub(r"(<br>\s*)+(</(p|h[234]|li)>)", r"\2", s)
        s = re.sub(r"<ul>\s*</ul>", "", s)
        for _ in range(3):
            s = re.sub(r"<(h[234]|p|ul|li)>\s*(?=<(?:h[234]|p|ul)>|$)", "", s)
        s = re.sub(r"(</h[234]>)(?!\s*<)", r"\1<p>", s)
        s = re.sub(r"^(\s*</(p|li|ul)>)+", "", s)
        return s.strip()


class Balance(HTMLParser):
    """מאזן תגיות: פסקה/כותרת לא מכילות בלוקים, סוגר מה שנשאר פתוח, מוחק ריקים."""
    BLOCK = {"p", "h2", "h3", "h4", "ul", "ol", "table", "hr", "li", "tr", "td", "th", "thead", "tbody"}
    INLINE_ONLY = {"p", "h2", "h3", "h4"}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.stack = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            while self.stack and self.stack[-1] in self.INLINE_ONLY | {"a", "strong", "b", "em"}:
                self.out.append(f"</{self.stack.pop()}>")
        a = "".join(f' {k}="{html.escape(v or "")}"' for k, v in attrs)
        self.out.append(f"<{tag}{a}>")
        if tag not in ("br", "hr"):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        while self.stack:
            t = self.stack.pop()
            self.out.append(f"</{t}>")
            if t == tag:
                break

    def handle_data(self, d):
        self.out.append(d)

    def handle_entityref(self, n):
        self.out.append(f"&{n};")

    def handle_charref(self, n):
        self.out.append(f"&#{n};")

    def result(self):
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        s = "".join(self.out)
        for _ in range(4):
            s = re.sub(r"<(h[234]|p|ul|ol|li|strong|b|em)>([\s\u200b-\u200f]|<br>|&nbsp;)*</\1>", "", s)
        s = re.sub(r"(<br>\s*)+(</(p|h[234]|li)>)", r"\2", s)
        s = re.sub(r"(<(p|h[234]|li)>)\s*(<br>\s*)+", r"\1", s)
        s = re.sub(r"(<hr>\s*)+$|^(\s*<hr>)+", "", s.strip())
        return s.strip()


def clean(fragment):
    c = Clean()
    c.feed(fragment)
    b = Balance()
    b.feed(c.result())
    return b.result()


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


pages = {}
for fn in sorted(os.listdir(RAW)):
    path = "/" + fn[:-5].replace("__", "/")
    if path in REDIRECTS:
        pages[path] = {"redirect": REDIRECTS[path]}
        continue
    s = open(os.path.join(RAW, fn), encoding="utf-8", errors="ignore").read()
    title = html.unescape((re.search(r"<title>([^<]*)", s) or [None, ""])[1]).strip()
    desc = html.unescape((re.search(r'<meta name="description" content="([^"]*)"', s) or [None, ""])[1]).strip()
    bc = re.search(r'(?s)<ul class="breadcrumb[^"]*">(.*?)</ul>', s)
    crumbs, h1 = [], ""
    if bc:
        for href, t in re.findall(r'<a href="([^"]+)">([^<]+)</a>', bc.group(1)):
            crumbs.append({"name": html.unescape(t.strip()), "href": norm_link(href) or "/"})
        a = re.search(r'<li class="active">([^<]+)', bc.group(1))
        h1 = html.unescape(a.group(1).strip()) if a else ""
    seg = s[bc.end():s.find("<!--end main-->", bc.end())] if bc else ""
    seg = re.sub(r"(?s)<(script|style|form|noscript|iframe)[^>]*>.*?</\1>", "", seg)
    seg = re.sub(r"(?s)<!--.*?-->", "", seg)
    seg = re.sub(r'(?s)<div class="[^"]*\bhidden\b[^"]*">.*$', "", seg)  # בלוק "שימושים" מוסתר באתר הישן

    page = {"path": path, "title": title, "description": desc, "h1": h1, "crumbs": crumbs}
    print(path)

    # 1) כרטיסי מוצרים / פרויקטים
    cards = []
    for m in re.finditer(r'(?s)<a class="block" href="([^"]+)">(.*?)</a>', seg):
        im = re.search(r'src="([^"]+)"', m.group(2))
        t = re.search(r"(?s)<h3[^>]*>(.*?)</h3>", m.group(2))
        intro = re.search(r'(?s)class="products_list_intro">(.*?)</div>', m.group(2))
        href = norm_link(m.group(1))
        cards.append({"href": href, "title": text(t.group(1)) if t else "", "intro": text(intro.group(1)) if intro else "",
                      "img": local_img(im.group(1), 700) if im else None})
    for blk in re.split(r'<div class="col-md-6 col-sm-12 col-xs-12 pb-sm homepage_product_col', seg)[1:]:
        bg = re.search(r"background-image: url\(([^)]+)\)", blk)
        lg = re.search(r'homepage_product_logo">\s*<img[^>]+alt="([^"]*)"', blk)
        intro = re.search(r'(?s)homepage_product_intro">(.*?)</div>\s*<div class="mt', blk)
        lk = re.search(r'<a class="btn[^"]*" href="([^"]+)"', blk)
        cards.append({"href": norm_link(lk.group(1)) if lk else None, "title": html.unescape(lg.group(1)) if lg else "",
                      "intro": text(intro.group(1)) if intro else "", "img": local_img(bg.group(1), 900) if bg else None})
    if "homepage_product_col" in seg:
        seg = re.sub(r'(?s)<div class="container-fluid mb-xlg">.*$', "", seg)
    seg_wo_cards = re.sub(r'(?s)<section class="products_index_products_section">.*?</section>', "", seg)
    sec_title = re.search(r'(?s)products_index_products_section.*?<h2 class="homepage_title">(.*?)</h2>', seg)

    # 2) שורות תחום (עמודי פתרונות)
    feats = []
    for sec in re.findall(r'(?s)<div class="row custom_row">(.*?)</section>', seg_wo_cards):
        t = re.search(r'(?s)<h2 class="solutions_list_title"[^>]*>(.*?)</h2>', sec)
        if not t:
            continue
        intro = re.search(r'(?s)class="solutions_list_intro">(.*?)</div>\s*<div class="mt', sec)
        im = re.search(r'src="([^"]+)"', sec)
        lk = re.search(r'<a class="btn[^"]*" href="([^"]+)"', sec)
        feats.append({"title": text(t.group(1)), "html": clean(intro.group(1)) if intro else "",
                      "img": local_img(im.group(1)) if im else None, "href": norm_link(lk.group(1)) if lk else None})
    seg_body = re.sub(r'(?s)<div class="solutions_list_wrapper">.*$', "", seg_wo_cards)

    # 3) גלריה (תמונות שמקושרות לתמונה גדולה)
    gallery = []
    GCAT = {"4": "חקלאות", "5": "גינון", "6": "תעשייה"}
    for m in re.finditer(r'(?s)(?:isotope-item (\d+)">.{0,400}?)?<a[^>]+href="([^"]+\.(?:jpe?g|png|webp))"([^>]*)>(.*?)</a>', seg_body, re.I):
        cat, href, attrs, inner = m.groups()
        cap = re.search(r'title="([^"]+)"', attrs) or re.search(r'alt="([^"]+)"', inner)
        g = local_img(href, 1200)
        if g:
            gallery.append({**g, "caption": html.unescape(cap.group(1)).strip() if cap else "", "cat": GCAT.get(cat or "", "")})
    seg_body = re.sub(r'(?s)<a[^>]+href="[^"]+\.(?:jpe?g|png|webp)"[^>]*>.*?</a>', "", seg_body, flags=re.I)

    # 4) תמונה ראשית + גוף
    hero = None
    m = re.search(r'(?s)<div class="col-md-4[^"]*">\s*<img[^>]+src="([^"]+)"', seg_body)
    if m:
        hero = local_img(m.group(1), 900)
    about = re.search(r'(?s)<div class="about_intro">(.*?)</section>', seg_body)
    bodies = ([about.group(1)] if about else []) + re.findall(r'(?s)<div class="content_body[^"]*">(.*?)</div>\s*(?:<div class="mt-md">|</div>\s*</div>)', seg_body)
    body_src = "".join(bodies) if bodies else re.sub(r"<img[^>]*>", "", seg_body)
    body = clean(re.sub(r"<img[^>]*>", "", body_src))
    # כפתור "חזרה" לא נכנס לגוף
    body = re.sub(r"<p>\s*<a [^>]*>\s*חזרה\s*</a>\s*</p>", "", body)
    pdfs = []
    for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', seg, re.I):
        pdfs.append({"href": local_pdf(urllib.parse.unquote(h.replace(B, ""))), "name": text(t)})
    if pdfs:  # הרשימה מוצגת כרשימת מסמכים, לא בגוף
        for p_ in pdfs:
            body = body.replace(f'<a href="{html.escape(p_["href"])}">', "").replace(p_["name"] + "</a>", p_["name"])
    imgs_in_body = [local_img(x) for x in re.findall(r'<img[^>]+src="([^"]+)"', body_src)]
    if len(gallery) > 20:
        body = ""
    page.update({"hero": hero, "body": body, "cards": cards, "cardsTitle": text(sec_title.group(1)) if sec_title else "",
                 "features": feats, "gallery": gallery, "pdfs": pdfs, "bodyImages": [i for i in imgs_in_body if i]})
    # מפרט טכני בעמוד מוצר: שורות "שם: ערך"
    if path.startswith("/page/"):
        specs, rest = [], []
        for line in re.split(r"<br>|</p><p>|<p>|</p>", body):
            t_ = text(line)
            mm = re.match(r"^([^:]{2,40}):\s*(.+)$", t_)
            if mm and not line.strip().startswith("<h"):
                specs.append({"k": mm.group(1).strip(), "v": mm.group(2).strip()})
            elif t_:
                rest.append(line.strip())
        page["specs"] = specs
    pages[path] = page

for pg in pages.values():
    for c in pg.get("cards", []):
        if not c["title"] and c["href"] in pages:
            c["title"] = pages[c["href"]].get("h1", "")
os.makedirs(os.path.join(ROOT, "src", "data"), exist_ok=True)
json.dump(pages, open(os.path.join(ROOT, "src", "data", "pages.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("✔", len(pages), "pages")
