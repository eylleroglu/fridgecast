# Marka siteleri – robots.txt özeti

Kontrol tarihi: 10.12.2026. Her siteye tek istek atıldı.

| Site | robots.txt | Ürün sayfaları | Yasak yollar (özet) | Karar |
| --- | --- | --- | --- | --- |
| arcelik.com.tr | **403 Access Denied** (bot koruması) | Okunamadı | – | **Elle toplanacak.** Script kullanılmaz. |
| beko.com.tr | **403 Access Denied** (bot koruması) | Okunamadı | – | **Elle toplanacak.** Script kullanılmaz. |
| vestel.com.tr | 200 | İzinli | `/cart/`, `/checkout/`, `/search?`, `/api/`, `ReturnUrl`, `commentId` | Yavaş script olabilir (sitemap var) |
| bosch-home.com.tr | 200 | İzinli | `/*/search/`, `/*/comparison/`, `ajax`, `graphql`, `checkout`, kılavuz/PDF yolları | Yavaş script olabilir (sitemap var) |
| samsung.com/tr | 200 | İzinli | `/*/search/`, `/*/multistore/*`, `/*/system/*`, `/*/c/p/`, `bvstate` | Yavaş script olabilir |
| lg.com/tr | 200 | İzinli (`Allow: /`) | arama (`/*/search*`, `/*/srch*`), `*.ajax`, `?category=`, `?code=` vb. parametreler, `mylg`, `wtb` | Yavaş script olabilir |

## Kurallar (CLAUDE.md'den)

- En fazla 3 saniyede 1 istek.
- Arama, sepet, API ve giriş gerektiren sayfalara girilmez.
- Site engellerse (403, captcha) zorlanmaz, elle toplanır.
- Akakçe kullanılmaz; Hepsiburada ve Trendyol'dan otomatik veri çekilmez.
