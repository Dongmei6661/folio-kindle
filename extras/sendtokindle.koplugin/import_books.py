"""Import newly downloaded personal KFX documents into KOReader's Books folder."""
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote
from posixpath import dirname, join, normpath

PLUGIN = Path(__file__).resolve().parent
DIST = PLUGIN / "dist"
sys.path.extend([str(DIST), str(DIST / "kfxlib" / "calibre-plugin-modules")])


def validate_epub(path):
    from lxml import etree

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with zipfile.ZipFile(path) as book:
        if book.read("mimetype").strip() != b"application/epub+zip" or book.testzip():
            raise ValueError("Incomplete EPUB")
        container = etree.fromstring(book.read("META-INF/container.xml"), parser)
        opf = container.find(".//{*}rootfile").get("full-path")
        root = etree.fromstring(book.read(opf), parser)
        items = {item.get("id"): item.get("href") for item in root.findall("{*}manifest/{*}item")}
        spine = root.findall("{*}spine/{*}itemref")
        if not spine:
            raise ValueError("Empty spine")
        for ref in spine:
            href = unquote(items[ref.get("idref")].split("#")[0])
            if not book.getinfo(normpath(join(dirname(opf), href))).file_size:
                raise ValueError("Missing chapter")


def convert(source, target):
    from kfxlib import YJ_Book

    before = source.stat()
    temp = target.with_suffix(".epub.part")
    try:
        data = YJ_Book(str(source)).convert_to_epub()
        temp.write_bytes(data)
        del data
        validate_epub(temp)
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("Download still changing")
        if not target.exists():
            temp.rename(target)
    finally:
        temp.unlink(missing_ok=True)


def import_books(root, ledger):
    seen = set(ledger.read_text(encoding="ascii").splitlines()) if ledger.is_file() else set()
    added = failed = 0
    books = root / "Books"
    books.mkdir(exist_ok=True)
    for source in (root / "documents" / "Downloads").glob("Items*/*.kfx"):
        match = re.search(r"_([0-9a-fA-F]{32})$", source.stem)
        if not match or match[1].lower() in seen:
            continue
        key = match[1].lower()
        try:
            with source.open("rb") as stream:
                if stream.read(4) != b"CONT":
                    continue
            title = source.stem[:match.start()].strip(" .")[:60] or "Kindle"
            target = books / f"{title} [{key[:12]}].epub"
            if target.exists():
                validate_epub(target)
            else:
                convert(source, target)
                added += 1
            with ledger.open("a", encoding="ascii") as output:
                output.write(key + "\n")
            seen.add(key)
        except Exception as error:
            print("Import failed:", type(error).__name__, file=sys.stderr)
            failed += 1
    return added, failed


if __name__ == "__main__":
    import fcntl

    with open("/tmp/koreader-personal-import.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        counts = import_books(Path("/mnt/us"), PLUGIN / "existing.txt")
        print("RESULT", *counts)
