# split-monster

`split_books.py` is a single-file command-line helper that cracks open PDF or EPUB books and exports each chapter/section into its own file. It is handy when you want to feed long-form content into LLMs or keep your reading notes organized without modifying the source book.

## Features

- Detects target files automatically or accepts explicit filenames.
- Uses table-of-contents bookmarks (level 1) to split PDFs with [PyMuPDF](https://pymupdf.readthedocs.io/).
- Walks the EPUB spine with [ebooklib](https://github.com/aerkalov/ebooklib) and extracts text per section using [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/).
- Writes clean, slugified filenames into `<book>_chapters/` directories and includes helpful console logging.
- Gracefully skips files without usable metadata/dependencies and keeps the originals untouched.

## Requirements

- Python 3.10+
- See [`requirements.txt`](requirements.txt) for pip-installable packages.

Install dependencies into your preferred virtual environment:

```bash
pip install -r requirements.txt
```

## Usage

Place `split_books.py` alongside books you want to split, then run:

```bash
python split_books.py            # process every PDF/EPUB in the directory
python split_books.py book.pdf    # process only book.pdf
python split_books.py a.pdf b.epub
```

Each processed file gets a sibling directory named `<basename>_chapters/` that contains chapter PDFs or section `.txt` exports. Re-running the script overwrites the generated files in those folders without touching the source books.

### CLI Notes

- Missing files or unsupported extensions trigger warnings and are skipped.
- PDFs without level-1 table-of-contents entries are skipped.
- EPUB sections without textual content simply do not produce files.
- The script exits with status code `1` when no valid targets are found.

## Development

This repository intentionally keeps everything in a single script. If you need to modify logic:

1. Edit `split_books.py`.
2. Run `python split_books.py path/to/sample.pdf` to verify behavior.

> Tip: keep `split_books.py` colocated with your books while running it; the generated folders land next to the originals.

## License

Released under the MIT License. See [`LICENSE`](LICENSE) for details.
