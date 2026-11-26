#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Export the documentary dataset of the review to a ZIP archive.

The archive is the one of the "Export documentaire" button of the app (see
``export_archive()`` in ``app.py``): ``dataset.json`` (every source image with its links
and metadata), ``links.csv`` (one row per validated link) and ``README.md``. It is built
from the data of the app (``manuscript_folios/``, ``metadata/``, ``gt_labels/`` and
``storage/``), which the app reads when imported.

Usage::

    uv run python export_dataset.py                  # odil_jeu_documentaire_<date>.zip
    uv run python export_dataset.py chemin/archive.zip
"""

import sys
from pathlib import Path

import app


def main() -> None:
    """Write the archive to the path given, or to the current directory.

    :return: None
    :rtype: None
    """
    name, content = app.export_archive()
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(name)
    path.write_bytes(content)
    print(f"{path} : {len(content) / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()
