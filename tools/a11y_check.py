# -*- coding: utf-8 -*-
"""בדיקת נגישות ופרטיות לכל עמודי האתר.

הרצה (שרת תצוגה פועל): python -X utf8 tools/a11y_check.py http://localhost:4329/agrikal-site
- axe-core (WCAG 2.0/2.1 A+AA) בטלפון ובמחשב, בהיר וכהה
- גלילה הצידה בטלפון ובהגדלה 200% (רוחב 640)
- בקשות לשרתים חיצוניים (פרטיות: אסור שעמוד ישלח מידע לצד שלישי בטעינה)
- מקלדת: קישור הדילוג הוא הרכיב הראשון בפוקוס
"""
import json, os, sys, urllib.parse
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AXE = open(os.path.join(ROOT, "node_modules", "axe-core", "axe.min.js"), encoding="utf-8").read()
DIST = os.path.join(ROOT, "dist")
pages = []
for dp, dn, fn in os.walk(DIST):
    if "index.html" in fn:
        rel = os.path.relpath(dp, DIST).replace(os.sep, "/")
        rel = "" if rel == "." else rel
        s = open(os.path.join(dp, "index.html"), encoding="utf-8").read()
        if 'http-equiv="refresh"' in s:
            continue
        pages.append("/" + rel + ("/" if rel else ""))
pages.sort()
host = urllib.parse.urlparse(BASE).netloc
viol, external, hscroll, skipfail = {}, set(), [], []
with sync_playwright() as p:
    br = p.chromium.launch()
    for vp, scheme in [((390, 844), "light"), ((390, 844), "dark"), ((1366, 900), "light"), ((1366, 900), "dark"), ((640, 900), "light")]:
        ctx = br.new_context(viewport={"width": vp[0], "height": vp[1]}, color_scheme=scheme, locale="he-IL")
        pg = ctx.new_page()
        pg.on("request", lambda r: external.add(urllib.parse.urlparse(r.url).netloc) if urllib.parse.urlparse(r.url).netloc not in (host, "") else None)
        for path in pages:
            url = BASE + urllib.parse.quote(path)
            pg.goto(url, wait_until="networkidle")
            sw = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            if sw > 1:
                hscroll.append(f"{path} {vp[0]} +{sw}px")
            if vp[0] == 640:
                continue
            pg.add_script_tag(content=AXE)
            res = pg.evaluate("""async () => (await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}})).violations
              .map(v => ({id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0,3).map(n => n.target.join(' ') + ' :: ' + (n.failureSummary||'').split('\\n')[1])}))""")
            for v in res:
                key = (v["id"], v["impact"], v["help"])
                viol.setdefault(key, []).append((f"{path} [{vp[0]} {scheme}]", v["nodes"]))
            if vp[0] == 1366 and scheme == "light":
                pg.keyboard.press("Tab")
                if pg.evaluate("document.activeElement && document.activeElement.className") != "skip":
                    skipfail.append(path)
        ctx.close()
    br.close()

print(f"עמודים: {len(pages)}")
print("גלילה הצידה:", hscroll or "אין ✔")
print("בקשות חיצוניות בטעינה:", sorted(external) or "אין ✔")
print("קישור דילוג לא ראשון:", skipfail or "תקין ✔")
print(f"הפרות axe: {len(viol)} סוגים")
for (i, imp, h), occ in sorted(viol.items(), key=lambda x: -len(x[1])):
    print(f"\n✖ {i} ({imp}) {h} — {len(occ)} מופעים")
    for where, nodes in occ[:3]:
        print("   ", where)
        for n in nodes:
            print("       ", n[:230])
