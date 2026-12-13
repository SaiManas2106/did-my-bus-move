"""Dated source review for the eight open questions after the seven-line retest."""
from pathlib import Path

from validation.integrity import SNAPSHOTS

HERE = Path(__file__).parent
INDEPENDENT = HERE.parent / "independent"
ORIGINALS = {
    "20261111": "77b66447c8662efadd87f3b25fa6874b0dd332017556be061df0dad75e7f9a7e",
    "20261125": "1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6",
    "20261203": "522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7",
    "20261204": "8db03ec132d79cc3f6bf1ee9dad395cc2dedfdf144cc09c0ef2e032092c3b5e8",
    "20261206": "1eb22be876bab90fa00861b902b10610427ebc5305b81d60bbb6b8e4ce9e27d4",
    "20261209": "0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821",
    "20261210": "ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d",
}
REUSED = {"20261203", "20261210"}
SAMPLES = {**SNAPSHOTS["conflicts"], **{s: SNAPSHOTS["independent"][s] for s in REUSED}}
REGIONAL_SHA = "a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341"
REGIONAL_URL = ("https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/"
                "mdb-3245-202612100118.zip")


def directory(stamp):
    return (INDEPENDENT if stamp in REUSED else HERE) / "fixtures"
