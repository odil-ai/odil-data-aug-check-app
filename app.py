#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Flask app to check pairings between source images and IIIF canvases.

Each JSON file in ``manuscript_folios/`` describes one manuscript: a list of folios
(source images served by the École des chartes IIIF server) together with the IIIF
canvases that were automatically reconciled with them. The app shows each source image
next to its candidate canvases and lets the user mark every pair as ``valid`` or
``not_valid``.

The data written by the app is kept in the ``storage/`` directory, created at start-up
if needed (see :func:`prepare_storage`).

Verdicts are appended to ``verifications.tsv`` with the columns ``manuscript``,
``source``, ``target``, ``score`` (matching score from the JSON files, empty if unknown),
``verification``, ``timestamp`` and ``manual`` (``true`` when the target is a candidate
added by hand). The file keeps the whole history in chronological order: the last row of
a pair gives its current verdict, ``removed`` meaning that a candidate added by hand was
removed (the pair then has no verdict).

A folio can get a comment, signed with the initials of its author and saved as
``recette@<initials>=<text>`` (the convention of the review) in ``bookmarks.tsv``, with
the columns ``manuscript``, ``source``, ``folio``, ``note`` and ``timestamp`` (one per
folio, the most recent last; the file kept the name of the former bookmarks).

Each source or candidate image can be annotated with its kind of view: ``plain`` (whole
folio), ``detail``, ``double_page`` or, for a candidate only, ``detail_zoom`` (a detail
of a source detail); one at most, ``folio``, the former name of ``plain``, being
converted when read. Annotations are stored in ``annotations.tsv`` with the columns
``image_iiif`` (IIIF image identifier) and ``annotation``, the most recent last; the
home page follows them up and ``report_annotations.py`` counts them.

When a folio has no right candidate, or when a better view exists, a page found by hand
in a IIIF manifest (leafed through in Mirador) can be added to it as a candidate, with
its kind of view: the pair is then saved as ``valid``. Such candidates are stored in
``manual_candidates.tsv`` with the columns ``manuscript``, ``source``, ``canvas``,
``manifest``, ``label``, ``image_iiif``, ``width``, ``height`` and ``timestamp``, and are
shown as the others. A folio for which no view was found can be declared so: it is then
listed in ``not_found.tsv`` (columns ``manuscript``, ``source``, ``folio``,
``timestamp``), and the image of the base Images will be kept.

For the candidates found by comparing the images, the box of the matching
(``matchResult.bbox``) shows where the source image lies in the candidate, and tells
whether the candidate frames it the same way, shows more, or only a part of it (see
:func:`source_position`).

A folio is done for the review once every candidate has a verdict, its source image and
its valid candidates have a kind of view, and it has a valid candidate or was declared
without any view found (see :func:`folio_status`). The home page counts the folios done
and leads to the next folio left to do, among the digital libraries chosen.

The names of the manuscripts (institution, shelfmark, title) come from
``metadata/manuscripts.csv``, and the TIMEL labels of the images of the base from
``gt_labels/GT_gahom_dataset.json`` (see :func:`load_labels`): the folio page shows them,
the home page can keep only the indexed manuscripts, and the ``/dataset`` page previews the
training dataset obtained from the validated views (provisional rules, see
:func:`training_use`).

Access is protected by a single username / password pair read from ``config.yml``,
together with the secret key used to sign the session cookie (see
``config.example.yml``).

Usage::

    uv run flask --app app run --debug

The verdicts, comments, annotations, manual candidates and folios without view are kept
in memory and read
again from their files whenever these change on disk, and every change is made under a
lock shared by the processes of the app: several processes (e.g. ``gunicorn -w 4``) thus
show the same, up-to-date data.
"""

import csv
import fcntl
import functools
import gzip
import hmac
import io
import json
import re
import threading
import zipfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml
from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.wrappers import Response

# A JSON object: folio entry, folio metadata or IIIF canvas.
type Json = dict[str, Any]
# Key of a verdict: (manuscript, source image id, target canvas @id).
type ResultKey = tuple[str, str, str]
# Key of a bookmark: (manuscript, source image id).
type FolioKey = tuple[str, str]
# OpenSeadragon tile source: an info.json URL or a simple image {"type": "image", "url": ...}.
type TileSource = str | dict[str, str]

BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "config.yml"
DATA_DIR = BASE_DIR / "manuscript_folios"
# Metadata of the manuscripts (base Images and Biblissima), from the matching project
# (odil-data-augmentation, metadata/csv/manuscripts.csv); optional.
METADATA_CSV = BASE_DIR / "metadata" / "manuscripts.csv"
# Page of a Biblissima item (the manuscript names "Q..." are Biblissima identifiers).
BIBLISSIMA_ITEM = "https://data.biblissima.fr/w/Item:{}"
# Ground truth of the indexing of the images of the base (TIMEL thesaurus, from the GAHOM /
# ahloma indexing): {image, labels: [{leaf_id, path_ids, label_path, label}]} for each
# image, named after its former GAHOM file name; optional.
GT_LABELS_JSON = BASE_DIR / "gt_labels" / "GT_gahom_dataset.json"
# Former GAHOM file name of each image of the base and its file name in the deliveries
# (odil-data-augmentation, metadata/mapping_old_new_img_filename.tsv).
IMAGE_MAPPING_TSV = BASE_DIR / "metadata" / "mapping_old_new_img_filename.tsv"
# Metadata of every image of the base Images, in the deliveries or not (odil-data-
# augmentation, metadata/ahloma_images_metadata.tsv): folio, manuscript...
AHLOMA_IMAGES_TSV = BASE_DIR / "metadata" / "ahloma_images_metadata.tsv"
# Directory of the data written by the app (see prepare_storage()).
STORAGE_DIR = BASE_DIR / "storage"
# Empty file that keeps the storage directory in git, its other files being ignored.
KEEP_FILE = STORAGE_DIR / ".keepfile"
RESULTS_TSV = STORAGE_DIR / "verifications.tsv"
FIELDS = ["manuscript", "source", "target", "score", "verification", "timestamp", "manual"]
VERDICTS = {"valid", "not_valid"}
# Value of the "verification" column when a candidate added by hand is removed: the pair
# then has no verdict any more (it no longer exists).
REMOVED = "removed"
# Labels of the verdicts, "unresolved" being a pair without verdict.
VERDICT_LABELS = {"valid": "Valide", "not_valid": "Non valide", "unresolved": "Sans verdict"}
# The comments on the folios, one per folio (the file kept its former name).
BOOKMARKS_TSV = STORAGE_DIR / "bookmarks.tsv"
BOOKMARK_FIELDS = ["manuscript", "source", "folio", "note", "timestamp"]
# A comment is saved as "recette@<initials>=<text>", the convention of the review.
COMMENT_PATTERN = re.compile(r"recette@([^=\s]+)=(.*)", re.DOTALL)
ANNOTATIONS_TSV = STORAGE_DIR / "annotations.tsv"
ANNOTATION_FIELDS = ["image_iiif", "annotation"]
# Kinds of image ("type de vue"), as stored in the TSV file, and their labels on the
# folio page; "detail_zoom" is for candidates only (a detail of a source detail).
ANNOTATION_LABELS = {
    "plain": "Folio entier",
    "detail": "Détail",
    "double_page": "Double page",
    "detail_zoom": "Détail du détail",
}
ANNOTATION_HELP = {
    "plain": "La vue montre le folio complet (une seule page).",
    "detail": "La vue est un recadrage d'une partie du folio (miniature, initiale…).",
    "double_page": "La vue montre deux pages en vis-à-vis.",
    "detail_zoom": (
        "L'image source est un détail, et ce candidat n'en montre qu'une partie "
        "(recadrage plus serré ou décalé)."
    ),
}
# Kinds that a source image can have.
SOURCE_KINDS = ("plain", "detail", "double_page")
# Former names of kinds of image, converted when read (files saved before the renaming).
LEGACY_ANNOTATIONS = {"folio": "plain"}
# Folios for which no view was found after a manual search, one row per folio.
NOT_FOUND_TSV = STORAGE_DIR / "not_found.tsv"
NOT_FOUND_FIELDS = ["manuscript", "source", "folio", "timestamp"]
MANUAL_TSV = STORAGE_DIR / "manual_candidates.tsv"
MANUAL_FIELDS = [
    "manuscript",
    "source",
    "canvas",
    "manifest",
    "label",
    "image_iiif",
    "width",
    "height",
    "timestamp",
]
# Lock file shared by the processes of the app, around every change of the data files.
LOCK_FILE = STORAGE_DIR / ".tsv.lock"

SOURCE_IIIF = "https://iiif.chartes.psl.eu/images/ahloma_images"
# Names of the digital libraries, by host of their IIIF manifests; another host is shown
# as it is.
LIBRARIES = {
    "digi.vatlib.it": "Vaticane",
    "gallica.bnf.fr": "Gallica (BnF)",
    "iiif.bodleian.ox.ac.uk": "Bodleian",
    "api.irht.cnrs.fr": "IRHT (BVMM)",
    "api.digitale-sammlungen.de": "BSB (Munich)",
    "bibnum.institutdefrance.fr": "Institut de France",
    "media.getty.edu": "Getty",
}
# A library with fewer manuscripts is grouped under OTHER_LIBRARIES in the filters.
LIBRARY_MIN = 5
OTHER_LIBRARIES = "Autres bibliothèques"
NO_LIBRARY = "Aucun candidat proposé"
# Extensions tried in order when the source image cannot be found.
EXTENSIONS = [".jpg", ".jpeg", ".jpg2", ".jp2", ".png", ".tif", ".tiff"]
# How a validated view of a folio can serve the training dataset (provisional rules, see
# training_use()), and the number of folios on a page of the dataset view.
TRAINING_USES = {
    "direct": "Utilisable telle quelle",
    "crop": "À recadrer sur la source",
    "partial": "Vue partielle (labels incertains)",
    "unknown": "Types de vue à indiquer",
}
DATASET_PAGE_SIZE = 40
# Size of the images of the mosaic of the pairs not valid (IIIF Image API size parameter).
THUMB_SIZE = "!300,300"
# Size of the longer side of the candidate image in which the matching gives the box of
# the source image (matchResult.bbox: corners x1, y1, x2, y2 of the source projected into
# the candidate reduced to this size).
MATCH_FRAME = 1024
# Share of the source image under which a candidate is a partial view of it. The photos of
# the base Images often show some background around the page, so that a candidate of the
# same page may show only 90 % of the source: on the typed pairs of the delivery of
# 2026-11-17, 0.85 marks 2 % of the pages in a double page as partial (43 % at 0.95), and
# all the halves of a double page (about 40 % visible) and crops of a page.
PARTIAL_VIEW = 0.85
# How a candidate frames the source image, after the box of the matching (see
# source_position()).
FRAMING_LABELS = {
    "same": "même cadrage que la source",
    "wider": "vue plus large que la source",
    "partial": "ne montre qu'une partie de la source",
}

app = Flask(__name__)

# Behind the reverse proxy, the URL prefix comes from the X-Forwarded-Prefix header.
app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=1,
    x_proto=1,
    x_host=1,
    x_prefix=1,
)

# The session cookie keeps the default path "/" so that it is sent back whatever the URL
# prefix (direct access or behind the proxy); a specific name avoids clashing with the
# cookie of another Flask app on the same domain.
app.config["SESSION_COOKIE_NAME"] = "odil_session"

# Serialises the changes of the data files between the threads of a process (the lock
# file does it between processes, see exclusive()).
lock = threading.Lock()


def load_config() -> Json:
    """Load the login settings from :data:`CONFIG_FILE`.

    :return: Settings with the keys ``username``, ``password`` and ``secret_key``.
    :rtype: Json
    """
    return yaml.safe_load(CONFIG_FILE.read_text())


def normalize_canvas(canvas: Json) -> Json:
    """Give an IIIF Presentation 3 canvas the fields of a Presentation 2 canvas.

    The deliveries mix both versions, while the app reads the Presentation 2 fields: the
    canvas ``@id``, ``images[0].resource`` with its image ``service``, a text or list
    ``label`` and a ``thumbnail`` object. A Presentation 2 canvas is returned unchanged;
    a Presentation 3 canvas gets these fields from its ``id``, from the body of its first
    painting annotation (``items[0].items[0].body``) and from its first image service,
    its label (language map) and its first thumbnail, its own fields being kept.

    :param canvas: IIIF Presentation 2 or 3 canvas.
    :type canvas: Json
    :return: The canvas, with the Presentation 2 fields.
    :rtype: Json
    """
    if "images" in canvas or "items" not in canvas:
        return canvas
    body = canvas["items"][0]["items"][0].get("body", {})
    services = body.get("service") or []
    service = services[0] if isinstance(services, list) and services else services
    resource = {"@id": body.get("id"), "width": body.get("width"), "height": body.get("height")}
    if service:
        resource["service"] = {"@id": service.get("id") or service.get("@id")}
    thumbnails = canvas.get("thumbnail") or []
    thumbnail = thumbnails[0] if isinstance(thumbnails, list) and thumbnails else thumbnails
    label = canvas.get("label", "")
    if isinstance(label, dict):  # language map: {"en": ["fol. 1v", ...]}
        label = [value for values in label.values() for value in values]
    return {
        **canvas,
        "@id": canvas.get("id"),
        "@type": "sc:Canvas",
        "label": label,
        "images": [{"resource": resource}],
        "thumbnail": {"@id": thumbnail.get("id") or thumbnail.get("@id")} if thumbnail else None,
    }


def load_manuscripts() -> dict[str, list[Json]]:
    """Load every manuscript JSON file from :data:`DATA_DIR`.

    The canvases are normalised to IIIF Presentation 2 (see :func:`normalize_canvas`).

    :return: Folio entries (``folio``, ``canvases``, ...) keyed by manuscript name
        (the JSON file stem, e.g. ``Q100486``), sorted by name.
    :rtype: dict[str, list[Json]]
    """
    manuscripts = {}
    for path in sorted(DATA_DIR.glob("*.json")):
        items = json.loads(path.read_text())
        for item in items:
            item["canvases"] = [normalize_canvas(canvas) for canvas in item["canvases"]]
        manuscripts[path.stem] = items
    return manuscripts


def load_metadata() -> dict[str, dict[str, Any]]:
    """Load the metadata of the manuscripts from :data:`METADATA_CSV`.

    :return: For each manuscript name: ``label`` (institution and shelfmark of the
        manuscript of the base Images, then its title, e.g. "Oxford. Bodleian Library,
        Douce. 195 — Roman de la rose"), ``biblissima`` (shelfmark in Biblissima, possibly
        empty), ``links`` (pages of its Biblissima items) and ``alhoma`` (numbers of its
        manuscripts in the base Images, found in the folio ids ``ahloma_<number>_…``);
        empty if the file does not exist.
    :rtype: dict[str, dict[str, Any]]
    """
    if not METADATA_CSV.exists():
        return {}
    metadata = {}
    with METADATA_CSV.open(newline="") as f:
        for r in csv.DictReader(f):
            call_number = (
                "" if r["call_number"].strip() in ("", "blank") else r["call_number"].strip()
            )
            place = ", ".join(v for v in (r["conservation_institution"].strip(), call_number) if v)
            title = r["title"].strip()
            metadata[r["id"]] = {
                "label": " — ".join(v for v in (place, title) if v),
                "biblissima": r["biblissima_call_number"].strip().replace("|", " | "),
                "links": [
                    BIBLISSIMA_ITEM.format(q)
                    for q in r["biblissima_ids"].split("|")
                    if re.fullmatch(r"Q\d+", q.strip())
                ],
                "alhoma": re.findall(r"\d{18}", r["alhoma_manuscript_ids"]),
            }
    return metadata


def load_labels() -> tuple[dict[str, dict[str, Any]], dict[str, tuple[str, ...]], dict[str, str]]:
    """Load the TIMEL labels of the images of the base from :data:`GT_LABELS_JSON`.

    The images are named there after their former GAHOM file name, which
    :data:`IMAGE_MAPPING_TSV` turns into the folio id of the deliveries (a name already in
    the form of the deliveries is kept). The file is read once, then kept in a compact
    form.

    :return: The labels (``label`` and ``path``, from the root of the thesaurus to the
        label) keyed by TIMEL id, the TIMEL ids of the labels of each folio and the file
        name of its image (e.g. ``ahloma_…_5a1612.jpg``), both keyed by folio id; all
        empty if the files do not exist.
    :rtype: tuple[dict[str, dict[str, Any]], dict[str, tuple[str, ...]], dict[str, str]]
    """
    if not GT_LABELS_JSON.exists():
        return {}, {}, {}
    mapping = {}
    if IMAGE_MAPPING_TSV.exists():
        with IMAGE_MAPPING_TSV.open(newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                mapping[r["old_img_filename"]] = r["new_img_filename"]
    labels, folios, files = {}, {}, {}
    for image in json.loads(GT_LABELS_JSON.read_text()):
        ids = []
        for leaf in image["labels"]:
            labels.setdefault(
                leaf["leaf_id"], {"label": leaf["label"], "path": tuple(leaf["label_path"])}
            )
            ids.append(leaf["leaf_id"])
        file = mapping.get(image["image"], image["image"])
        folio = Path(file).stem
        folios[folio] = tuple(dict.fromkeys([*folios.get(folio, ()), *ids]))
        files[folio] = file
    return labels, folios, files


def load_outside_folios() -> dict[str, Json]:
    """Describe the indexed images that are not in the delivery, for the dataset view.

    Their manuscripts have no IIIF digitisation known, so that the matching could not
    cover them. Their folio comes from :data:`AHLOMA_IMAGES_TSV`, their manuscript from
    :data:`METADATA_CSV` (through the number in their id, ``ahloma_<number>_…``).

    :return: For each of these folios: ``id``, ``filename`` (its image on
        :data:`SOURCE_IIIF`), ``folio`` (e.g. "8V", or empty), ``manuscript`` (name of its
        manuscript, or empty) and ``metadata`` (label of the manuscript), keyed by folio id.
    :rtype: dict[str, Json]
    """
    delivered = {item["folio"]["id"] for items in MANUSCRIPTS.values() for item in items}
    outside = [folio for folio in FOLIO_LABELS if folio not in delivered]
    names = {}
    if AHLOMA_IMAGES_TSV.exists():
        wanted = set(outside)
        with AHLOMA_IMAGES_TSV.open(newline="") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r["odil_folio_id"] in wanted:
                    names[r["odil_folio_id"]] = r["folio"]
    by_number = {number: name for name, m in METADATA.items() for number in m["alhoma"]}
    folios = {}
    for folio in outside:
        number = re.search(r"\d{18}", folio)
        manuscript = by_number.get(number[0], "") if number else ""
        folios[folio] = {
            "id": folio,
            "filename": FOLIO_FILES.get(folio, f"{folio}.jpg"),
            "folio": names.get(folio, ""),
            "manuscript": manuscript,
            "metadata": METADATA.get(manuscript, {}).get("label", ""),
        }
    return folios


def folio_labels(folio_id: str) -> list[tuple[str, list[dict[str, str]]]]:
    """Group the TIMEL labels of a folio by root of the thesaurus, for display.

    :param folio_id: Folio id (source image).
    :type folio_id: str
    :return: ``(root, labels)`` pairs, the roots and their labels sorted, each label with
        ``label`` and ``path`` (from the root to the label, joined with " › "); empty for
        a folio without label.
    :rtype: list[tuple[str, list[dict[str, str]]]]
    """
    groups: dict[str, list[dict[str, str]]] = {}
    for leaf in FOLIO_LABELS.get(folio_id, ()):
        info = LABELS[leaf]
        groups.setdefault(info["path"][0], []).append(
            {"label": info["label"], "path": " › ".join(info["path"])}
        )
    return [
        (root, sorted(items, key=lambda i: i["label"].lower()))
        for root, items in sorted(groups.items())
    ]


@functools.cache
def labeled_manuscripts() -> frozenset[str]:
    """Return the manuscripts with at least one folio with TIMEL labels (computed once).

    :return: Their names.
    :rtype: frozenset[str]
    """
    return frozenset(
        name
        for name, items in MANUSCRIPTS.items()
        if any(item["folio"]["id"] in FOLIO_LABELS for item in items)
    )


def match_score(canvas: Json) -> float | None:
    """Return the matching score of a candidate canvas.

    :param canvas: IIIF Presentation 2 canvas, possibly with a ``matchResult`` entry.
    :type canvas: Json
    :return: The score of the automatic matching, or None if the canvas has none.
    :rtype: float | None
    """
    return (canvas.get("matchResult") or {}).get("score")


def load_scores() -> dict[ResultKey, float]:
    """Collect the matching scores of all the pairs that have one.

    :return: Matching score keyed by ``(manuscript, source, target)``.
    :rtype: dict[ResultKey, float]
    """
    return {
        (name, item["folio"]["id"], canvas["@id"]): score
        for name, items in MANUSCRIPTS.items()
        for item in items
        for canvas in item["canvases"]
        if (score := match_score(canvas)) is not None
    }


def now() -> str:
    """Return the current local time, used to timestamp verdicts and bookmarks.

    :return: Date and time in ISO 8601 format with the UTC offset, to the second.
    :rtype: str
    """
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_results() -> dict[ResultKey, str]:
    """Load the current verdicts from the history saved in :data:`RESULTS_TSV`.

    :return: Latest verdict (``valid`` or ``not_valid``) of each pair, keyed by
        ``(manuscript, source, target)``; empty if the file does not exist yet. A pair
        whose latest row is :data:`REMOVED` (candidate added by hand, then removed) has no
        verdict.
    :rtype: dict[ResultKey, str]
    """
    if not RESULTS_TSV.exists():
        return {}
    with RESULTS_TSV.open(newline="") as f:
        rows = csv.DictReader(f, delimiter="\t")
        latest = {(r["manuscript"], r["source"], r["target"]): r["verification"] for r in rows}
    return {key: verdict for key, verdict in latest.items() if verdict != REMOVED}


def upgrade_results(text: str) -> str:
    """Give the rows of a verifications file written before the ``manual`` column that column.

    :param text: Content of :data:`RESULTS_TSV`.
    :type text: str
    :return: The same content if its header is :data:`FIELDS`; otherwise every row kept as
        is, with the missing columns added: ``manual`` is ``true`` for a pair whose target
        is a candidate added by hand (see :data:`MANUAL`), ``false`` otherwise.
    :rtype: str
    """
    if text.split("\n", 1)[0].split("\t") == FIELDS:
        return text
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, delimiter="\t", lineterminator="\n", restval="")
    writer.writeheader()
    for row in csv.DictReader(io.StringIO(text), delimiter="\t"):
        if not row.get("manual"):
            key = (row["manuscript"], row["source"], row["target"])
            row["manual"] = "true" if key in MANUAL else "false"
        writer.writerow({field: row.get(field) or "" for field in FIELDS})
    return out.getvalue()


def append_result(key: ResultKey, verdict: str, manual: bool | None = None) -> None:
    """Append a timestamped verdict at the end of :data:`RESULTS_TSV`.

    The file is a log: a new verdict on an already checked pair adds a new row, so the
    history is kept in chronological order. The header is written when the file is
    created or empty, and a file written before the ``manual`` column gets it (see
    :func:`upgrade_results`). The matching score of the pair is taken from :data:`SCORES`.

    The existing rows and the new one are written to a temporary file which then
    replaces the TSV file. This only needs write access to the directory, not to the
    file itself (``git pull`` may recreate it with another owner than the app's user),
    and the file is never left half-written.

    :param key: ``(manuscript, source, target)`` of the pair.
    :type key: ResultKey
    :param verdict: ``valid``, ``not_valid`` or :data:`REMOVED`.
    :type verdict: str
    :param manual: True if the target is a candidate added by hand; by default, whether it
        is in :data:`MANUAL`.
    :type manual: bool | None
    :return: None
    :rtype: None
    """
    if manual is None:
        manual = key in MANUAL
    rows = RESULTS_TSV.read_text() if RESULTS_TSV.exists() else ""
    if rows:
        rows = upgrade_results(rows)
    if rows and not rows.endswith("\n"):
        rows += "\n"
    tmp = RESULTS_TSV.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        f.write(rows)
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        if not rows:
            writer.writerow(FIELDS)
        writer.writerow([*key, SCORES.get(key, ""), verdict, now(), str(manual).lower()])
    tmp.replace(RESULTS_TSV)
    STAMPS[RESULTS_TSV] = file_stamp(RESULTS_TSV)


def load_bookmarks() -> dict[FolioKey, dict[str, str]]:
    """Load the bookmarked folios from :data:`BOOKMARKS_TSV`.

    :return: Bookmark rows (``manuscript``, ``source``, ``folio``, ``note``,
        ``timestamp``) keyed by ``(manuscript, source)``, in the order of the file;
        empty if the file does not exist yet.
    :rtype: dict[FolioKey, dict[str, str]]
    """
    if not BOOKMARKS_TSV.exists():
        return {}
    with BOOKMARKS_TSV.open(newline="") as f:
        return {(r["manuscript"], r["source"]): r for r in csv.DictReader(f, delimiter="\t")}


def save_bookmarks() -> None:
    """Write all bookmarks to :data:`BOOKMARKS_TSV`, the most recent last.

    As in :func:`append_result`, the rows are written to a temporary file which then
    replaces the TSV file, so that only write access to the directory is needed.

    :return: None
    :rtype: None
    """
    tmp = BOOKMARKS_TSV.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, BOOKMARK_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(BOOKMARKS.values())
    tmp.replace(BOOKMARKS_TSV)
    STAMPS[BOOKMARKS_TSV] = file_stamp(BOOKMARKS_TSV)


def split_comment(note: str) -> tuple[str, str]:
    """Split a saved comment into its author's initials and its text.

    :param note: Comment as saved, ``recette@<initials>=<text>`` (or a former free note).
    :type note: str
    :return: ``(initials, text)``; the initials are empty for a former free note.
    :rtype: tuple[str, str]
    """
    if match := COMMENT_PATTERN.fullmatch(note):
        return match[1], match[2]
    return "", note


def load_not_found() -> dict[FolioKey, dict[str, str]]:
    """Load the folios declared without any view found from :data:`NOT_FOUND_TSV`.

    :return: Rows (see :data:`NOT_FOUND_FIELDS`) keyed by ``(manuscript, source)``, in the
        order of the file; empty if the file does not exist yet.
    :rtype: dict[FolioKey, dict[str, str]]
    """
    if not NOT_FOUND_TSV.exists():
        return {}
    with NOT_FOUND_TSV.open(newline="") as f:
        return {(r["manuscript"], r["source"]): r for r in csv.DictReader(f, delimiter="\t")}


def save_not_found() -> None:
    """Write all the folios declared without any view found to :data:`NOT_FOUND_TSV`.

    As in :func:`append_result`, the rows are written to a temporary file which then
    replaces the TSV file, so that only write access to the directory is needed.

    :return: None
    :rtype: None
    """
    tmp = NOT_FOUND_TSV.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, NOT_FOUND_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(NOT_FOUND.values())
    tmp.replace(NOT_FOUND_TSV)
    STAMPS[NOT_FOUND_TSV] = file_stamp(NOT_FOUND_TSV)


def load_annotations() -> dict[str, str]:
    """Load the annotations of the candidate images from :data:`ANNOTATIONS_TSV`.

    :return: Kind of each annotated image (``plain``, ``detail`` or ``double_page``; the
        former names of :data:`LEGACY_ANNOTATIONS` are converted, and saved under their
        new name at the next save), keyed by IIIF image identifier, in the order of the
        file; empty if the file does not exist yet.
    :rtype: dict[str, str]
    """
    if not ANNOTATIONS_TSV.exists():
        return {}
    with ANNOTATIONS_TSV.open(newline="") as f:
        rows = csv.DictReader(f, delimiter="\t")
        return {
            r["image_iiif"]: LEGACY_ANNOTATIONS.get(r["annotation"], r["annotation"]) for r in rows
        }


def save_annotations() -> None:
    """Write all annotations to :data:`ANNOTATIONS_TSV`, the most recent last.

    As in :func:`append_result`, the rows are written to a temporary file which then
    replaces the TSV file, so that only write access to the directory is needed.

    :return: None
    :rtype: None
    """
    tmp = ANNOTATIONS_TSV.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(ANNOTATION_FIELDS)
        writer.writerows(ANNOTATIONS.items())
    tmp.replace(ANNOTATIONS_TSV)
    STAMPS[ANNOTATIONS_TSV] = file_stamp(ANNOTATIONS_TSV)


def load_manual() -> dict[ResultKey, dict[str, str]]:
    """Load the candidates added by hand from :data:`MANUAL_TSV`.

    :return: Rows (see :data:`MANUAL_FIELDS`) keyed by ``(manuscript, source, canvas)``,
        in the order of the file; empty if the file does not exist yet.
    :rtype: dict[ResultKey, dict[str, str]]
    """
    if not MANUAL_TSV.exists():
        return {}
    with MANUAL_TSV.open(newline="") as f:
        rows = csv.DictReader(f, delimiter="\t")
        return {(r["manuscript"], r["source"], r["canvas"]): r for r in rows}


def save_manual() -> None:
    """Write all the candidates added by hand to :data:`MANUAL_TSV`, the most recent last.

    As in :func:`append_result`, the rows are written to a temporary file which then
    replaces the TSV file, so that only write access to the directory is needed.

    :return: None
    :rtype: None
    """
    tmp = MANUAL_TSV.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, MANUAL_FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(MANUAL.values())
    tmp.replace(MANUAL_TSV)
    STAMPS[MANUAL_TSV] = file_stamp(MANUAL_TSV)


def manual_canvas(row: dict[str, str]) -> Json:
    """Build the canvas of a candidate added by hand, as the delivered ones are read.

    :param row: Row of :data:`MANUAL_TSV`.
    :type row: dict[str, str]
    :return: IIIF Presentation 2 canvas (see :func:`normalize_canvas`) marked ``manual``.
    :rtype: Json
    """
    width, height = (int(row[k]) if row.get(k, "").isdigit() else None for k in ("width", "height"))
    resource = {"@id": None, "width": width, "height": height}
    if row.get("image_iiif"):
        resource["service"] = {"@id": row["image_iiif"]}
    return {
        "@id": row["canvas"],
        "@type": "sc:Canvas",
        "label": row.get("label", ""),
        "width": width,
        "height": height,
        "images": [{"resource": resource}],
        "thumbnail": None,
        "manifest_url": row["manifest"],
        "manual": True,
    }


def apply_manual() -> None:
    """Put the candidates of :data:`MANUAL` among the candidates of their folio.

    The candidates added by hand before are first taken out, so that the folios match
    :data:`MANUAL` exactly; they come after the delivered candidates. The cached counts
    that depend on the candidates are cleared.

    :return: None
    :rtype: None
    """
    folios = {}
    for name, items in MANUSCRIPTS.items():
        for item in items:
            item["canvases"] = [c for c in item["canvases"] if not c.get("manual")]
            folios[name, item["folio"]["id"]] = item
    for (name, source, _), row in MANUAL.items():
        if item := folios.get((name, source)):
            item["canvases"].append(manual_canvas(row))
    for cached in ("image_counts", "library_names", "manuscript_libraries", "manuscript_flags"):
        if cached in globals():
            globals()[cached].cache_clear()


def file_stamp(path: Path) -> tuple[int, int] | None:
    """Return what tells whether a file has changed: its modification time and size.

    :param path: File.
    :type path: Path
    :return: ``(mtime_ns, size)``, or None if the file does not exist.
    :rtype: tuple[int, int] | None
    """
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size


def refresh_data() -> None:
    """Read again the data files changed on disk since they were read.

    A file changes when another process of the app (or a person) writes it. The data in
    memory is updated in place, so that every reference to it stays valid.

    :return: None
    :rtype: None
    """
    for path, data, load in (
        (RESULTS_TSV, RESULTS, load_results),
        (BOOKMARKS_TSV, BOOKMARKS, load_bookmarks),
        (ANNOTATIONS_TSV, ANNOTATIONS, load_annotations),
        (MANUAL_TSV, MANUAL, load_manual),
        (NOT_FOUND_TSV, NOT_FOUND, load_not_found),
    ):
        stamp = file_stamp(path)
        if stamp != STAMPS.get(path, "unread"):
            data.clear()
            data.update(load())
            STAMPS[path] = stamp
            if path == MANUAL_TSV:
                apply_manual()


@contextmanager
def exclusive() -> Iterator[None]:
    """Make a change of the data files alone, with up-to-date data.

    The change is serialised with the other threads (:data:`lock`) and with the other
    processes of the app (lock on :data:`LOCK_FILE`), and the files changed meanwhile are
    read again first (see :func:`refresh_data`).

    :return: A context in which to change the data and save it.
    :rtype: Iterator[None]
    """
    with lock, LOCK_FILE.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            refresh_data()
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


CONFIG = load_config()
app.secret_key = CONFIG["secret_key"]
MANUSCRIPTS = load_manuscripts()
METADATA = load_metadata()
LABELS, FOLIO_LABELS, FOLIO_FILES = load_labels()
OUTSIDE_FOLIOS = load_outside_folios()
SCORES = load_scores()


def prepare_storage() -> None:
    """Make sure that the storage directory and its data files exist.

    :data:`STORAGE_DIR` is created if needed, with an empty :data:`KEEP_FILE`. Each data
    file that is already in it is used as it is. A missing one is taken from the app
    directory, where the data files were kept before (it is moved, so that nothing is
    lost), or else created with its header row only. A file found in both places is
    taken from the storage directory, the other one being left untouched (with a
    warning).

    :return: None
    :rtype: None
    """
    STORAGE_DIR.mkdir(exist_ok=True)
    KEEP_FILE.touch(exist_ok=True)
    for path, fields in (
        (RESULTS_TSV, FIELDS),
        (BOOKMARKS_TSV, BOOKMARK_FIELDS),
        (ANNOTATIONS_TSV, ANNOTATION_FIELDS),
        (MANUAL_TSV, MANUAL_FIELDS),
        (NOT_FOUND_TSV, NOT_FOUND_FIELDS),
    ):
        former = BASE_DIR / path.name
        if path.exists():
            if former.exists():
                app.logger.warning("%s is used; %s is left aside, unused", path, former)
            continue
        try:
            former.rename(path)
        except FileNotFoundError:  # no former file (or another process just moved it)
            if not path.exists():
                with path.open("w", newline="") as f:
                    csv.writer(f, delimiter="\t", lineterminator="\n").writerow(fields)


# Data of the files, read by refresh_data() at start-up and whenever a file changes.
RESULTS: dict[ResultKey, str] = {}
BOOKMARKS: dict[FolioKey, dict[str, str]] = {}
ANNOTATIONS: dict[str, str] = {}
MANUAL: dict[ResultKey, dict[str, str]] = {}
NOT_FOUND: dict[FolioKey, dict[str, str]] = {}
# What each data file was like when last read or written (see file_stamp()).
STAMPS: dict[Path, tuple[int, int] | None] = {}
prepare_storage()
refresh_data()


def check_credentials(username: str, password: str) -> bool:
    """Compare submitted credentials with the ones of :data:`CONFIG_FILE`.

    :param username: Submitted username.
    :type username: str
    :param password: Submitted password.
    :type password: str
    :return: True if both the username and the password match.
    :rtype: bool
    """
    same_user = hmac.compare_digest(username.encode(), str(CONFIG["username"]).encode())
    same_password = hmac.compare_digest(password.encode(), str(CONFIG["password"]).encode())
    return same_user and same_password


def source_extensions(folio: Json) -> list[str]:
    """Return the extensions to try for a source image on :data:`SOURCE_IIIF`.

    :param folio: Folio metadata (``id``, ``filename``, ...).
    :type folio: Json
    :return: The extensions of :data:`EXTENSIONS`, starting with the one of the folio
        filename (if any).
    :rtype: list[str]
    """
    ext = Path(folio["filename"]).suffix
    return [e for e in dict.fromkeys([ext, *EXTENSIONS]) if e]


def source_images(folio: Json) -> list[str]:
    """Return the possible IIIF identifiers of a source image, one per extension.

    Which one exists on :data:`SOURCE_IIIF` is only known once the browser has opened
    it: the folio page then sends that one with the annotation of the image.

    :param folio: Folio metadata (``id``, ``filename``, ...).
    :type folio: Json
    :return: IIIF image identifiers, in the order of :func:`source_extensions`.
    :rtype: list[str]
    """
    return [f"{SOURCE_IIIF}/{folio['id']}{e}" for e in source_extensions(folio)]


def source_tiles(folio: Json) -> list[TileSource]:
    """Build the OpenSeadragon tile sources of a source image.

    :param folio: Folio metadata (``id``, ``filename``, ...).
    :type folio: Json
    :return: info.json URLs to try in order, one per possible identifier (see
        :func:`source_images`).
    :rtype: list[TileSource]
    """
    return [f"{image}/info.json" for image in source_images(folio)]


def source_thumbnails(folio: Json) -> list[str]:
    """Build the URLs of a small version of a source image.

    :param folio: Folio metadata (``id``, ``filename``, ...).
    :type folio: Json
    :return: Image URLs (size :data:`THUMB_SIZE`) to try in order, one per extension (see
        :func:`source_extensions`).
    :rtype: list[str]
    """
    return [
        f"{SOURCE_IIIF}/{folio['id']}{e}/full/{THUMB_SIZE}/0/default.jpg"
        for e in source_extensions(folio)
    ]


def image_id(canvas: Json) -> str:
    """Return the IIIF identifier of the image of a canvas, the key of its annotation.

    :param canvas: IIIF Presentation 2 canvas.
    :type canvas: Json
    :return: The @id of its IIIF image service, or the @id of the image itself (or of the
        canvas) when it has no service.
    :rtype: str
    """
    resource = canvas["images"][0]["resource"]
    return resource.get("service", {}).get("@id") or resource.get("@id") or canvas["@id"]


def target_tiles(canvas: Json) -> list[TileSource]:
    """Build the OpenSeadragon tile sources of a candidate canvas.

    :param canvas: IIIF Presentation 2 canvas.
    :type canvas: Json
    :return: Tile sources to try in order: the IIIF image service, then the raw image
        and the thumbnail as simple images.
    :rtype: list[TileSource]
    """
    resource = canvas["images"][0]["resource"]
    tiles = []
    if service := resource.get("service", {}).get("@id"):
        tiles.append(f"{service}/info.json")
    for url in (resource.get("@id"), (canvas.get("thumbnail") or {}).get("@id")):
        if url:
            tiles.append({"type": "image", "url": url})
    return tiles


def target_thumbnails(canvas: Json) -> list[str]:
    """Build the URLs of a small version of the image of a candidate canvas.

    :param canvas: IIIF Presentation 2 canvas.
    :type canvas: Json
    :return: Image URLs to try in order: the IIIF image service at :data:`THUMB_SIZE`
        (Image API 2, then 1.1), the thumbnail of the canvas, then its raw image.
    :rtype: list[str]
    """
    resource = canvas["images"][0]["resource"]
    urls = []
    if service := resource.get("service", {}).get("@id"):
        urls += [
            f"{service}/full/{THUMB_SIZE}/0/{quality}.jpg" for quality in ("default", "native")
        ]
    urls += [u for u in ((canvas.get("thumbnail") or {}).get("@id"), resource.get("@id")) if u]
    return urls


def source_position(canvas: Json) -> dict[str, Any] | None:
    """Tell where the source image lies in a candidate, after the box of the matching.

    The box (``matchResult.bbox``) gives the corners of the source image projected into
    the candidate image reduced to :data:`MATCH_FRAME` px on its longer side; it may go
    beyond the candidate when the candidate shows only a part of the source.

    :param canvas: IIIF Presentation 2 canvas (see :func:`normalize_canvas`).
    :type canvas: Json
    :return: ``bbox`` (the box), ``visible`` (share of the source image shown by the
        candidate, 0 to 1) and ``framing`` (``same``, ``wider`` or ``partial``, see
        :data:`FRAMING_LABELS`); None when the candidate has no valid box (candidate found
        from its label only, or added by hand).
    :rtype: dict[str, Any] | None
    """
    box = (canvas.get("matchResult") or {}).get("bbox")
    if not (isinstance(box, list) and len(box) == 4):
        return None
    if not all(isinstance(v, int | float) for v in box):
        return None
    resource = canvas["images"][0]["resource"]
    width = resource.get("width") or canvas.get("width")
    height = resource.get("height") or canvas.get("height")
    x1, y1, x2, y2 = box
    if not width or not height or x2 <= x1 or y2 <= y1:
        return None
    scale = MATCH_FRAME / max(width, height)
    frame_width, frame_height = width * scale, height * scale
    shown = max(0, min(x2, frame_width) - max(x1, 0)) * max(0, min(y2, frame_height) - max(y1, 0))
    visible = shown / ((x2 - x1) * (y2 - y1))
    share = shown / (frame_width * frame_height)
    framing = "partial" if visible < PARTIAL_VIEW else "same" if share >= 0.75 else "wider"
    return {"bbox": box, "visible": visible, "framing": framing}


def label(canvas: Json) -> str:
    """Return the label of a canvas as text.

    :param canvas: IIIF Presentation 2 canvas (see :func:`normalize_canvas`).
    :type canvas: Json
    :return: The label; values of a multi-valued label are joined with a dash.
    :rtype: str
    """
    value = canvas.get("label", "")
    return " — ".join(map(str, value)) if isinstance(value, list) else str(value)


def has_source_image(item: Json) -> bool:
    """Tell whether a folio has a source image (some folios of the base have none).

    :param item: Folio entry (``folio`` and ``canvases``).
    :type item: Json
    :return: False when its file name is ``"null"``.
    :rtype: bool
    """
    return item["folio"].get("filename") != "null"


def folio_status(manuscript: str, item: Json, tagged_sources: set[str]) -> dict[str, Any]:
    """Tell what is left to do on a folio for the review ("recette").

    A folio is done once every candidate has a verdict, its source image and its valid
    candidates have a kind of image ("type de vue"), and it has a valid candidate or has
    been declared without any view found after a manual search.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param item: Folio entry (``folio`` and ``canvases``).
    :type item: Json
    :param tagged_sources: Ids of the folios whose source image has a kind (see
        :func:`annotated_source_folios`), computed once by the caller.
    :type tagged_sources: set[str]
    :return: ``verdicts`` (candidates without verdict), ``source_tag`` (True when the
        source image still needs a kind), ``tags`` (valid candidates without kind),
        ``search`` (True when no candidate is valid and the folio is not declared without
        view), ``valid`` (number of valid candidates), ``not_found`` (True when declared
        without view) and ``done``.
    :rtype: dict[str, Any]
    """
    source = item["folio"]["id"]
    verdicts = [RESULTS.get((manuscript, source, c["@id"])) for c in item["canvases"]]
    valid = [c for c, v in zip(item["canvases"], verdicts, strict=True) if v == "valid"]
    not_found = (manuscript, source) in NOT_FOUND
    status = {
        "verdicts": verdicts.count(None),
        "source_tag": has_source_image(item) and source not in tagged_sources,
        "tags": sum(image_id(c) not in ANNOTATIONS for c in valid),
        "search": not valid and not not_found and None not in verdicts,
        "valid": len(valid),
        "not_found": not_found,
    }
    status["done"] = not (
        status["verdicts"] or status["source_tag"] or status["tags"] or status["search"]
    )
    return status


def next_todo(
    manuscript: str,
    index: int = -1,
    exclude: frozenset[str] = frozenset(),
) -> tuple[str, int] | None:
    """Find the next folio left to do, after ``index`` in this manuscript, then in the next ones.

    :param manuscript: Manuscript to start from.
    :type manuscript: str
    :param index: Position of the current folio; the search starts right after it
        (``-1`` to start at the first folio).
    :type index: int
    :param exclude: Manuscripts to skip (except the one to start from), e.g. those hidden
        by the filters of the home page.
    :type exclude: frozenset[str]
    :return: ``(manuscript, index)`` of the next folio left to do (see
        :func:`folio_status`), or None if all are done.
    :rtype: tuple[str, int] | None
    """
    tagged = annotated_source_folios()
    names = list(MANUSCRIPTS)
    start = names.index(manuscript)
    for name in names[start:] + names[:start]:
        if name != manuscript and name in exclude:
            continue
        items = MANUSCRIPTS[name]
        first = index + 1 if name == manuscript else 0
        for i in range(first, len(items)):
            if not folio_status(name, items[i], tagged)["done"]:
                return name, i
    return None


def folio_index(manuscript: str, source: str) -> int | None:
    """Find the position of a folio in its manuscript.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param source: Source image id of the folio.
    :type source: str
    :return: Position of the folio (0-based), or None if it is not in the data anymore.
    :rtype: int | None
    """
    items = MANUSCRIPTS.get(manuscript, [])
    return next((i for i, it in enumerate(items) if it["folio"]["id"] == source), None)


def pie_slices(counts: Counter, total: int) -> list[dict[str, Any]]:
    """Build the slices of the pie chart of the pairs by verdict.

    Each non-empty verdict gets a slice sized after its share of the pairs, in percent of
    the circle; a share under 0.5 % is drawn at 0.5 % so that it stays visible (the exact
    figures are given by the legend).

    :param counts: Number of pairs by verdict (``valid``, ``not_valid``, ``unresolved``).
    :type counts: Counter
    :param total: Number of pairs.
    :type total: int
    :return: Slices in the order of :data:`VERDICT_LABELS`, with ``key``, ``label``,
        ``count``, ``start`` and ``size`` (both in percent of the circle).
    :rtype: list[dict[str, Any]]
    """
    if not total:
        return []
    sizes = {key: max(100 * counts[key] / total, 0.5) for key in VERDICT_LABELS if counts[key]}
    scale = 100 / sum(sizes.values())
    slices, start = [], 0.0
    for key, size in sizes.items():
        size *= scale
        slices.append(
            {
                "key": key,
                "label": VERDICT_LABELS[key],
                "count": counts[key],
                "start": round(start, 3),
                "size": round(size, 3),
            }
        )
        start += size
    return slices


@functools.cache
def image_counts() -> tuple[int, int]:
    """Count the source images and the distinct candidate images (computed once).

    :return: Number of folios with a source image file, and number of distinct candidate
        images (see :func:`image_id`).
    :rtype: tuple[int, int]
    """
    items = [item for items in MANUSCRIPTS.values() for item in items]
    sources = sum(item["folio"]["filename"] != "null" for item in items)
    candidates = {image_id(c) for item in items for c in item["canvases"]}
    return sources, len(candidates)


def annotation_stats() -> dict[str, Any]:
    """Count the annotations by kind, for the source images and the candidate images.

    An annotated image is a source image when its identifier is on :data:`SOURCE_IIIF`,
    a candidate image otherwise. The counts ignore the filters of the home page.

    :return: ``kinds`` (one dict per kind of :data:`ANNOTATION_LABELS`: ``key``,
        ``label``, ``source`` and ``candidate`` counts), the totals ``source`` and
        ``candidate``, and the numbers of images ``source_images`` and
        ``candidate_images``.
    :rtype: dict[str, Any]
    """
    counts = Counter(
        (kind, image.startswith(SOURCE_IIIF + "/")) for image, kind in ANNOTATIONS.items()
    )
    kinds = [
        {"key": key, "label": label, "source": counts[key, True], "candidate": counts[key, False]}
        for key, label in ANNOTATION_LABELS.items()
    ]
    source_images_count, candidate_images_count = image_counts()
    return {
        "kinds": kinds,
        "source": sum(k["source"] for k in kinds),
        "candidate": sum(k["candidate"] for k in kinds),
        "source_images": source_images_count,
        "candidate_images": candidate_images_count,
    }


def library_name(url: str) -> str:
    """Return the name of the digital library of a IIIF manifest or canvas.

    :param url: URL of the manifest (or of the canvas).
    :type url: str
    :return: Name from :data:`LIBRARIES`, or the host of the URL.
    :rtype: str
    """
    host = urlparse(url).netloc
    return LIBRARIES.get(host, host)


def manifest_short(url: str) -> str:
    """Return a short identifier of a IIIF manifest, to tell apart those of a library.

    :param url: URL of the manifest.
    :type url: str
    :return: The last meaningful part of its path (e.g. ``btv1b84546920`` for Gallica,
        ``MSS_Reg.lat.1139`` for the Vatican Library), shortened to 16 characters.
    :rtype: str
    """
    generic = {"manifest", "manifest.json", "iiif", "presentation", "v2", "v3"}
    parts = [p for p in urlparse(url).path.split("/") if p and p not in generic]
    short = parts[-1].removesuffix(".json") if parts else url
    return short if len(short) <= 16 else short[:15] + "…"


def manuscript_manifests(manuscript: str) -> list[dict[str, Any]]:
    """List the IIIF manifests known for a manuscript, to look for a view by hand.

    A manifest is known when it gives candidates, or when the matching tested it
    (``testedCanvasesIndices``), even without finding anything: the manifests of a
    manuscript without any candidate are thus proposed too.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :return: ``url``, ``library``, ``short`` (see :func:`manifest_short`), ``candidates``
        (number of candidates from it) and ``tested`` (False when it is listed but none of
        its pages could be compared, e.g. an inaccessible manifest), the manifests giving
        the most candidates first, then those most compared.
    :rtype: list[dict[str, Any]]
    """
    candidates, compared = Counter(), Counter()
    for item in MANUSCRIPTS.get(manuscript, []):
        for canvas in item["canvases"]:
            if canvas.get("manifest_url"):
                candidates[canvas["manifest_url"]] += 1
        for url, indices in (item.get("testedCanvasesIndices") or {}).items():
            compared[url] += len(indices)
    urls = sorted(set(candidates) | set(compared), key=lambda u: (-candidates[u], -compared[u], u))
    return [
        {
            "url": url,
            "library": library_name(url),
            "short": manifest_short(url),
            "candidates": candidates[url],
            "tested": bool(candidates[url] or compared[url]),
        }
        for url in urls
    ]


@functools.cache
def manuscript_flags() -> dict[str, dict[str, Any]]:
    """Find the manuscripts that need attention in the review (computed once).

    :return: For each manuscript without any candidate, or with a manifest that the
        matching could not test (see :func:`manuscript_manifests`): ``no_candidate``
        (bool), ``untested`` (URLs of those manifests) and ``libraries`` (names of the
        libraries of its manifests, sorted), keyed by manuscript name.
    :rtype: dict[str, dict[str, Any]]
    """
    flags = {}
    for name, items in MANUSCRIPTS.items():
        no_candidate = not any(item["canvases"] for item in items)
        compared = Counter()
        for item in items:
            for url, indices in (item.get("testedCanvasesIndices") or {}).items():
                compared[url] += len(indices)
        if not (no_candidate or 0 in compared.values()):
            continue
        manifests = manuscript_manifests(name)
        flags[name] = {
            "no_candidate": no_candidate,
            "untested": [m["url"] for m in manifests if not m["tested"]],
            "libraries": sorted({m["library"] for m in manifests}),
        }
    return flags


@functools.cache
def library_names() -> dict[str, tuple[str, ...]]:
    """Return the digital libraries of the candidates of each manuscript (computed once).

    :return: Names of the libraries (see :func:`library_name`), sorted, keyed by
        manuscript name; empty for a manuscript without candidate.
    :rtype: dict[str, tuple[str, ...]]
    """
    return {
        name: tuple(
            sorted(
                {
                    library_name(c.get("manifest_url") or c["@id"])
                    for item in items
                    for c in item["canvases"]
                }
            )
        )
        for name, items in MANUSCRIPTS.items()
    }


@functools.cache
def manuscript_libraries() -> dict[str, frozenset[str]]:
    """Group the manuscripts by digital library, for the filters (computed once).

    A library with fewer than :data:`LIBRARY_MIN` manuscripts is grouped under
    :data:`OTHER_LIBRARIES`, and a manuscript without candidate falls under
    :data:`NO_LIBRARY`. The groups follow the data, whatever the delivery.

    :return: Groups of each manuscript (one or more), keyed by manuscript name.
    :rtype: dict[str, frozenset[str]]
    """
    names = library_names()
    sizes = Counter(library for libraries in names.values() for library in libraries)
    return {
        name: frozenset(
            {library if sizes[library] >= LIBRARY_MIN else OTHER_LIBRARIES for library in libraries}
            or {NO_LIBRARY}
        )
        for name, libraries in names.items()
    }


def library_groups() -> list[tuple[str, int]]:
    """List the groups of the library filter with their number of manuscripts.

    :return: ``(group, manuscripts)``, the largest groups first, then
        :data:`OTHER_LIBRARIES` and :data:`NO_LIBRARY`.
    :rtype: list[tuple[str, int]]
    """
    sizes = Counter(group for groups in manuscript_libraries().values() for group in groups)
    last = (OTHER_LIBRARIES, NO_LIBRARY)
    return sorted(
        sizes.items(),
        key=lambda item: (item[0] in last, last.index(item[0]) if item[0] in last else -item[1]),
    )


def read_filters() -> dict[str, Any]:
    """Read the filters of the home page for the current request.

    The query parameters set them and are then kept in the session (``reset`` clears
    them): ``status`` (``all``, ``todo`` or ``done``), ``library`` (the groups of
    :func:`library_groups` to show, all by default; ``filters=1`` tells that the form
    was sent, so that none checked can be told from not sent) and ``labeled`` (``1`` to
    show only the manuscripts with TIMEL labels, see :func:`labeled_manuscripts`).

    :return: ``status``, ``libraries`` (the groups shown, or None for all of them) and
        ``labeled`` (bool).
    :rtype: dict[str, Any]
    """
    if "reset" in request.args:
        session.pop("filters", None)
    elif "filters" in request.args:
        groups = [group for group, _ in library_groups()]
        chosen = [group for group in request.args.getlist("library") if group in groups]
        session["filters"] = {
            "status": request.args.get("status")
            if request.args.get("status") in ("todo", "done")
            else "all",
            "libraries": None if len(chosen) == len(groups) else chosen,
            "labeled": request.args.get("labeled") == "1",
        }
    return {"status": "all", "libraries": None, "labeled": False, **session.get("filters", {})}


def hidden_manuscripts() -> frozenset[str]:
    """Return the manuscripts hidden by the library and indexing filters of the home page.

    The flow from folio to folio ("Folio suivant à traiter") skips them too.

    :return: Names of the manuscripts of none of the libraries chosen, and of those without
        TIMEL labels when only the indexed ones are shown (none hidden by default).
    :rtype: frozenset[str]
    """
    filters = read_filters()
    hidden = set()
    if filters["libraries"] is not None:
        chosen = set(filters["libraries"])
        hidden |= {name for name, groups in manuscript_libraries().items() if not groups & chosen}
    if filters["labeled"]:
        hidden |= set(MANUSCRIPTS) - labeled_manuscripts()
    return frozenset(hidden)


def annotated_source_folios() -> set[str]:
    """Return the ids of the folios whose source image is annotated.

    The identifier of a source image is ``<SOURCE_IIIF>/<folio id><extension>`` (see
    :func:`source_images`), whatever the extension it was saved with.

    :return: Ids of the folios with an annotated source image.
    :rtype: set[str]
    """
    prefix = SOURCE_IIIF + "/"
    return {Path(image[len(prefix) :]).stem for image in ANNOTATIONS if image.startswith(prefix)}


@app.template_filter("num")
def format_number(n: int) -> str:
    """Format a count for the pages, with a narrow no-break space between thousands.

    A filter rather than a template macro: the home page formats tens of thousands of
    figures, and a filter is much faster to call.

    :param n: Count.
    :type n: int
    :return: The count, e.g. ``31\u202f960``.
    :rtype: str
    """
    return f"{n:,}".replace(",", "\u202f")


@app.template_filter("pct")
def format_share(n: float, total: float) -> str:
    """Format the share of a count in a total, as a percentage with one decimal.

    :param n: Count.
    :type n: float
    :param total: Total (the share is 0 when it is 0).
    :type total: float
    :return: The share, e.g. ``12,5 %``; a share that would round to 0 or 100 without
        being so is given as ``< 0,1 %`` or ``> 99,9 %``.
    :rtype: str
    """
    share = 100 * n / total if total else 0
    if 0 < share < 0.05:
        return "< 0,1 %"
    if 99.95 <= share < 100:
        return "> 99,9 %"
    return f"{share:.1f} %".replace(".", ",")


def wants_json() -> bool:
    """Tell whether the current request comes from the folio page's JavaScript.

    The script asks for JSON so that the page is updated in place; a plain form
    submission (without JavaScript) asks for HTML and gets a redirection.

    :return: True if JSON is the preferred response type.
    :rtype: bool
    """
    return request.accept_mimetypes.best == "application/json"


def get_item(manuscript: str, index: int) -> tuple[list[Json], Json]:
    """Get a folio entry, aborting with a 404 error if it does not exist.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param index: Position of the folio in the manuscript (0-based).
    :type index: int
    :return: All folio entries of the manuscript and the requested one.
    :rtype: tuple[list[Json], Json]
    :raises NotFound: If the manuscript or the folio does not exist.
    """
    items = MANUSCRIPTS.get(manuscript)
    if not items or not 0 <= index < len(items):
        abort(404)
    return items, items[index]


@app.before_request
def read_changed_files() -> None:
    """Read again the data files changed on disk (see :func:`refresh_data`).

    :return: None
    :rtype: None
    """
    refresh_data()


@app.before_request
def require_login() -> Response | None:
    """Send users who are not logged in to the login page.

    :return: Redirection to the login page, or None to go on with the request.
    :rtype: Response | None
    """
    if not session.get("logged_in") and request.endpoint not in ("login", "static"):
        return redirect(url_for("login"))
    return None


@app.after_request
def no_store(response: Response) -> Response:
    """Forbid keeping the pages in a cache, so that they always show the saved data.

    :param response: Response about to be sent.
    :type response: Response
    :return: The response, with ``Cache-Control: no-store`` for the HTML pages.
    :rtype: Response
    """
    if response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.after_request
def compress(response: Response) -> Response:
    """Compress HTML pages with gzip when the browser accepts it.

    The home page weighs about 1.4 MB of HTML (thousands of rows) but less than 60 KB once
    compressed, which makes a large difference on a remote connection. A response that is
    already encoded (e.g. by a reverse proxy) is left as is.

    :param response: Response about to be sent.
    :type response: Response
    :return: The response, compressed if possible.
    :rtype: Response
    """
    if (
        response.mimetype == "text/html"
        and not response.direct_passthrough
        and "Content-Encoding" not in response.headers
        and "gzip" in request.headers.get("Accept-Encoding", "")
    ):
        response.set_data(gzip.compress(response.get_data(), compresslevel=6))
        response.headers["Content-Encoding"] = "gzip"
        response.vary.add("Accept-Encoding")
    return response


@app.route("/login", methods=["GET", "POST"])
def login() -> str | Response:
    """Login page: check the submitted username and password.

    :return: Redirection to the home page once logged in, otherwise the rendered
        ``login.html`` page (with an error message after a failed attempt).
    :rtype: str | Response
    """
    error = None
    if request.method == "POST":
        if check_credentials(request.form.get("username", ""), request.form.get("password", "")):
            session["logged_in"] = True
            return redirect(url_for("index"))
        error = "Identifiant ou mot de passe incorrect."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout() -> Response:
    """Log out and go back to the login page.

    :return: Redirection to the login page.
    :rtype: Response
    """
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index() -> str:
    """Home page: progress of the review, filters and the list of manuscripts.

    A folio is done once nothing is left to do on it (see :func:`folio_status`); a
    manuscript is done once all its folios are. The filters (see :func:`read_filters`)
    keep the manuscripts of some digital libraries, and those left to do or done; the
    "Reprendre" button opens the first folio left to do among the libraries shown.

    The list of manuscripts is sent as compact rows of data that the browser draws by
    batches, so that the page shows at once even with thousands of manuscripts.

    :return: Rendered ``index.html`` page.
    :rtype: str
    """
    filters = read_filters()
    excluded = hidden_manuscripts()
    tagged = annotated_source_folios()
    flags = manuscript_flags()
    rows, totals, folios, folios_done, folios_linked, empty = [], Counter(), 0, 0, 0, 0
    for rank, (name, items) in enumerate(MANUSCRIPTS.items(), 1):
        if name in excluded:
            continue
        statuses = [folio_status(name, it, tagged) for it in items]
        done = sum(s["done"] for s in statuses)
        if filters["status"] != "all" and filters["status"] != (
            "done" if done == len(items) else "todo"
        ):
            continue
        counts = Counter(
            RESULTS.get((name, it["folio"]["id"], c["@id"]), "unresolved")
            for it in items
            for c in it["canvases"]
        )
        flag = flags.get(name, {})
        libraries = library_names()[name] or flag.get("libraries", ())
        no_candidates = sum(not it["canvases"] for it in items)
        linked = sum(s["valid"] > 0 for s in statuses)
        # Row of the list (see the script of index.html): name, libraries, folios,
        # folios done, pairs, valid pairs, not valid pairs, folios without candidate, flag,
        # folios linked, label of the manuscript, order number in the whole list.
        rows.append(
            [
                name,
                ", ".join(libraries),
                len(items),
                done,
                sum(counts.values()),
                counts["valid"],
                counts["not_valid"],
                no_candidates,
                "none" if flag.get("no_candidate") else "untested" if flag.get("untested") else "",
                linked,
                METADATA.get(name, {}).get("label", ""),
                rank,
            ]
        )
        folios_linked += linked
        totals += counts
        folios += len(items)
        folios_done += done
        empty += no_candidates
    first = next((name for name in MANUSCRIPTS if name not in excluded), None)
    pairs = sum(totals.values())
    return render_template(
        "index.html",
        rows=rows,
        todo=next_todo(first, exclude=excluded) if first else None,
        filters=filters,
        groups=library_groups(),
        labeled=len(labeled_manuscripts()),
        all_manuscripts=len(MANUSCRIPTS),
        folios=folios,
        folios_done=folios_done,
        folios_linked=folios_linked,
        empty=empty,
        pairs=pairs,
        checked=totals["valid"] + totals["not_valid"],
        totals=totals,
        verdicts=VERDICT_LABELS,
        slices=pie_slices(totals, pairs),
        annotations=annotation_stats(),
    )


@app.route("/<manuscript>/")
def manuscript(manuscript: str) -> Response:
    """Open a manuscript at its first folio left to do (its first folio if all are done).

    :param manuscript: Manuscript name.
    :type manuscript: str
    :return: Redirection to the folio page.
    :rtype: Response
    :raises NotFound: If the manuscript does not exist.
    """
    items = MANUSCRIPTS.get(manuscript) or abort(404)
    tagged = annotated_source_folios()
    index = next(
        (i for i, it in enumerate(items) if not folio_status(manuscript, it, tagged)["done"]), 0
    )
    return redirect(url_for("folio", manuscript=manuscript, index=index))


def status_payload(manuscript: str, item: Json) -> dict[str, Any]:
    """Build what the folio page needs to show what is left to do on a folio.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param item: Folio entry (``folio`` and ``canvases``).
    :type item: Json
    :return: ``status`` (see :func:`folio_status`) and ``status_html`` (the rendered
        ``_status.html`` block).
    :rtype: dict[str, Any]
    """
    status = folio_status(manuscript, item, annotated_source_folios())
    return {"status": status, "status_html": render_template("_status.html", status=status)}


@app.route("/<manuscript>/<int:index>")
def folio(manuscript: str, index: int) -> str:
    """Review page of a folio: the source image next to its candidate canvases.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param index: Position of the folio in the manuscript (0-based).
    :type index: int
    :return: Rendered ``folio.html`` page.
    :rtype: str
    :raises NotFound: If the manuscript or the folio does not exist.
    """
    items, item = get_item(manuscript, index)
    source = item["folio"]["id"]
    tagged = annotated_source_folios()
    # The identifier of the source image already annotated, if any, else the most likely.
    images = source_images(item["folio"])
    source_image = next((image for image in images if image in ANNOTATIONS), images[0])
    candidates = [
        {
            "id": c["@id"],
            "label": label(c),
            "tiles": target_tiles(c),
            "manifest": c.get("manifest_url"),
            "library": library_name(c.get("manifest_url") or c["@id"]),
            "score": match_score(c),
            "position": source_position(c),
            "verdict": RESULTS.get((manuscript, source, c["@id"])),
            "annotation": ANNOTATIONS.get(image_id(c)),
            "manual": c.get("manual", False),
        }
        for c in item["canvases"]
    ]
    comment = BOOKMARKS.get((manuscript, source))
    initials, text = split_comment(comment["note"]) if comment else ("", "")
    status = folio_status(manuscript, item, tagged)
    return render_template(
        "folio.html",
        manuscript=manuscript,
        index=index,
        count=len(items),
        folio=item["folio"],
        has_source=has_source_image(item),
        source_tiles=source_tiles(item["folio"]),
        source_image=source_image,
        source_annotation=ANNOTATIONS.get(source_image),
        candidates=candidates,
        comment={"initials": initials, "text": text, "timestamp": comment["timestamp"]}
        if comment
        else None,
        initials=initials or session.get("initials", ""),
        not_found=NOT_FOUND.get((manuscript, source)),
        status=status,
        folios=[
            {"label": it["folio"]["folio"], "done": folio_status(manuscript, it, tagged)["done"]}
            for it in items
        ],
        next_folio=next_todo(manuscript, index, hidden_manuscripts()),
        annotation_labels=ANNOTATION_LABELS,
        annotation_help=ANNOTATION_HELP,
        framing_labels=FRAMING_LABELS,
        match_frame=MATCH_FRAME,
        source_kinds=SOURCE_KINDS,
        manifests=manuscript_manifests(manuscript),
        no_candidate=manuscript_flags().get(manuscript, {}).get("no_candidate", False),
        metadata=METADATA.get(manuscript),
        labels=folio_labels(source),
    )


@app.post("/verify")
def verify() -> Response:
    """Save the verdict of one (source, target) pair sent by a folio page form.

    Expects the form fields ``manuscript``, ``index``, ``target`` and ``verification``.
    The page stays on the folio: the folio may still need kinds of image, a manual
    search or a comment.

    :return: For the page's JavaScript, JSON ``{"verdict": ..., "status": ...,
        "status_html": ...}`` (see :func:`status_payload`); otherwise a redirection to the
        folio page.
    :rtype: Response
    :raises NotFound: If the manuscript or the folio does not exist.
    :raises BadRequest: If a field is missing or the verdict or the target is invalid.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    target = request.form["target"]
    verdict = request.form["verification"]
    _, item = get_item(manuscript, index)
    if verdict not in VERDICTS or target not in {c["@id"] for c in item["canvases"]}:
        abort(400)
    key = (manuscript, item["folio"]["id"], target)
    with exclusive():
        RESULTS[key] = verdict
        append_result(key, verdict)
    if wants_json():
        return jsonify(verdict=verdict, **status_payload(manuscript, item))
    return redirect(url_for("folio", manuscript=manuscript, index=index))


@app.post("/bookmark")
def bookmark() -> Response:
    """Save or remove the comment of a folio, sent by a folio page form.

    Expects the form fields ``manuscript``, ``index``, ``action`` (``save`` or
    ``remove``) and, for ``save``, ``initials`` (of the author, kept in the session for
    the next comments) and ``comment``. The comment is saved as
    ``recette@<initials>=<text>`` in :data:`BOOKMARKS_TSV`, replacing the former one,
    and moves to the end of the list.

    :return: For the page's JavaScript, JSON ``{"comment": ...}`` with ``initials``,
        ``text`` and ``timestamp``, or null once removed; otherwise a redirection to the
        same folio page.
    :rtype: Response
    :raises NotFound: If the manuscript or the folio does not exist.
    :raises BadRequest: If a field is missing or invalid.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    action = request.form["action"]
    _, item = get_item(manuscript, index)
    initials = request.form.get("initials", "").strip()
    # Tabs and line breaks would split the TSV row: collapse whitespace.
    text = " ".join(request.form.get("comment", "").split())
    if action not in ("save", "remove") or (
        action == "save" and not (re.fullmatch(r"[^=@\s]{1,12}", initials) and text)
    ):
        abort(400)
    key = (manuscript, item["folio"]["id"])
    with exclusive():
        BOOKMARKS.pop(key, None)
        if action == "save":
            BOOKMARKS[key] = {
                "manuscript": manuscript,
                "source": key[1],
                "folio": item["folio"]["folio"],
                "note": f"recette@{initials}={text}",
                "timestamp": now(),
            }
        save_bookmarks()
    if action == "save":
        session["initials"] = initials
    saved = BOOKMARKS.get(key)
    comment = None
    if saved:
        author, body = split_comment(saved["note"])
        comment = {"initials": author, "text": body, "timestamp": saved["timestamp"]}
    if wants_json():
        return jsonify(comment=comment)
    return redirect(url_for("folio", manuscript=manuscript, index=index))


@app.post("/annotate")
def annotate() -> Response:
    """Save the kind of a source or candidate image (or remove it), sent by a folio page.

    Expects the form fields ``manuscript``, ``index``, ``annotation`` (one of
    :data:`ANNOTATION_LABELS` for a candidate, of :data:`SOURCE_KINDS` for the source
    image, or none to remove the annotation) and either ``target`` (candidate canvas) or
    ``image`` (identifier of the source image opened by the page, one of
    :func:`source_images`; an annotation saved under another identifier of the same
    source image is replaced). An image has one kind at most: if several are sent (form
    submitted without JavaScript), the one that differs from the saved kind wins. The
    annotation belongs to the image, so it is shared by all the folios that have this
    image.

    Giving a kind to a candidate without verdict also validates it on this folio (one
    click saved: only the valid candidates need a kind). A verdict already given is
    kept, so a candidate judged not valid stays so, and removing the kind keeps the
    verdict.

    :return: For the page's JavaScript, JSON ``{"annotation": ..., "verdict": ...,
        "status": ..., "status_html": ...}`` with the saved kind (null once removed) and,
        for a candidate, its verdict on this folio (null without verdict); otherwise a
        redirection to the same folio page.
    :rtype: Response
    :raises NotFound: If the manuscript or the folio does not exist.
    :raises BadRequest: If a field is missing, or the image or the kind is invalid.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    _, item = get_item(manuscript, index)
    pair = None
    if "target" in request.form:
        canvas = next((c for c in item["canvases"] if c["@id"] == request.form["target"]), None)
        keys = [image_id(canvas)] if canvas else []
        allowed = ANNOTATION_LABELS
        if canvas:
            pair = (manuscript, item["folio"]["id"], canvas["@id"])
    else:
        image = request.form.get("image")
        images = source_images(item["folio"])
        keys = [image, *(other for other in images if other != image)] if image in images else []
        allowed = SOURCE_KINDS
    kinds = [LEGACY_ANNOTATIONS.get(kind, kind) for kind in request.form.getlist("annotation")]
    if not keys or any(kind not in allowed for kind in kinds):
        abort(400)
    with exclusive():
        current = next((ANNOTATIONS[key] for key in keys if key in ANNOTATIONS), None)
        new = [kind for kind in kinds if kind != current]
        kind = new[-1] if new else (kinds[0] if kinds else None)
        for key in keys:
            ANNOTATIONS.pop(key, None)
        if kind:
            ANNOTATIONS[keys[0]] = kind
        save_annotations()
        if pair and kind and pair not in RESULTS:
            RESULTS[pair] = "valid"
            append_result(pair, "valid")
    if wants_json():
        verdict = RESULTS.get(pair) if pair else None
        return jsonify(annotation=kind, verdict=verdict, **status_payload(manuscript, item))
    return redirect(url_for("folio", manuscript=manuscript, index=index))


@app.post("/not_found")
def not_found() -> Response:
    """Declare that no view of a folio was found after a manual search, or cancel it.

    Expects the form fields ``manuscript``, ``index`` and ``action`` (``add`` or
    ``remove``). The folio is then done without a valid candidate: the image of the base
    Images will be kept. A folio with a valid candidate cannot be declared so.

    :return: For the page's JavaScript, JSON ``{"not_found": ..., "status": ...,
        "status_html": ...}`` with the saved row (null once cancelled); otherwise a
        redirection to the same folio page.
    :rtype: Response
    :raises NotFound: If the manuscript or the folio does not exist.
    :raises BadRequest: If a field is missing or the action is invalid.
    :raises Conflict: If the folio has a valid candidate.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    action = request.form["action"]
    _, item = get_item(manuscript, index)
    if action not in ("add", "remove"):
        abort(400)
    key = (manuscript, item["folio"]["id"])
    with exclusive():
        if action == "add":
            if folio_status(manuscript, item, set())["valid"]:
                abort(409)
            NOT_FOUND[key] = {
                "manuscript": manuscript,
                "source": key[1],
                "folio": item["folio"]["folio"],
                "timestamp": now(),
            }
        else:
            NOT_FOUND.pop(key, None)
        save_not_found()
    if wants_json():
        return jsonify(not_found=NOT_FOUND.get(key), **status_payload(manuscript, item))
    return redirect(url_for("folio", manuscript=manuscript, index=index))


def is_url(value: str) -> bool:
    """Tell whether a form value is a web address that can be saved.

    :param value: Value sent by a form.
    :type value: str
    :return: True for an http(s) URL without white space, of reasonable length.
    :rtype: bool
    """
    return (
        value.startswith(("http://", "https://"))
        and len(value) < 2000
        and not any(char.isspace() for char in value)
    )


@app.post("/manual")
def add_manual() -> Response:
    """Add to a folio a candidate found by hand in a IIIF manifest, as a valid pair.

    Expects the form fields ``manuscript``, ``index``, ``canvas`` and ``manifest`` (URLs),
    and the ``label``, ``image`` (IIIF image service), ``width`` and ``height`` of the
    canvas as read in the manifest by the page, and an optional ``annotation`` (kind of
    the image, see :data:`ANNOTATION_LABELS`). The candidate is saved in
    :data:`MANUAL_TSV`, the pair gets the verdict ``valid``, and the image its kind; a
    folio declared without any view found no longer is.

    :return: For the page's JavaScript, JSON ``{"canvas": ...}``; otherwise a redirection to
        the same folio page.
    :rtype: Response
    :raises NotFound: If the manuscript or the folio does not exist.
    :raises BadRequest: If a field is missing or invalid.
    :raises Conflict: If the canvas is already a candidate of the folio.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    _, item = get_item(manuscript, index)
    canvas, manifest = request.form["canvas"].strip(), request.form["manifest"].strip()
    image = request.form.get("image", "").strip()
    kind = LEGACY_ANNOTATIONS.get(
        request.form.get("annotation", ""), request.form.get("annotation", "")
    )
    sizes = [request.form.get(name, "").strip() for name in ("width", "height")]
    if (
        not is_url(canvas)
        or not is_url(manifest)
        or (image and not is_url(image))
        or (kind and kind not in ANNOTATION_LABELS)
        or any(size and not size.isdigit() for size in sizes)
    ):
        abort(400)
    key = (manuscript, item["folio"]["id"], canvas)
    with exclusive():
        if canvas in {c["@id"] for c in item["canvases"]}:
            abort(409)
        MANUAL[key] = {
            "manuscript": manuscript,
            "source": key[1],
            "canvas": canvas,
            "manifest": manifest,
            # Tabs and line breaks would split the TSV row: collapse whitespace.
            "label": " ".join(request.form.get("label", "").split())[:300],
            "image_iiif": image,
            "width": sizes[0],
            "height": sizes[1],
            "timestamp": now(),
        }
        save_manual()
        apply_manual()
        RESULTS[key] = "valid"
        append_result(key, "valid")
        if NOT_FOUND.pop(key[:2], None):
            save_not_found()
        if image and kind:
            ANNOTATIONS.pop(image, None)
            ANNOTATIONS[image] = kind
            save_annotations()
    if wants_json():
        return jsonify(canvas=canvas)
    return redirect(url_for("folio", manuscript=manuscript, index=index))


@app.post("/manual/remove")
def remove_manual() -> Response:
    """Remove a candidate added by hand to a folio.

    Expects the form fields ``manuscript``, ``index`` and ``canvas``. A row
    :data:`REMOVED` is appended to :data:`RESULTS_TSV`, so that the pair no longer has a
    verdict there either; its former verdicts stay as history, and the annotation of the
    image in its file.

    :return: Redirection to the same folio page.
    :rtype: Response
    :raises NotFound: If the folio does not exist or has no such candidate added by hand.
    """
    manuscript = request.form["manuscript"]
    index = request.form.get("index", -1, type=int)
    _, item = get_item(manuscript, index)
    key = (manuscript, item["folio"]["id"], request.form["canvas"])
    with exclusive():
        if MANUAL.pop(key, None) is None:
            abort(404)
        save_manual()
        apply_manual()
        RESULTS.pop(key, None)
        append_result(key, REMOVED, manual=True)
    return redirect(url_for("folio", manuscript=manuscript, index=index))


@app.route("/bookmarks")
def bookmarks() -> str:
    """Comments page: the folios with a comment, the most recent last.

    :return: Rendered ``bookmarks.html`` page.
    :rtype: str
    """
    rows = []
    for b in BOOKMARKS.values():
        initials, text = split_comment(b["note"])
        index = folio_index(b["manuscript"], b["source"])
        rows.append({**b, "index": index, "initials": initials, "text": text})
    return render_template("bookmarks.html", rows=rows)


def training_use(source_kind: str | None, kind: str | None, position: Json | None) -> str:
    """Tell how a validated view of a folio can serve the training dataset.

    Provisional rules, to be refined: with the box of the matching (see
    :func:`source_position`), the framing decides (same framing: as it is; wider view: to
    crop to the box of the source; partial view: its labels are uncertain). Without box
    (view added by hand, or found from its label only), the kinds of view decide (same
    kind: as it is; a larger view than the source, e.g. a whole folio for a detail: to
    crop; a smaller one, or a detail of a detail: partial; a kind missing: unknown).

    :param source_kind: Kind of view of the source image, or None.
    :type source_kind: str | None
    :param kind: Kind of view of the validated view, or None.
    :type kind: str | None
    :param position: Position of the source in the view (see :func:`source_position`), or
        None.
    :type position: Json | None
    :return: ``direct``, ``crop``, ``partial`` or ``unknown`` (see :data:`TRAINING_USES`).
    :rtype: str
    """
    if position:
        return {"same": "direct", "wider": "crop", "partial": "partial"}[position["framing"]]
    if not source_kind or not kind:
        return "unknown"
    if kind == "detail_zoom":
        return "partial"
    if kind == source_kind:
        return "direct"
    size = {"detail": 0, "plain": 1, "double_page": 2}
    return "crop" if size[kind] > size[source_kind] else "partial"


@app.route("/dataset")
def dataset() -> str:
    """Preview of the training dataset: the indexed folios and their validated views.

    The folios with TIMEL labels (see :func:`load_labels`) are counted with their
    validated views, sorted by use for the training (see :func:`training_use`), and their
    labels by coverage; the indexed images outside the delivery (manuscripts without IIIF
    digitisation, see :func:`load_outside_folios`) are counted and shown too. The query
    parameters filter the folios shown below, by pages of :data:`DATASET_PAGE_SIZE`:
    ``label`` (text in the name of a label), ``linked`` (``1``: with a validated view, the
    default; ``0``: in the delivery, without; ``out``: outside the delivery; ``all``),
    ``use`` (a use of :data:`TRAINING_USES` that one of their views has) and ``page``.

    :return: Rendered ``dataset.html`` page.
    :rtype: str
    """
    text = request.args.get("label", "").strip()
    linked = request.args.get("linked", "1")
    use = request.args.get("use", "")
    page = max(request.args.get("page", 1, type=int), 1)
    wanted = (
        {leaf for leaf, info in LABELS.items() if text.lower() in info["label"].lower()}
        if text
        else None
    )
    counts, all_labels, linked_labels, usable_labels = Counter(), Counter(), Counter(), Counter()
    shown = []
    for name, items in MANUSCRIPTS.items():
        for index, item in enumerate(items):
            source = item["folio"]["id"]
            leaves = FOLIO_LABELS.get(source)
            if not leaves:
                continue
            images = source_images(item["folio"])
            source_kind = next((ANNOTATIONS[i] for i in images if i in ANNOTATIONS), None)
            views = []
            for position, canvas in enumerate(item["canvases"]):
                if RESULTS.get((name, source, canvas["@id"])) != "valid":
                    continue
                kind = ANNOTATIONS.get(image_id(canvas))
                views.append(
                    {
                        "use": training_use(source_kind, kind, source_position(canvas)),
                        "kind": kind,
                        "position": position,
                        "label": label(canvas),
                        "thumbnails": target_thumbnails(canvas),
                    }
                )
            usable = any(v["use"] in ("direct", "crop") for v in views)
            counts["folios"] += 1
            counts["linked"] += bool(views)
            counts["usable"] += usable
            counts.update(v["use"] for v in views)
            all_labels.update(leaves)
            if views:
                linked_labels.update(leaves)
            if usable:
                usable_labels.update(leaves)
            if (
                (wanted is not None and not wanted.intersection(leaves))
                or linked == "out"
                or (linked == "1" and not views)
                or (linked == "0" and views)
                or (use and not any(v["use"] == use for v in views))
            ):
                continue
            shown.append(
                lambda name=name, index=index, item=item, kind=source_kind, views=views: {
                    "manuscript": name,
                    "index": index,
                    "folio": item["folio"]["folio"],
                    "metadata": METADATA.get(name, {}).get("label", ""),
                    "source": source_thumbnails(item["folio"]) if has_source_image(item) else [],
                    "source_kind": kind,
                    "views": views,
                    "outside": False,
                    "labels": [LABELS[leaf]["label"] for leaf in FOLIO_LABELS[item["folio"]["id"]]],
                }
            )
    # Indexed images outside the delivery: no validated view can exist for them.
    outside_labels = Counter()
    for folio, info in OUTSIDE_FOLIOS.items():
        leaves = FOLIO_LABELS[folio]
        counts["outside"] += 1
        all_labels.update(leaves)
        outside_labels.update(leaves)
        if (
            (wanted is not None and not wanted.intersection(leaves))
            or linked not in ("out", "all")
            or use
        ):
            continue
        shown.append(
            lambda info=info, leaves=leaves: {
                **info,
                "index": None,
                "source": source_thumbnails(info),
                "source_kind": None,
                "views": [],
                "outside": True,
                "labels": [LABELS[leaf]["label"] for leaf in leaves],
            }
        )
    pages = max((len(shown) + DATASET_PAGE_SIZE - 1) // DATASET_PAGE_SIZE, 1)
    page = min(page, pages)
    # Only the cards of the page are built (their thumbnails...).
    cards = [card() for card in shown[(page - 1) * DATASET_PAGE_SIZE : page * DATASET_PAGE_SIZE]]
    top = [
        {
            "label": LABELS[leaf]["label"],
            "path": " › ".join(LABELS[leaf]["path"]),
            "folios": n,
            "outside": outside_labels[leaf],
            "linked": linked_labels[leaf],
            "usable": usable_labels[leaf],
        }
        for leaf, n in all_labels.most_common(25)
    ]
    return render_template(
        "dataset.html",
        counts=counts,
        manuscripts=len(labeled_manuscripts()),
        outside_manuscripts=len({info["manuscript"] for info in OUTSIDE_FOLIOS.values()}),
        labels_total=len(all_labels),
        labels_linked=len(linked_labels),
        labels_usable=len(usable_labels),
        top=top,
        label_names=sorted({LABELS[leaf]["label"] for leaf in all_labels}, key=str.lower),
        uses=TRAINING_USES,
        kinds=ANNOTATION_LABELS,
        cards=cards,
        found=len(shown),
        page=page,
        pages=pages,
        args={"label": text, "linked": linked, "use": use},
    )


# Columns of the table of the validated links in the export (see export_archive()).
LINK_FIELDS = [
    "manuscript",
    "institution",
    "call_number",
    "title",
    "folio_id",
    "folio",
    "source_image",
    "source_kind",
    "canvas",
    "manifest",
    "library",
    "canvas_label",
    "image",
    "kind",
    "score",
    "framing",
    "source_visible",
    "training_use",
    "manual",
    "verdict_date",
]


def documentary_dataset() -> Json:
    """Gather the documentary dataset: every source image with its links and metadata.

    For each manuscript, its metadata (row of :data:`METADATA_CSV`), its known manifests
    and flags; for each of its folios, the source image, its kind of view, its TIMEL
    labels, its comment, whether it is done or declared without view; for each candidate,
    its verdict and date, kind of view, box and framing of the source, and, for a validated
    one, its use for the training (provisional rules, see :func:`training_use`). The
    links are the candidates with the verdict ``valid``.

    :return: ``generated`` (date), ``counts``, ``vocabulary`` (labels of the verdicts,
        kinds of view, framings and uses) and ``manuscripts``.
    :rtype: Json
    """
    rows = {}
    if METADATA_CSV.exists():
        with METADATA_CSV.open(newline="") as f:
            for r in csv.DictReader(f):
                rows[r["id"]] = {
                    k: ("" if v.strip() == "blank" else v.strip()) for k, v in r.items()
                }
    dates = {}
    with RESULTS_TSV.open(newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            dates[r["manuscript"], r["source"], r["target"]] = r["timestamp"]
    tagged = annotated_source_folios()
    counts = Counter()
    manuscripts = []
    for name, items in MANUSCRIPTS.items():
        folios = []
        for item in items:
            source = item["folio"]["id"]
            images = source_images(item["folio"]) if has_source_image(item) else []
            source_image = next(
                (i for i in images if i in ANNOTATIONS), images[0] if images else None
            )
            source_kind = ANNOTATIONS.get(source_image) if source_image else None
            comment = BOOKMARKS.get((name, source))
            initials, text = split_comment(comment["note"]) if comment else ("", "")
            candidates = []
            for canvas in item["canvases"]:
                key = (name, source, canvas["@id"])
                verdict = RESULTS.get(key)
                kind = ANNOTATIONS.get(image_id(canvas))
                position = source_position(canvas)
                match = canvas.get("matchResult") or {}
                candidates.append(
                    {
                        "canvas": canvas["@id"],
                        "manifest": canvas.get("manifest_url"),
                        "library": library_name(canvas.get("manifest_url") or canvas["@id"]),
                        "label": label(canvas),
                        "image": image_id(canvas),
                        "width": canvas.get("width"),
                        "height": canvas.get("height"),
                        "score": match.get("score"),
                        "inliers": match.get("inliers"),
                        "from_label_identification": match.get("from_label_identification"),
                        "bbox": position["bbox"] if position else None,
                        "source_visible": round(position["visible"], 3) if position else None,
                        "framing": position["framing"] if position else None,
                        "manual": bool(canvas.get("manual")),
                        "verdict": verdict,
                        "verdict_date": dates.get(key) if verdict else None,
                        "kind": kind,
                        "training_use": training_use(source_kind, kind, position)
                        if verdict == "valid"
                        else None,
                    }
                )
            status = folio_status(name, item, tagged)
            counts["folios"] += 1
            counts["candidates"] += len(candidates)
            counts["links"] += status["valid"]
            counts["folios_linked"] += status["valid"] > 0
            counts["folios_done"] += status["done"]
            counts["folios_not_found"] += status["not_found"]
            folios.append(
                {
                    "folio_id": source,
                    "folio": item["folio"]["folio"],
                    "alhoma_id": item["folio"].get("alhoma_id"),
                    "source_image": source_image,
                    "source_kind": source_kind,
                    "labels": [
                        {
                            "id": leaf,
                            "label": LABELS[leaf]["label"],
                            "path": list(LABELS[leaf]["path"]),
                        }
                        for leaf in FOLIO_LABELS.get(source, ())
                    ],
                    "comment": {"initials": initials, "text": text, "date": comment["timestamp"]}
                    if comment
                    else None,
                    "not_found": status["not_found"],
                    "done": status["done"],
                    "candidates": candidates,
                }
            )
        flags = manuscript_flags().get(name, {})
        counts["manuscripts"] += 1
        manuscripts.append(
            {
                "id": name,
                "metadata": rows.get(name, {}),
                "biblissima": METADATA.get(name, {}).get("links", []),
                "manifests": manuscript_manifests(name),
                "no_candidate": flags.get("no_candidate", False),
                "untested_manifests": flags.get("untested", []),
                "folios": folios,
            }
        )
    return {
        "generated": now(),
        "counts": counts,
        "vocabulary": {
            "verdicts": {k: v for k, v in VERDICT_LABELS.items() if k in VERDICTS},
            "kinds": ANNOTATION_LABELS,
            "framings": FRAMING_LABELS,
            "training_uses": TRAINING_USES,
        },
        "manuscripts": manuscripts,
    }


def export_archive() -> tuple[str, bytes]:
    """Build the ZIP archive of the documentary dataset (see :func:`documentary_dataset`).

    The data is gathered under the lock of the data files, so that it is consistent; the
    archive holds ``dataset.json`` (everything), ``links.csv`` (one row per validated
    link) and ``README.md`` (contents and figures).

    :return: The file name of the archive (with the date) and its content.
    :rtype: tuple[str, bytes]
    """
    with exclusive():
        data = documentary_dataset()
    links = io.StringIO()
    writer = csv.DictWriter(links, LINK_FIELDS, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for ms in data["manuscripts"]:
        meta = ms["metadata"]
        for folio in ms["folios"]:
            for c in folio["candidates"]:
                if c["verdict"] != "valid":
                    continue
                writer.writerow(
                    {
                        "manuscript": ms["id"],
                        "institution": meta.get("conservation_institution", ""),
                        "call_number": meta.get("call_number", ""),
                        "title": meta.get("title", ""),
                        "folio_id": folio["folio_id"],
                        "folio": folio["folio"],
                        "source_image": folio["source_image"] or "",
                        "source_kind": folio["source_kind"] or "",
                        "canvas": c["canvas"],
                        "manifest": c["manifest"] or "",
                        "library": c["library"],
                        "canvas_label": " ".join(c["label"].split()),
                        "image": c["image"],
                        "kind": c["kind"] or "",
                        "score": "" if c["score"] is None else c["score"],
                        "framing": c["framing"] or "",
                        "source_visible": ""
                        if c["source_visible"] is None
                        else c["source_visible"],
                        "training_use": c["training_use"] or "",
                        "manual": "true" if c["manual"] else "false",
                        "verdict_date": c["verdict_date"] or "",
                    }
                )
    counts = data["counts"]
    readme = f"""# Jeu de données documentaire — recette des appariements O.D.I.L

Export du {data["generated"]} (application de recette, École nationale des chartes – PSL).

## Contenu

- `dataset.json` : tout le jeu. Pour chaque manuscrit (`manuscripts`) : ses métadonnées
  (`metadata`, base Images et Biblissima), ses notices Biblissima, ses manifestes IIIF
  connus et ses folios. Pour chaque folio : son image source (identifiant IIIF), son type
  de vue, ses labels TIMEL, son commentaire, s'il est traité ou déclaré introuvable, et ses
  candidats. Pour chaque candidat : canvas, manifeste, image, score et position de la
  source (`bbox`, part visible, cadrage), verdict et date, type de vue et, pour une vue
  validée, son utilisation pour l'entraînement (règles provisoires). Les **liages** sont
  les candidats au verdict `valid`. Les libellés des codes sont dans `vocabulary`.
- `links.csv` : un liage validé par ligne (tabulations), avec le manuscrit, le folio,
  l'image source et la vue.

## Chiffres

- {counts["manuscripts"]} manuscrits, {counts["folios"]} folios, {counts["candidates"]} candidats
- {counts["links"]} liages validés ; {counts["folios_linked"]} folios liés
- {counts["folios_done"]} folios traités, {counts["folios_not_found"]} déclarés introuvables
"""
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("dataset.json", json.dumps(data, ensure_ascii=False))
        z.writestr("links.csv", links.getvalue())
        z.writestr("README.md", readme)
    name = f"odil_jeu_documentaire_{data['generated'][:10]}.zip"
    return name, archive.getvalue()


@app.route("/export")
def export() -> Response:
    """Download the documentary dataset, as a ZIP archive (see :func:`export_archive`).

    :return: The archive, as an attachment.
    :rtype: Response
    """
    name, content = export_archive()
    return send_file(
        io.BytesIO(content), mimetype="application/zip", as_attachment=True, download_name=name
    )


@app.route("/rejected")
def rejected() -> str:
    """Mosaic of the pairs with a score checked as not valid, the highest scores first.

    Each tile shows the source image next to the candidate and links to the folio page,
    on that candidate.

    :return: Rendered ``rejected.html`` page.
    :rtype: str
    """
    tiles = []
    for name, items in MANUSCRIPTS.items():
        for index, item in enumerate(items):
            for position, canvas in enumerate(item["canvases"]):
                score = match_score(canvas)
                key = (name, item["folio"]["id"], canvas["@id"])
                if score is None or RESULTS.get(key) != "not_valid":
                    continue
                tiles.append(
                    {
                        "manuscript": name,
                        "index": index,
                        "position": position,
                        "folio": item["folio"]["folio"],
                        "label": label(canvas),
                        "score": score,
                        "source": source_thumbnails(item["folio"]),
                        "target": target_thumbnails(canvas),
                    }
                )
    tiles.sort(key=lambda tile: tile["score"], reverse=True)
    return render_template("rejected.html", tiles=tiles)


@app.route("/<manuscript>/<int:index>/<int:position>/mirador")
def mirador(manuscript: str, index: int, position: int) -> str:
    """Mirador viewer on the IIIF manifest of a candidate, opened at its canvas.

    The whole digitised manuscript can then be leafed through, starting from the page
    matched with the source image.

    :param manuscript: Manuscript name.
    :type manuscript: str
    :param index: Position of the folio in the manuscript (0-based).
    :type index: int
    :param position: Position of the candidate among the candidates of the folio.
    :type position: int
    :return: Rendered ``mirador.html`` page.
    :rtype: str
    :raises NotFound: If the folio or the candidate does not exist, or if the candidate
        has no manifest.
    """
    _, item = get_item(manuscript, index)
    if not 0 <= position < len(item["canvases"]):
        abort(404)
    canvas = item["canvases"][position]
    if not canvas.get("manifest_url"):
        abort(404)
    return render_template(
        "mirador.html",
        manifest=canvas["manifest_url"],
        canvas=canvas["@id"],
        title=f"{manuscript} — {item['folio']['folio']} — {label(canvas)}",
    )


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)
