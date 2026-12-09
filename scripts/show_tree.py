"""Print the repo as 'folder/  file file file' (skips data, caches and git)."""
import pathlib
import textwrap

SKIP = {"landing", ".cache", ".git", ".ruff_cache", ".pytest_cache", "__pycache__"}
root = pathlib.Path(".")
print("./  " + "  ".join(sorted(p.name for p in root.iterdir() if p.is_file())))
for d in sorted(p for p in root.rglob("*") if p.is_dir() and not SKIP & set(p.parts)):
    files = sorted(f.name for f in d.iterdir() if f.is_file() and f.suffix != ".pyc")
    if files:
        print(textwrap.fill("  ".join(files), 100, initial_indent=f"{str(d) + '/':<20}", subsequent_indent=" " * 20))
