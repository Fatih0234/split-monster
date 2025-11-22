"""split_books.py

Automatically split PDF and EPUB books into per-chapter (or per-section) files.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import List, Optional, Sequence

try:  # PyMuPDF for PDF handling
    import fitz  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    fitz = None  # type: ignore

try:  # ebooklib + BeautifulSoup for EPUB handling
    from ebooklib import ITEM_DOCUMENT, epub
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - optional dependency
    ITEM_DOCUMENT = None  # type: ignore
    epub = None  # type: ignore
    BeautifulSoup = None  # type: ignore

SUPPORTED_EXTENSIONS = {".pdf", ".epub"}
FILENAME_SAFE_PATTERN = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
def slugify(text: str, *, fallback: str = "chapter") -> str:
    """Convert arbitrary text to a lowercase, underscore-delimited slug."""

    text = text.lower()
    text = FILENAME_SAFE_PATTERN.sub("_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    slug = text[:50]
    return slug or fallback


def ensure_outdir_for(file_path: Path) -> Path:
    """Create or reuse the `<basename>_chapters` directory next to the file."""

    outdir = file_path.with_name(f"{file_path.stem}_chapters")
    outdir.mkdir(exist_ok=True)
    return outdir


def gather_target_files(requested: Sequence[str]) -> List[Path]:
    """Return the list of files to process based on CLI arguments."""

    cwd = Path.cwd()
    targets: List[Path] = []

    if requested:
        for raw in requested:
            path = Path(raw).expanduser()
            if not path.exists():
                print(f"[WARNING] '{raw}' does not exist. Skipping.")
                continue
            if path.is_dir():
                print(f"[WARNING] '{raw}' is a directory. Skipping.")
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                print(
                    f"[WARNING] '{raw}' is not a supported file type (.pdf/.epub). Skipping."
                )
                continue
            targets.append(path)
    else:
        for path in sorted(cwd.iterdir()):
            if path.suffix.lower() in SUPPORTED_EXTENSIONS and path.is_file():
                targets.append(path)

    return targets


def normalize_text(text: str) -> str:
    """Collapse excessive whitespace in extracted EPUB text."""

    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned.strip()


# ---------------------------------------------------------------------------
# PDF processing
# ---------------------------------------------------------------------------
def process_pdf(pdf_path: Path) -> None:
    """Split a PDF into chapter PDFs using its table of contents."""

    if fitz is None:
        print("PyMuPDF (pymupdf) is not installed. Cannot process PDF files.")
        return

    print(f"[PDF] Processing '{pdf_path.name}'")
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:  # pragma: no cover - safety net
        print(f"[ERROR] Failed to open '{pdf_path}': {exc}")
        return

    try:
        toc = doc.get_toc(simple=True) or []
    except Exception as exc:  # pragma: no cover - safety net
        print(f"[ERROR] Could not read TOC from '{pdf_path}': {exc}")
        doc.close()
        return

    level_one = [entry for entry in toc if entry and entry[0] == 1]
    if not level_one:
        print(f"No usable TOC found in '{pdf_path.name}'. Skipping automatic splitting.")
        doc.close()
        return

    outdir = ensure_outdir_for(pdf_path)
    total_pages = doc.page_count
    for index, entry in enumerate(level_one, start=1):
        title = entry[1] or f"Chapter {index}"
        start_page = max(entry[2] - 1, 0)
        if index < len(level_one):
            next_entry = level_one[index]
            end_page = max(min(next_entry[2] - 2, total_pages - 1), start_page)
        else:
            end_page = total_pages - 1

        slug = slugify(title, fallback=f"chapter_{index}")
        output_name = f"{index:02d}_{slug}.pdf"
        output_path = outdir / output_name

        try:
            new_doc = fitz.open()
            new_doc.insert_pdf(doc, from_page=start_page, to_page=end_page)
            new_doc.save(output_path)
            new_doc.close()
            print(
                f"  - Saved {output_name} (pages {start_page + 1}-{end_page + 1})"
            )
        except Exception as exc:  # pragma: no cover - safety net
            print(f"[ERROR] Could not save '{output_path.name}': {exc}")

    doc.close()


# ---------------------------------------------------------------------------
# EPUB processing
# ---------------------------------------------------------------------------
def process_epub(epub_path: Path) -> None:
    """Split an EPUB into text files for each spine document."""

    if epub is None or BeautifulSoup is None or ITEM_DOCUMENT is None:
        print(
            "ebooklib and/or beautifulsoup4 are not installed. Cannot process EPUB files."
        )
        return

    print(f"[EPUB] Processing '{epub_path.name}'")
    try:
        book = epub.read_epub(str(epub_path))
    except Exception as exc:  # pragma: no cover - safety net
        print(f"[ERROR] Failed to open '{epub_path}': {exc}")
        return

    outdir = ensure_outdir_for(epub_path)
    spine = getattr(book, "spine", [])
    if not spine:
        print(f"No spine entries found in '{epub_path.name}'. Skipping.")
        return

    section_count = 0
    for _, item_id in spine:
        item = book.get_item_with_id(item_id)
        if item is None or item.get_type() != ITEM_DOCUMENT:
            continue

        section_count += 1
        raw_html = item.get_content()
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()

        heading_text: Optional[str] = None
        for heading_tag in ("h1", "h2", "h3"):
            node = soup.find(heading_tag)
            if node and node.get_text(strip=True):
                heading_text = node.get_text(strip=True)
                break
        title = heading_text or f"section_{section_count}"
        slug = slugify(title, fallback=f"section_{section_count}")

        text_content = normalize_text(soup.get_text(separator="\n"))
        output_name = f"{section_count:02d}_{slug}.txt"
        output_path = outdir / output_name

        try:
            with output_path.open("w", encoding="utf-8") as fh:
                fh.write(f"# {title}\n\n")
                fh.write(text_content)
            print(f"  - Saved {output_name}")
        except Exception as exc:  # pragma: no cover - safety net
            print(f"[ERROR] Could not write '{output_path.name}': {exc}")

    if section_count == 0:
        print(f"No document sections found in '{epub_path.name}'.")


# ---------------------------------------------------------------------------
# Main CLI logic
# ---------------------------------------------------------------------------
def process_file(file_path: Path) -> None:
    """Dispatch processing based on file extension."""

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        process_pdf(file_path)
    elif suffix == ".epub":
        process_epub(file_path)
    else:
        print(f"Unsupported file type: {file_path}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Split PDF/EPUB books into chapters")
    parser.add_argument(
        "files",
        nargs="*",
        help="Specific PDF/EPUB files to process. If omitted, process all in cwd.",
    )
    args = parser.parse_args(argv)

    target_files = gather_target_files(args.files)
    if not target_files:
        print("No valid PDF or EPUB files found to process.")
        return 1

    for file_path in target_files:
        process_file(file_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# ---------------------------------------------------------------------------
# How to install & how to run
# ---------------------------------------------------------------------------
# 1. Install dependencies (only what you need):
#    pip install pymupdf ebooklib beautifulsoup4
#
# 2. Example usage:
#    python split_books.py
#    python split_books.py "My Book.pdf"
#    python split_books.py book1.pdf book2.epub
