# -*- coding: utf-8 -*-
"""WP REST credentials for olsi.co.il - NO secrets in this file (the repo is PUBLIC).

Order:
  1. env OLSI_WP_USER + OLSI_WP_APPPW   (each person's own WP user + application password)
  2. ~/.olsi_wp.json  {"user": "...", "apppw": "..."}
  3. _wp/wp_auth.py   (gitignored, exists only on Ziv's machine)
"""
import json, os, sys

USER = os.environ.get("OLSI_WP_USER")
APPPW = os.environ.get("OLSI_WP_APPPW")

if not (USER and APPPW):
    p = os.path.join(os.path.expanduser("~"), ".olsi_wp.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        USER, APPPW = d.get("user"), d.get("apppw")

if not (USER and APPPW):
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wp_auth import USER, APPPW  # noqa: F401
    except ImportError:
        raise SystemExit(
            "Missing WP credentials: set OLSI_WP_USER and OLSI_WP_APPPW "
            "(your own WP user + application password), or create ~/.olsi_wp.json. See CLAUDE.md.")
