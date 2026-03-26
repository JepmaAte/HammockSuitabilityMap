#!/usr/bin/env python3
"""Leafmap-based interactive launcher for hammock suitability analysis.

Run this file in the VS Code Python Interactive window.
The Leafmap widget renders there, and the Analyze button calls
`generate_suitability.analyze_bbox()` for the selected rectangle.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import ipywidgets as widgets
import leafmap
from IPython import get_ipython
from IPython.display import display

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from generate_suitability import analyze_bbox


DEFAULT_BBOX_PATH = Path("outputs") / "last_bbox.geojson"


def has_widget_runtime() -> bool:
    """Return True when running inside an IPython kernel capable of rendering widgets."""
    shell = get_ipython()
    return shell is not None and hasattr(shell, "kernel")


def ensure_widget_runtime() -> None:
    """Require an IPython widget-capable runtime such as the VS Code Interactive window."""
    if not has_widget_runtime():
        raise RuntimeError(
            "Leafmap inline rendering requires the VS Code Python Interactive window or another IPython kernel. "
            "Running this file in a plain terminal cannot display the interactive map."
        )


def print_vscode_instructions() -> None:
    """Print the minimal steps required to run the map in VS Code."""
    print("Leafmap interactive mode is ready.")
    print("Use 'Run Current File in Python Interactive Window' in VS Code.")
    print("Then draw a rectangle and click 'Run Analysis' to call generate_suitability.")


def extract_bbox(map_widget: leafmap.Map) -> dict[str, float]:
    """Extract the latest drawn rectangle from the map as a bbox dict."""
    features = list(map_widget.draw_features or [])
    if not features:
        raise ValueError("Draw a rectangle on the map first.")

    geometry = features[-1].get("geometry", {})
    if geometry.get("type") != "Polygon":
        raise ValueError("The latest drawn feature is not a rectangle.")

    coordinates = geometry["coordinates"][0]
    lons = [coord[0] for coord in coordinates]
    lats = [coord[1] for coord in coordinates]
    return {
        "north": max(lats),
        "south": min(lats),
        "east": max(lons),
        "west": min(lons),
    }


def save_bbox_geojson(map_widget: leafmap.Map, output_path: Path = DEFAULT_BBOX_PATH) -> dict[str, float]:
    """Persist the latest drawn rectangle as GeoJSON and return the bbox."""
    bbox = extract_bbox(map_widget)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    map_widget.save_draw_features(str(output_path))
    return bbox


def create_map() -> leafmap.Map:
    """Create the Leafmap widget used for bbox selection."""
    map_widget = leafmap.Map(center=[52.1326, 5.2913], zoom=8, height="700px")
    return map_widget


def launch_interactive_map() -> widgets.VBox:
    """Build and display the inline Leafmap interface."""
    map_widget = create_map()
    status = widgets.HTML("<b>Status:</b> draw a rectangle, then click Print BBox or Run Analysis.")
    output = widgets.Output(layout={"border": "1px solid #d0d7de", "padding": "8px"})
    print_button = widgets.Button(description="Print BBox", button_style="info")
    analyze_button = widgets.Button(description="Run Analysis", button_style="success")
    save_button = widgets.Button(description="Save BBox GeoJSON")

    def handle_print(_):
        with output:
            output.clear_output()
            try:
                bbox = extract_bbox(map_widget)
                print(json.dumps(bbox, indent=2))
                status.value = "<b>Status:</b> bounding box captured successfully."
            except Exception as exc:
                print(f"Error: {exc}")
                status.value = f"<b>Status:</b> {exc}"

    def handle_save(_):
        with output:
            output.clear_output()
            try:
                bbox = save_bbox_geojson(map_widget)
                print(json.dumps({"bbox": bbox, "geojson": str(DEFAULT_BBOX_PATH)}, indent=2))
                status.value = f"<b>Status:</b> bbox saved to {DEFAULT_BBOX_PATH}."
            except Exception as exc:
                print(f"Error: {exc}")
                status.value = f"<b>Status:</b> {exc}"

    def handle_analyze(_):
        with output:
            output.clear_output()
            try:
                bbox = save_bbox_geojson(map_widget)
                result = analyze_bbox(bbox)
                print(json.dumps(result, indent=2))
                status.value = "<b>Status:</b> suitability analysis finished."
            except Exception as exc:
                print(f"Error: {exc}")
                status.value = f"<b>Status:</b> {exc}"

    print_button.on_click(handle_print)
    save_button.on_click(handle_save)
    analyze_button.on_click(handle_analyze)

    controls = widgets.HBox([print_button, save_button, analyze_button])
    interface = widgets.VBox([status, controls, map_widget, output])
    display(interface)
    return interface


def main() -> widgets.VBox:
    """Launch the inline interactive UI in a compatible editor."""
    project_root = Path(__file__).resolve().parent.parent
    os.chdir(project_root)
    ensure_widget_runtime()
    print_vscode_instructions()
    return launch_interactive_map()


# %%
# Imports and helper functions for the VS Code Interactive window.


# %%
# Run this cell in the VS Code Interactive window to launch the Leafmap UI.
def launch_in_interactive_window() -> widgets.VBox:
    return main()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error starting interactive mode: {exc}")
        print("Install dependencies with: pip install -r requirements.txt")
        sys.exit(1)