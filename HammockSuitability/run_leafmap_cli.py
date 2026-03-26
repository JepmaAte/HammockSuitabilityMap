#!/usr/bin/env python3
"""
Leafmap-based Hammock Suitability Launcher (non-localhost)

This script accepts a bounding box, runs the existing suitability logic, and
saves an interactive map to an HTML file (no Flask server required).
"""
import os
import sys
import time
import webbrowser
from pathlib import Path

try:
    import leafmap
except ImportError:
    print("❌ leafmap is not installed. Install it with: pip install leafmap")
    sys.exit(1)


def get_bbox_from_args(args):
    if args.north is not None and args.south is not None and args.east is not None and args.west is not None:
        north, south, east, west = args.north, args.south, args.east, args.west
    else:
        print("\nEnter bounding box coordinates (decimal degrees):")
        north = float(input("  North latitude: ").strip())
        south = float(input("  South latitude: ").strip())
        east = float(input("  East longitude: ").strip())
        west = float(input("  West longitude: ").strip())

    if north <= south:
        raise ValueError("North must be > South")
    if east <= west:
        raise ValueError("East must be > West")

    return north, south, east, west


def run_suitability(north, south, east, west):
    from scripts.interactive_suitability import run_analysis_async

    bounds = {"north": north, "south": south, "east": east, "west": west}
    print("\nRunning suitability analysis (this may take minutes)...")
    result_path = run_analysis_async(bounds)

    print(f"✔ Analysis complete: {result_path}")

    return result_path


def write_leafmap(north, south, east, west, output_html=None, save_html=True):
    m = leafmap.Map(center=[(north + south) / 2, (east + west) / 2], zoom=11)
    m.add_basemap("OpenStreetMap")

    # Add bbox as GeoJSON feature (rectangle)
    from shapely.geometry import box
    bbox_geom = box(west, south, east, north)
    bbox_feature = {
        "type": "Feature",
        "geometry": bbox_geom.__geo_interface__,
        "properties": {
            "name": "selected area",
            "fillColor": "blue",
            "fillOpacity": 0.15,
            "weight": 2,
            "color": "blue"
        }
    }

    m.add_geojson({"type": "FeatureCollection", "features": [bbox_feature]}, layer_name="Selection")

    m.add_text(
        text=f"BBox: N={north}, S={south}, E={east}, W={west}",
        location=[south + (north - south) * 0.05, west + (east - west) * 0.02],
        font_size=12,
        font_color="black",
        background_color="white",
    )

    # Show in interactive environment (or if leafmap supports it)
    try:
        if hasattr(m, "show"):
            m.show()
    except Exception:
        pass

    if save_html:
        if output_html is None:
            raise ValueError("output_html is required when save_html=True")
        m.to_html(output_html)
        print(f"✔ Leafmap HTML saved to: {output_html}")

        try:
            webbrowser.open_new_tab(Path(output_html).resolve().as_uri())
            print("✔ Opened map in default browser")
        except Exception as e:
            print(f"⚠️ Could not open browser automatically: {e}")
    else:
        print("✔ Map displayed (HTML save skipped)")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Leafmap-based hammock suitability (no localhost)")
    parser.add_argument("--north", type=float, help="North latitude")
    parser.add_argument("--south", type=float, help="South latitude")
    parser.add_argument("--east", type=float, help="East longitude")
    parser.add_argument("--west", type=float, help="West longitude")
    parser.add_argument("--no-html", action="store_true", help="Show map via leafmap only; do not save HTML")
    args = parser.parse_args()

    try:
        north, south, east, west = get_bbox_from_args(args)
    except Exception as e:
        print(f"❌ Input error: {e}")
        sys.exit(1)

    try:
        result_file = run_suitability(north, south, east, west)
    except Exception as e:
        print(f"❌ Suitability pipeline failed: {e}")
        sys.exit(1)

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    flags_no_html = False
    if hasattr(args, "no_html") and args.no_html:
        flags_no_html = True

    if flags_no_html:
        write_leafmap(north, south, east, west, save_html=False)
        print("\nDone. Map is shown via leafmap, no HTML file was written.")
    else:
        html_file = out_dir / f"leafmap_bbox_{int(time.time())}.html"
        write_leafmap(north, south, east, west, str(html_file), save_html=True)
        print("\nDone. Open the HTML file in your browser (no localhost server needed).")