"""Download and clip the LGN (Landelijk Grondgebruik Nederland) raster for Utrecht.

This script fetches the LGN WMS layer from PDOK, clips it to a fixed bounding box
covering the province of Utrecht (EPSG:28992), and writes a GeoTIFF output.

Usage:
    python run_pipeline.py --workdir ../

Requirements:
    rasterio, requests
"""

import argparse
import logging
from pathlib import Path

import rasterio

# Silence rasterio warnings for invalid projections, etc.
import warnings
warnings.filterwarnings("ignore")

# Constants
CRS_RD = "EPSG:28992"


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )


def get_utrecht_bounds() -> tuple:
    """Return a fixed bounding box for Utrecht province in EPSG:28992.

    The values are an approximation and include a small buffer.
    """
    return (110000, 440000, 170000, 490000)




def clip_lgn_to_bounds(src_path: Path, bounds: tuple, out_path: Path) -> Path:
    """Clip the LGN raster to the given bounds and save as a new GeoTIFF."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        logging.info("Using cached clipped LGN raster: %s", out_path)
        return out_path

    with rasterio.open(src_path) as src:
        # Get the window for the bounds
        window = src.window(*bounds)
        # Read the data in the window
        data = src.read(1, window=window)
        # Update transform for the clipped raster
        transform = src.window_transform(window)

        profile = src.profile.copy()
        profile.update({
            "height": data.shape[0],
            "width": data.shape[1],
            "transform": transform,
            "compress": "lzw",
            "tiled": True,
            "blockxsize": 256,
            "blockysize": 256,
        })

        with rasterio.open(out_path, "w", **profile) as dst:
            dst.write(data, 1)

    return out_path




def run_pipeline(base_dir: Path):
    base_dir = Path(base_dir).resolve()
    data_dir = base_dir / "data"
    outputs_dir = base_dir / "outputs"
    data_dir.mkdir(exist_ok=True, parents=True)
    outputs_dir.mkdir(exist_ok=True, parents=True)

    bounds = get_utrecht_bounds()

    # Load the full LGN raster and clip to Utrecht
    lgn_full_path = data_dir / "LGN2024" / "LGN2024.tif"
    lgn_path = data_dir / "lgn_utrecht.tif"
    clip_lgn_to_bounds(lgn_full_path, bounds, lgn_path)

    # Copy to outputs for easy access / future processing
    out_path = outputs_dir / "lgn_utrecht.tif"
    with rasterio.open(lgn_path) as src:
        logging.info("LGN raster loaded: %s (shape=%s, crs=%s)", lgn_path, src.shape, src.crs)
        out_profile = src.profile.copy()
        out_profile.update({"compress": "lzw", "tiled": True, "blockxsize": 256, "blockysize": 256})
        with rasterio.open(out_path, "w", **out_profile) as dst:
            dst.write(src.read())

    logging.info("Pipeline complete. Outputs: %s", out_path)


def parse_args():
    parser = argparse.ArgumentParser(description="Download LGN land-use raster for Utrecht (NL)")
    parser.add_argument(
        "--workdir",
        type=str,
        default=".",
        help="Root directory for project data/outputs",
    )
    return parser.parse_args()


if __name__ == "__main__":
    setup_logging()
    args = parse_args()
    run_pipeline(Path(args.workdir))
