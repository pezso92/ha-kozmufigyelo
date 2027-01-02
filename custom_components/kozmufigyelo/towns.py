"""Towns served by DPMV.

Source: https://dpmv.hu/tarsasagunkrol/szolgterulet, read on 2027-01-02.
"""

from .parser import Notice, matches, normalize

DPMV_TOWNS = (
    "Áporka",
    "Délegyháza",
    "Dunavarsány",
    "Ecser",
    "Felsőpakony",
    "Gyál",
    "Inárcs",
    "Kerepes",
    "Kiskunlacháza",
    "Kistarcsa",
    "Maglód",
    "Majosháza",
    "Ócsa",
    "Pécel",
    "Péteri",
    "Szigethalom",
    "Szigetszentmárton",
    "Taksony",
    "Üllő",
    "Vecsés",
)
_BY_NAME = {normalize(town): town for town in DPMV_TOWNS}


def official_name(town: str) -> str | None:
    """Return the official spelling, or None for a town outside the published area."""
    return _BY_NAME.get(normalize(town))


def names_no_town(notice: Notice, configured_town: str) -> bool:
    """Tell whether a notice names neither a served town nor the configured one."""
    return not any(matches(notice, town) for town in {*DPMV_TOWNS, configured_town})
