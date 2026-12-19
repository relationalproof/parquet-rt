"""Build an isolated Rattle source overlay for the allocator comparison."""
from pathlib import Path
import hashlib

root = Path(__file__).resolve().parents[1]
source = (root / "../rattle").resolve()
out = root / ".cache/retained"
target = Path("rattle/library/heap/src/alloc/kept.rt")
# Only change the distribution of the existing 85 cache slots. Preserve the
# original global layout, bounds and all Rattle contracts.
original = (source / target).read_bytes()
if hashlib.sha256(original).hexdigest() != "00e56293192fdec0e8e148c8f1c08cbc23c2c5e6b1c626c80ecfc9b5b466e714":
    raise SystemExit("unexpected Rattle allocator source")
parent = Path()
for part in target.parts:
    (out / parent).mkdir(parents=True, exist_ok=True)
    for child in (source / parent).iterdir():
        if child.name == part or child.name == ".git" or child.name.startswith("bazel-"):
            continue
        dest = out / parent / child.name
        if not dest.is_symlink():
            dest.symlink_to(child)
    parent /= part
patched = original.decode().replace(
    "8..16 => 64,\n        16..32 => 80,\n        32..64 => 82,\n        64..128 => 84,",
    "8..16 => 58,\n        16..32 => 74,\n        32..64 => 78,\n        64..128 => 82,\n        128..256 => 84,")
if patched == original.decode() or (out / target).is_symlink():
    raise SystemExit("could not safely prepare overlay")
(out / target).write_text(patched)
