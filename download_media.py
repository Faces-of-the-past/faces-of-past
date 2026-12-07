"""Download the first media file of each record in an Adlib XML export.

Each file is saved as ``<media.original_file_name><ext>`` in the output folder.
A manifest CSV records what was downloaded, from where, its licence and a
SHA-256 checksum, so the dataset can be reproduced and audited.

The XML contains file names but no download URLs, so the URL pattern must be
supplied with ``--url-template``. The default is RKD's IIIF Image API,
which is keyed on the media record number (original_file_name_lref).
Placeholders:
    {original_file_name_lref}  e.g. 10352848
    {original_file_name}  e.g. 0000146491
    {reference_number}    e.g. 0000146491.jp2
    {priref}              e.g. 5

Example:
    python download_media.py subset.xml --dry-run
"""

import argparse
import csv
import hashlib
import logging
import mimetypes
import os.path
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlparse

from detection.conf import MANIFESTS_DIR

logger = logging.getLogger(__name__)

DEFAULT_URL_TEMPLATE = (
    "https://media.rkd.nl/iiif/{original_file_name_lref}/full/max/0/default.jpg"
)
USER_AGENT = "face-detection-research/0.1 (contact: set-your-email@example.org)"
MANIFEST_FIELDS = [
    "priref", "original_file_name", "original_file_name_lref", "reference_number", "access", "licence",
    "url", "file", "status", "sha256",
]


@dataclass(frozen=True)
class MediaItem:
    priref: str
    original_file_name: str
    original_file_name_lref: str
    reference_number: str
    access: str  # afbeelding_tonen_leveren, e.g. NOLIM or SUBONLY
    licence: str  # e.g. undetermined, copyright, pub-dom


def _neutral_value(element):
    """Return the language-neutral <value>, or '' if absent."""
    if element is None:
        return ""
    value = element.find("value[@lang='neutral']")
    return (value.text or "").strip() if value is not None else ""


def first_media_per_record(xml_path):
    """Yield one MediaItem per record: its first <media> with a file name."""
    for _, record in ET.iterparse(xml_path, events=("end",)):
        if record.tag != "record":
            continue
        priref = record.get("priref", "")
        for media in record.findall("media"):
            name = (media.findtext("media.original_file_name") or "").strip()
            if not name:
                continue
            yield MediaItem(
                priref=priref,
                original_file_name=name,
                original_file_name_lref=(
                        media.findtext("media.original_file_name_lref") or "").strip(),
                reference_number=(media.findtext("media.reference_number") or "").strip(),
                access=_neutral_value(media.find("afbeelding_tonen_leveren")),
                licence=_neutral_value(media.find("licence")),
            )
            break
        else:
            logger.warning("record %s has no media file name, skipped", priref)
        record.clear()  # keep memory flat for large exports


def build_url(template, item):
    return template.format(
        original_file_name=quote(item.original_file_name),
        original_file_name_lref=quote(item.original_file_name_lref),
        reference_number=quote(item.reference_number),
        priref=quote(item.priref),
    )


def extension_for(url, content_type):
    """Pick a file extension from the response type, else from the URL."""
    if content_type:
        ext = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if ext:
            return ".jpg" if ext == ".jpe" else ext
    return Path(urlparse(url).path).suffix or ".bin"


def download(url, out_dir, stem, timeout):
    """Download url to out_dir/stem<ext>. Returns (path, sha256)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        ext = extension_for(url, response.headers.get("Content-Type"))
        target = out_dir / f"{stem}{ext}"
        tmp = target.with_suffix(target.suffix + ".part")
        digest = hashlib.sha256()
        with open(tmp, "wb") as fh:
            for chunk in iter(lambda: response.read(1 << 16), b""):
                fh.write(chunk)
                digest.update(chunk)
    tmp.replace(target)  # only complete files get the final name
    return target, digest.hexdigest()


def existing_file(out_dir, stem):
    matches = [p for p in out_dir.glob(f"{stem}.*") if p.suffix != ".part"]
    return matches[0] if matches else None


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", type=Path, help="Adlib XML export")
    parser.add_argument("--url-template", default=DEFAULT_URL_TEMPLATE,
                        help="download URL with placeholders "
                             "(default: RKD IIIF, full size JPEG)")
    parser.add_argument("--out", type=Path, default=Path("data/paintings"),
                        help="output folder (default: data/paintings)")
    parser.add_argument("--access", nargs="+", default=["NOLIM", "SUBONLY"],
                        help="allowed access levels (default: NOLIM and SUBONLY; "
                             "SUBONLY needs an RKD subscription)")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="seconds between requests (default: 1.0)")
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--dry-run", action="store_true",
                        help="list what would be downloaded, download nothing")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args.out.mkdir(parents=True, exist_ok=True)
    file_name = str(args.xml)
    file_name = file_name.split('/')[1]
    file_name = file_name.replace('.xml', '')
    manifest_path = os.path.join(MANIFESTS_DIR, 'download_files_manifest_' + f'{file_name}' + '.csv')

    rows = []
    for item in first_media_per_record(args.xml):
        url = build_url(args.url_template, item)
        row = {**item.__dict__, "url": url, "file": "", "status": "", "sha256": ""}

        if item.access not in args.access:
            row["status"] = f"skipped: access {item.access or 'unknown'}"
        elif args.dry_run:
            row["status"] = "dry-run"
        elif (path := existing_file(args.out, item.original_file_name)):
            row.update(file=path.name, status="exists", sha256=sha256_of(path))
        else:
            try:
                path, sha = download(url, args.out, item.original_file_name, args.timeout)
                row.update(file=path.name, status="downloaded", sha256=sha)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                row["status"] = f"error: {exc}"
            time.sleep(args.delay)

        logger.info("%s %s -> %s", item.priref, item.original_file_name, row["status"])
        rows.append(row)

    with open(manifest_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    failed = sum(r["status"].startswith("error") for r in rows)
    logger.info("%d records, %d failed; manifest: %s", len(rows), failed, manifest_path)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
