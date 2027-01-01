"""Listing pages for tests: the observed DPMV structure, real titles and shortened excerpts."""

ROWS = [
    ("Tájékoztatás - Délegyháza ivóvíz", "2026-12-09 11:00", "Tisztelt délegyházi Felhasználók!"),
    ("Tájékoztatás - Dunavarsány munkálatok", "2026-11-29 17:00", "A dunavarsányi Felhasználókat"),
    ("Tájékoztatás - Decemberi nyitvatartás", "2026-11-23 11:00", "LETÖLTHETŐ PDF"),
    ("Értesítő - Pécel", "2026-11-11 15:06", "Tájékoztatjuk a Tisztelt Felhasználókat..."),
    ("Ivóvízhálózat tisztítás Pécelen", "2026-10-29 07:00", "Általános tájékoztató"),
    ("Értesítő - Pécel", "2026-10-28 18:45", "Tisztelt Pécel Város Lakossága!"),
    ("Értesítő - Kistarcsa", "2026-10-12 12:40", "Tisztelt Kistarcsa Város Lakossága!"),
    ("Felhívás - Vízkorlátozás", "2026-08-04 12:00", ""),
]
FOOTER = '<footer><div class="box"><p>Kapcsolat</p><p>2360 Gyál, Kőrösi út 190.</p></div></footer>'


def box(title, published, excerpt, slug="test"):
    """Build one news box."""
    url = f"https://dpmv.hu/hirek/{slug}"
    return (
        '<div class="col-sm-6"><div class="box"><div class="name-date">'
        f'<a href="{url}" class="title" title="{title}">{title}</a><small>{published}</small></div>'
        f'<p>{excerpt}</p><a href="{url}">Tovább olvasom</a></div></div>'
    )


def page(rows=ROWS, extra=""):
    """Build a listing page with optional extra markup before the news."""
    boxes = "".join(box(*row, slug=f"hir-{number}") for number, row in enumerate(rows))
    return f"<html><body><main>{extra}{boxes}</main>{FOOTER}</body></html>"
