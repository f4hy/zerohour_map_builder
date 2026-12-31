from pathlib import Path
import random
import pytest
from zhmap import refpack
from zhmap.mapfile import ZHMap

REFS = sorted((Path(__file__).parent.parent / "refs/maps").rglob("*.map"))

@pytest.mark.parametrize("path", REFS, ids=lambda p: p.stem)
def test_reference_map_is_lossless(path):
    raw = refpack.decompress(path.read_bytes())
    out = ZHMap.parse(raw).dump()
    assert out == raw
    assert refpack.decompress(refpack.compress(out)) == raw

def test_refpack_edges():
    r = random.Random(1)
    for n in (0, 1, 3, 4, 5, 113, 5000, 200_000):
        for alphabet in (1, 3, 256):
            d = bytes(r.randrange(alphabet) for _ in range(n))
            assert refpack.decompress(refpack.compress(d)) == d
