"""Verify the exact distributed archive slices before using recorded results."""
from hashlib import file_digest
from pathlib import Path


ROOT = Path(__file__).parent
# See each suite's source guide for the original national archives.
SNAPSHOTS = {
    "continuity": {
        "20260716": "0dcc54d3a1281299a331399279aedb4651307849efafd4a929f641bb2fcbbf82",
        "20261210": "a5ac4a08dab2927205cb94596b8f77d55669c08fb919b3b4e3efa6e6ba5bedba",
    },
    "extension": {
        "20260715": "a4753ce7a099cae16086e948a8969118560dbd1f110d7b32e090ac406da2c9f0",
        "20261209": "e23bbb6ae51981778fc968e82aadf3e5b84059eb1bada066ac5dc45a3ae5d3a4",
    },
    "boarding/confirmation": {
        "20260730": "884182f84e3481f4744fd18e0a89fa5fa91b16b4b1719203241732a6d3cc56e0",
        "20260813": "635fe21385f7703e2ac9922d96ce91c1deb314a7533015f39bedb3c4a6cc8001",
    },
    "boarding": {
        "20260730": "2fc7b06cf57a70f0bc0f70e3074e0869cadfaa0ed90051f3c4ccd58ec75aab18",
        "20260813": "e492708e26f2364d02af8e3c713a91fdd4a26bf596d44cd2bcc9c8044f8e4917",
    },
    "accuracy": {
        "20260724": "dffea508664862c799588be3b3ab788ea33af9fa62a0fc2790f7d5673329a83b",
        "20260807": "24dd74f8314274437e7010cf12ed16e393e0d46dc7da09df430776aff25a6d38",
        "20261210": "f015fa9e0ec68ef0b932f715fca93dca22479195960040e9a829249e995b420e",
    },
    "archive": {
        "20241009": "42e3a6ffeaf3ad1f11e84595a28ec5b5230f89b25dd0e790737a01538eb8f71a",
        "20241017": "1d60d6a4e392fad08bff3c9488a5f72972a806e362d23aaed0bc0332f07c7ad5",
        "20241021": "3bdb434be0dd6f21309bf683971c742361d69cb2f5736ec46ead6463cf79e383",
        "20261203": "9574b61e7d2af48317cf9e7abf838dfcff99d51780e8f9804c2eb396c35f95ce",
        "20261210": "7b9b7d1365d183da6b66b9c8ea7c0138a78b061e6a6fa50a515fee1ef75513c6",
    },
    "first_departures": {
        "20260724": "c02a9f0915d5e2d0f1cb22954d80c0a3c2e3fbb175412d10c6ec8116a997ae18",
        "20260807": "bf0c8501fc5c7c9995c72054f7b50f1a7acf74738128def33a3f0a8222cd62d8",
    },
}


def verify(directory, expected):
    for stamp, digest in expected.items():
        path = directory / f"blekinge-{stamp}.zip"
        if not path.is_file():
            raise ValueError(f"{path.name} is missing. Restore the distributed archive fixture.")
        with path.open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"{path.name} differs from its recorded SHA-256. Check the source before replay.")


def main():
    for suite, expected in SNAPSHOTS.items():
        try:
            verify(ROOT / suite / "fixtures", expected)
        except (OSError, ValueError) as error:
            raise SystemExit(str(error)) from error
        print(f"{suite}: {len(expected)} distributed snapshots verified against SHA-256")


if __name__ == "__main__":
    main()
