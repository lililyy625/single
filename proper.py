#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NewtonRing CLI Entry

P0: This main.py calls `src/pipeline.py::run_pipeline`, so CLI and Streamlit share one core workflow.

Examples:
  python NewtonRing/main.py --image NewtonRing/data/raw/sample.jpg
  python NewtonRing/main.py --image NewtonRing/data/raw/sample.jpg --config NewtonRing/config.yaml --outdir NewtonRing/output
  python NewtonRing/main.py --image NewtonRing/data/raw/sample.jpg --reference-R 1200
  python NewtonRing/main.py --image NewtonRing/data/raw/sample.jpg --no-report
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))  

from src.utils import setup_logger, ensure_dir, get_timestamp  

Import os

import argparse
import logging
from pathlib import Path
from typing import Any, Dict

import yaml

from src.utils import setup_logger, ensure_dir, get_timestamp
from src.pipeline import run_pipeline


def load_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="NewtonRing auto measurement (image -> rings -> fit -> report).")
    ap.add_argument("--image", type=str, required=True, help="Input image path (jpg/png/bmp).")
    ap.add_argument("--config", type=str, default="config.yaml", help="Config yaml path.")
    ap.add_argument("--outdir", type=str, default="output", help="Output directory.")
    ap.add_argument("--no-report", action="store_true", help="Do not generate Word/PDF report.")
    ap.add_argument("--debug", action="store_true", help="Enable debug logging.")
    ap.add_argument("--reference-R", type=float, default=None, help="Reference curvature radius R (mm) for error analysis.")
    ap.add_argument("--ring-mode", type=str, default=None, choices=["dark", "bright"],
                    help="Ring detection mode: dark (default) or bright.")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(Path(args.config))

    outdir = Path(args.outdir)
    ensure_dir(str(outdir))
    ts = get_timestamp()

    # logging (keep original behavior)
    log_dir = Path(cfg.get("logging", {}).get("log_dir", "output/logs"))
    ensure_dir(str(log_dir))
    log_file = None
    if cfg.get("logging", {}).get("save_to_file", True):
        log_file = str(log_dir / f"run_{ts}.log")

    level_name = "DEBUG" if args.debug else str(cfg.get("logging", {}).get("level", "INFO"))
    level = getattr(logging, level_name.upper(), logging.INFO)
    logger = setup_logger("NewtonRing", log_file=log_file, level=level)

    image_path = Path(args.image)
    if not image_path.exists():
        logger.error("Image not found: %s", image_path)
        return 2

    # P0: unified pipeline call
    result = run_pipeline(
        image_path=str(image_path),
        cfg=cfg,
        outdir=str(outdir),
        basename=image_path.stem,
        ring_mode=args.ring_mode,          # may be None -> pipeline falls back to cfg/default
        generate_report=(not args.no_report),
        reference_R_mm=args.reference_R,
        write_runtime_config=True,
        logger=logger,
    )

    if not result.get("success", False):
        logger.error("Pipeline failed at %s: %s",
                     result.get("stage", "unknown"),
                     (result.get("det", {}) or {}).get("message", result.get("message", "unknown")))
        return 3

    fit = result.get("fit", {}) or {}
    logger.info("Fit result: method=%s, slope=%.6f mm^2/idx, R=%.3f mm, R^2=%.4f",
                fit.get("method", "ols"),
                float(fit.get("slope", 0.0)),
                float(fit.get("R_mm", 0.0)),
                float(fit.get("r_squared", 0.0)))

    # P1: quality tips (optional)
    tips = result.get("tips", []) or []
    for t in tips:
        logger.info("[TIP][%s] %s: %s",
                    str(t.get("level", "info")).upper(),
                    t.get("title", ""),
                    t.get("detail", ""))

    if not args.no_report:
        if result.get("report_docx"):
            logger.info("Word report saved: %s", result["report_docx"])
        if result.get("report_pdf"):
            logger.info("PDF report saved: %s", result["report_pdf"])

    logger.info("Outputs directory: %s", result.get("outdir", str(outdir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())