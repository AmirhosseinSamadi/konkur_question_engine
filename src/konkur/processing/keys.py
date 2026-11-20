"""Conservative answer observations from a user-designated key PDF or page range."""

import re
from collections import defaultdict

import pymupdf

from konkur.review.source import digest

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
ROW = re.compile(r"^\s*(\d{1,3})\s*[:：|\t]\s*([1-4](?:\s*[,،/+–]\s*[1-4])*)\s*$")


def observe_key(path, pages):
    entries = defaultdict(list)
    unreadable = []
    unreadable_rows = []
    checksum = digest(path)
    with pymupdf.open(path) as doc:
        for number in pages:
            recognized = 0
            page = doc[number - 1]
            for block in page.get_text(
                "blocks", flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES
            ):
                for line in block[4].splitlines():
                    normal = line.translate(DIGITS)
                    match = ROW.fullmatch(normal)
                    if not match:
                        looks_numbered = re.match(r"^\s*([0-9]{1,3})\s*[:：|\t]", normal)
                        if looks_numbered:
                            unreadable_rows.append(
                                {
                                    "number": int(looks_numbered[1]),
                                    "page": number,
                                    "bbox_points": list(block[:4]),
                                    "literal": line,
                                }
                            )
                        continue
                    question = int(match[1])
                    answers = [int(ch) for ch in match[2] if ch in "1234"]
                    if question <= 0 or len(answers) != len(set(answers)):
                        unreadable_rows.append(
                            {
                                "number": question,
                                "page": number,
                                "bbox_points": list(block[:4]),
                                "literal": line,
                            }
                        )
                        continue
                    entries[question].append(
                        {
                            "page": number,
                            "bbox_points": list(block[:4]),
                            "literal": line,
                            "answer": sorted(answers),
                            "verified": False,
                        }
                    )
                    recognized += 1
            if not recognized:
                unreadable.append(number)
    return {
        "sha256": checksum,
        "pages": pages,
        "verified": False,
        "entries": {str(number): rows for number, rows in sorted(entries.items())},
        "duplicate_numbers": [n for n, rows in entries.items() if len(rows) > 1],
        "conflicting_numbers": [
            n for n, rows in entries.items() if len({tuple(row["answer"]) for row in rows}) > 1
        ],
        "unparsed_pages": unreadable,
        "unreadable_rows": unreadable_rows,
        "method": "explicit_number_colon_option_text_rows",
    }
