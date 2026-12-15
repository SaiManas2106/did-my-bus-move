"""Verify the exact distributed archive slices before using recorded results."""
from hashlib import file_digest
from pathlib import Path


ROOT = Path(__file__).parent
# See each suite's source guide for the original national archives.
SNAPSHOTS = {
    "departures": {
        "20261212": "7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380",
        "20261214": "7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588",
    },
    "scale": {
        "20261206": "3bc9bf5a83616e561fd9889eb67fb337fd60fb1f7e7a50a68cba763ba3dac8f6",
        "20261209": "3211b8ec43041b3df397a44c22500cd7b17f5c39a3d100d49410a5dd3be17141",
    },
    "remaining": {
        "20261212": "f8449cac99174ab4906a9eedf7440d2745eb57e8db5c8c4d749b5ad07fa05000",
    },
    "holiday26": {
        "20261203": "df9239f5113af9dd3d58c4361e9eeaa7f0f3fdab81dc7e02a91a10c584c1dc48",
        "20261210": "dafc89ea21f7957f6304a73f5b2905ad4e591ccdef041455b60143a64aca5295",
    },
    "holdout26": {
        "20261125": "d57709d186645186a13c56ab7b9790bb77b640562bfbf2f81edfacae678d4e54",
        "20261209": "c0fcfc42aa3e9bdf83ad45d76a57f7f406da744521b28fc994a4344291c24a8c",
    },
    "conflicts": {
        "20261111": "b6e3c623934df87c3d30e74f2ba89cecfd824481a6ad39878f3e13cadbadd200",
        "20261125": "66c9d48b941be93239bba5512d7e187a807d719e29cd73096509dc6672f4e22b",
        "20261204": "aa1e0017f7c165f5a0771680f5d37b987d0c6bbb39dc1eb3432b098362a88c57",
        "20261206": "886538530973a45b3e37816e1593a721706777c471001aede054b54088c32277",
        "20261209": "213b82f45df2bbae7500b7e6565bb1a8732b352bcda47d8f944963ce2680c32a",
    },
    "independent": {
        "20261119": "a610d61a9ad5865f6bf01ec7f3c967fa8303682bf1624ad28d49c2a5b5ed8cda",
        "20261203": "dd05362cdccdca12aac281ba9dd4fa26b68a194114e916f5e985df64e4abfadf",
        "20261210": "e4e7e2e36b14d30040808ef6113786d0c064335c1e478922b3eaa695cb8dc9f3",
    },
    "discrepancies": {
        "20260716": "009dbbea803ea83f8f62935f0999255ebfe8061cf990a828458520375341ad93",
        "20260724": "d175cd5821f749d908aaf015285515977c0aacd20ff76529ddabca98bbcc40d7",
        "20260730": "cb7bf60c513baef2f773caebba0ffeccc351c34118cf822e14291799c4294f04",
        "20261112": "65f6546c2759277678e47191316fbd9f26b74c9bb5f75b1d49dfa12e0e90bdfd",
        "20261119": "10ca716b522a9103dde50abc32d6544dfaec580355c1b3c7ecd5c3462d20c77f",
        "20261125": "9d65d7b7b2424ccf768b01e78d68fbb408a266d41bbb659d77124c216c81b93a",
        "20261203": "cd1a686c1f1aeedbebe89f9c7d377a1013317a31a74b46d5dda921601e59a885",
    },
    "fresh": {
        "20260730": "eaf5e4f801009b8323a0a493e6c721d59f858c6880f673b0dc3a56bb044808c1",
        "20261119": "ed8c5aaa95fb728780a974b994e7e8229f49bfb8462200f5e3de8029e82b84f2",
        "20261203": "f38bb5697f1ed9a53a3497209d8343d8d34f12ea4ca6956238ffe3b3ce89d6d2",
    },
    "north": {
        "20260730": "538544a0a8beb1d45584177ce6d409efe16c035cde479a72f3662fe006521305",
        "20261119": "731fc14604b653d4cb9fbe8835e04eecd7f03b48a2e2e4ba83edf5007dc630cb",
        "20261203": "6fa64952fcd0c81d1753ae66b34ba601d1f9e2c35791c7e1ab9be6e19aef6837",
    },
    "west": {
        "20260714": "7ae225ae3e0dc7718ea53f287ce7b26aaef089786a4c52bd16a04e610699d5f7",
        "20260715": "143c5d2573274974fee147e022c6d68fdcb024fbc3c6f91d74ad20a6575ccc07",
        "20260716": "a0f6bcf3d6732d29e0c8491a5dc081d0cfd1fbe0b8b8e822a014a0818272edaf",
        "20261109": "d3250c84785609d79fdb0c607729679e1d6fb0a5a5665b8abfe3ff6e9bec6275",
        "20261117": "62b85b1a6efaf61d268792cd48e55c54ef4d3c25c3f332e230cbeaca2dadcf1f"
    },
    "sunday": {
        "20260710": "c0ad1f21dc84528db7d3c347cee639a57542f4c553e1d55528e4e11034266888",
        "20261110": "3980c0992771b2ae5829a7b98781350040bae39ff8bff77503fceaa0fa15a8c5",
        "20261118": "a562362ec3e57467156228a2c4139448ba43363a432181149d63def4e1cb669a",
    },
    "releases": {
        "20261203": "b409baff7f3a641d3bbbb6e1f5771dd8d2178176f2d3a3941635a04be898b913",
        "20261204": "64a4822466a72f61bc448f7df6014a3392cd7703463c5ac1dce58a2226a24db9",
        "20261206": "f8d859e791452cb710bc9027a9026a932e2a7f6134e98060c5b8382b069d1f90",
        "20261207": "e048408102b1022bcea05fbf4fdf864dea25c810ffe45505e37bba131bfb97d6",
        "20261208": "772369f2d641b66145310e733b6e3f5a16af2c95a578f5af50a1957a128f98d4",
        "20261209": "dab73d35134ff223bb32131c3ec93649f4ebdd35c7279d9edb43c5b266ce53f0",
        "20261210": "ad7f8aba40d5bc16ae38b2f28e8c43747c7a3f3861eb04a7fb65068d53a54e52",
    },
    "ronneby": {
        "20260708": "189fc2f452c44c520252471fdba48b10bfe2be3eb951104c7445ea9f87b5b194",
        "20260709": "dfebc31d9be3ed4373c4bc9a685c6bf480787071657f1d34cb71ca8251b82fdf",
        "20261111": "f1a9b7d4f2031f4d8105b11592125082a57e33e40532f689c2ab032c3373a9f5",
        "20261112": "f54c56fcf9ee4276d21a494ce541ce69ce4427e49e75a69273d792e62e26dab6",
        "20261119": "eb24a09d6faf251cb5be44db31f8fd5f1ef0d54989e439b8f453438f85ad5365",
        "20261125": "c24e6da8bac40e8e0726cf886ae626816a5080921f4081c97e2edc817e488672",
    },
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
