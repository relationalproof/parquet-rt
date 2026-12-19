"""Build a second test harness for hosted runners without a Rattle bootstrap.

Rattle attributes and proof clauses are blanked and the CLI exit status adapted. Function
bodies, tests and line numbers stay intact. This does not verify Rattle proofs.
"""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
out = root / ".cache/portable"
out.mkdir(exist_ok=True)
for crate in ("parquet", "cli"):
    for src in (root / crate / "src").glob("*.rt"):
        lines = src.read_text().splitlines()
        for i, line in enumerate(lines):
            if line.startswith(("#![targets(", "#![dialect(", "#[total]", "    ensures ")):
                lines[i] = ""
        if src.name == "main.rt":
            index = lines.index("fn main() -> u8 {")
            lines[index] = "fn entry() -> u8 {"
            lines.append("fn main() -> std::process::ExitCode { entry().into() }")
        (out / (src.stem + ".rs")).write_text("\n".join(lines) + "\n")

flags = ["rustc", "--edition=2024", "-C", "instrument-coverage", "-Dwarnings"]
for args in [
    ["--crate-name", "parquet", "--test", "lib.rs", "-o", "unit"],
    ["--crate-name", "parquet", "--crate-type=rlib", "lib.rs"],
    ["main.rs", "--extern", "parquet=libparquet.rlib", "-o", "pqrt"],
]:
    subprocess.run(flags + args, cwd=out, check=True)
