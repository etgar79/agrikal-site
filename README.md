# אתר אגריקל (agrekal.co.il) — גרסה חדשה

אתר סטטי ב-Astro, עברית RTL, טלפון קודם. עוצב עם סוכן העיצוב של אתגר (מותג `agrikal`, כיוון ג, 09.12.2026).

- **תצוגה:** https://etgar79.github.io/agrikal-site/ (noindex + robots Disallow עד המעבר לדומיין)
- **הרצה מקומית:** `npm install` ואז `npm run dev`
- **פרסום:** כל push ל-main בונה ומפרסם ל-GitHub Pages (`.github/workflows/deploy.yml`)
- **כתובות:** זהות לאתר הישן (`/category/...`, `/page/...`), כדי שגוגל לא יאבד דפים
- **אפיון:** `C:\botuout\_מפה\אפיונים\אגריקל-אתר-חדש.md`

## מעבר לדומיין (רק באישור אתגר)
`SITE_URL=https://www.agrekal.co.il`, `BASE_PATH=/`, `PUBLIC_PREVIEW=false`, robots.txt פתוח + sitemap, ו-DNS.
