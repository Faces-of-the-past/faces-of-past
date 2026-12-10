"""Copy painting images to new names based on an Adlib XML export.

Input images are named ``rkd<priref>_<occ><ext>`` (e.g. ``rkd1599_1.jpg``), where
<priref> is the record's priref and <occ> is the occ attribute of a <media>
field. Each one is copied (never moved) to
``<output>/<media.original_file_name><ext>``, e.g. ``0000146491.jpg``.

A mapping CSV records every old name, new name, and status, so the renaming
can be traced and reversed.

Example:
    python rename_paintings.py subset.xml \
        --input paintings-to-change --output output_paintings_name --dry-run
"""

import argparse
import csv
import hashlib
import logging
import os.path
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from detection.conf import BASE_DATA_DIR

logger = logging.getLogger(__name__)

OLD_NAME_PATTERN = re.compile(r"rkd(?P<priref>[0-9]+)_(?P<occ>[0-9]+)")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".jp2"}
MAPPING_FIELDS = ["source", "priref", "occ", "original_file_name", "target", "status"]


def build_media_index(xml_path):
    """Map (priref, occ) -> media.original_file_name for every media in the XML."""
    index = {}
    for _, record in ET.iterparse(xml_path, events=("end",)):
        if record.tag != "record":
            continue
        priref = record.get("priref", "").strip()
        for media in record.findall("media"):
            name_element = media.find("media.original_file_name")
            if name_element is None or not (name_element.text or "").strip():
                continue
            occ = name_element.get("occ", "").strip()
            key = (priref, occ)
            if key in index:
                logger.warning("duplicate media priref=%s occ=%s in XML, keeping first", *key)
                continue
            index[key] = name_element.text.strip()
        record.clear()  # keep memory flat for large exports
    return index


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_images(input_dir):
    """Yield image files in input_dir and all its subfolders, in a stable order."""
    for path in sorted(Path(input_dir).rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def plan_and_copy(input_dir, output_dir, media_index, keep_structure, dry_run):
    """Copy each matching image to its new name. Returns the mapping rows."""
    rows = []
    for source in find_images(input_dir):
        row = {"source": str(source), "priref": "", "occ": "",
               "original_file_name": "", "target": "", "status": ""}
        match = OLD_NAME_PATTERN.fullmatch(source.stem)
        if match is None:
            row["status"] = "skipped: name not rkd<priref>_<occ>"
            rows.append(row)
            continue

        priref, occ = match["priref"], match["occ"]
        new_stem = media_index.get((priref, occ))
        row.update(priref=priref, occ=occ)
        if new_stem is None:
            row["status"] = "skipped: no media in XML for this priref/occ"
            rows.append(row)
            continue

        relative_dir = source.parent.relative_to(input_dir) if keep_structure else Path()
        target = Path(output_dir) / relative_dir / f"{new_stem}{source.suffix}"
        row.update(original_file_name=new_stem, target=str(target))

        if target.exists():
            same = sha256_of(target) == sha256_of(source)
            row["status"] = "exists (identical)" if same else "conflict: target exists with different content"
        elif dry_run:
            row["status"] = "dry-run"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)  # copy2 keeps the file timestamps
            row["status"] = "copied"

        logger.info("%s -> %s (%s)", source.name, target.name, row["status"])
        rows.append(row)
    return rows


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", type=Path, help="Adlib XML export")
    parser.add_argument("--input", type=Path, default=Path("paintings-to-change"),
                        help="folder searched recursively for rkd<priref>_<occ> images")
    parser.add_argument("--output", type=Path, default=Path("output_paintings_name"),
                        help="folder for the renamed copies")
    parser.add_argument("--keep-structure", action="store_true",
                        help="recreate the input subfolders inside the output folder "
                             "(default: put all copies directly in the output folder)")
    parser.add_argument("--dry-run", action="store_true",
                        help="show what would be copied, copy nothing")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    input_path = os.path.join(BASE_DATA_DIR, 'paintings_to_change')
    input_path = Path(input_path)

    output_path = os.path.join(BASE_DATA_DIR, 'output_paintings_name')
    output_path = Path(output_path)

    if not input_path.is_dir():
        logger.error(f"input folder not found: {input_path}")
        return 2

    media_index = build_media_index(args.xml)
    logger.info("%d media entries in %s", len(media_index), args.xml)

    output_path.mkdir(parents=True, exist_ok=True)
    rows = plan_and_copy(input_path, output_path, media_index,
                         args.keep_structure, args.dry_run)

    file_name = str(args.xml)
    file_name = file_name.split('.')[0]
    file_name = file_name.replace('data/', '')
    file_name = f"rename_mapping-{file_name}.csv"
    mapping_path = os.path.join(output_path, file_name)
    with open(mapping_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MAPPING_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    statuses = [r["status"].split(":")[0] for r in rows]
    summary = {s: statuses.count(s) for s in sorted(set(statuses))}
    logger.info("summary: %s; mapping: %s", summary, mapping_path)
    return 1 if summary.get("conflict") else 0


if __name__ == "__main__":
    sys.exit(main())
