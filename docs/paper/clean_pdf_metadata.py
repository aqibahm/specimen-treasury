"""Remove the Creator and Producer fields from a PDF, keeping Title, Author and Subject.

xdvipdfmx always writes its own Producer, so this runs after compiling:
    python3 clean_pdf_metadata.py file.pdf [more.pdf ...]
Requires: pip install pikepdf
"""
import sys

import pikepdf

for path in sys.argv[1:]:
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        for key in ("/Creator", "/Producer"):
            if key in pdf.docinfo:
                del pdf.docinfo[key]
        if "/Metadata" in pdf.Root:          # no XMP packet should remain to contradict docinfo
            del pdf.Root["/Metadata"]
        pdf.save(path, fix_metadata_version=False)
    print("cleaned", path)
