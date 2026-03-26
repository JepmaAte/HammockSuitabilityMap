"""
Interactive Hammock Suitability Analysis

This module provides a web-based interface for running hammock suitability analysis
on custom bounding boxes selected interactively on a Leaflet map.
"""

import os
import sys
import json
import tempfile
import shutil
from pathlib import Path
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer
import time
import threading

# Flask imports
from flask import Flask, request, jsonify, send_file, render_template_string

# Add the scripts directory to the path
sys.path.append(str(Path(__file__).parent))

from generate_suitability import (
    main as run_suitability_analysis,
    WEIGHTS, ROAD_DISTANCE_THRESHOLD, QUIET_ROAD_DISTANCE_THRESHOLD,
    URBAN_DISTANCE_THRESHOLD, WATER_DISTANCE_THRESHOLD,
    ANWB_DISTANCE_THRESHOLD, POPULATION_DENSITY_THRESHOLD, TARGET_RESOLUTION
)

# ============================================================================
# FLASK WEB APPLICATION
# ============================================================================

app = Flask(__name__)

# Global variables for analysis state
analysis_status = {"running": False, "progress": "", "result": None, "error": None}
temp_dirs = []  # Keep track of temp directories for cleanup

# HTML template with Leaflet.js
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Hammock Suitability Map Generator</title>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.js"></script>
    <link rel="stylesheet" href="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.css" />
    <style>
        body { margin: 0; padding: 0; font-family: Arial, sans-serif; }
        #map { height: 70vh; width: 100%; }
        .controls { padding: 10px; background: #f5f5f5; border-bottom: 1px solid #ddd; }
        .status { padding: 10px; background: #e8f4fd; border-bottom: 1px solid #ddd; }
        .results { padding: 10px; max-height: 20vh; overflow-y: auto; }
        button { padding: 8px 16px; margin: 5px; cursor: pointer; }
        .bbox-info { background: #fff3cd; padding: 5px; margin: 5px 0; border-radius: 3px; }
        .error { color: red; }
        .success { color: green; }
    </style>
</head>
<body>
    <div class="controls">
        <h2>Hammock Suitability Analysis</h2>
        <p>Draw a rectangle on the map to select an area for analysis. The system will compute suitability scores for the selected region.</p>
        <button onclick="clearAll()">Clear Selection</button>
        <button onclick="runAnalysis()" id="analyzeBtn">Run Analysis</button>
        <button onclick="downloadResult()" id="downloadBtn" style="display:none;">Download Result</button>
    </div>

    <div class="status" id="status">
        <div id="statusText">Ready to analyze. Draw a bounding box on the map.</div>
        <div id="progress" style="display:none;">
            <progress id="progressBar" value="0" max="100"></progress>
            <span id="progressText">Initializing...</span>
        </div>
    </div>

    <div id="map"></div>

    <div class="results" id="results">
        <h3>Analysis Results</h3>
        <div id="bboxInfo"></div>
        <div id="analysisOutput"></div>
    </div>

    <script>
        // Initialize map centered on Netherlands
        var map = L.map('map').setView([52.1326, 5.2913], 8);

        // Add OpenStreetMap tiles
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '© OpenStreetMap contributors',
            maxZoom: 18,
        }).addTo(map);

        // Initialize draw control
        var drawnItems = new L.FeatureGroup();
        map.addLayer(drawnItems);

        var drawControl = new L.Control.Draw({
            draw: {
                polygon: false,
                marker: false,
                circle: false,
                circlemarker: false,
                polyline: false,
                rectangle: true
            },
            edit: {
                featureGroup: drawnItems,
                remove: true,
                edit: false
            }
        });
        map.addControl(drawControl);

        var currentBounds = null;

        // Handle draw events
        map.on('draw:created', function (e) {
            var layer = e.layer;
            drawnItems.addLayer(layer);

            // Get bounds
            var bounds = layer.getBounds();
            currentBounds = {
                north: bounds.getNorth(),
                south: bounds.getSouth(),
                east: bounds.getEast(),
                west: bounds.getWest()
            };

            updateBboxInfo();
            document.getElementById('analyzeBtn').disabled = false;
        });

        map.on('draw:deleted', function (e) {
            currentBounds = null;
            updateBboxInfo();
            document.getElementById('analyzeBtn').disabled = true;
            document.getElementById('downloadBtn').style.display = 'none';
        });

        function updateBboxInfo() {
            var info = document.getElementById('bboxInfo');
            if (currentBounds) {
                var width = Math.abs(currentBounds.east - currentBounds.west);
                var height = Math.abs(currentBounds.north - currentBounds.south);
                var area = width * height;
                info.innerHTML = `
                    <div class="bbox-info">
                        <strong>Selected Area:</strong><br>
                        North: ${currentBounds.north.toFixed(4)}<br>
                        South: ${currentBounds.south.toFixed(4)}<br>
                        East: ${currentBounds.east.toFixed(4)}<br>
                        West: ${currentBounds.west.toFixed(4)}<br>
                        Size: ${(width * 111).toFixed(1)}km × ${(height * 111).toFixed(1)}km (${area.toFixed(2)}°²)
                    </div>
                `;
            } else {
                info.innerHTML = '<div class="bbox-info">No area selected</div>';
            }
        }

        function clearAll() {
            drawnItems.clearLayers();
            currentBounds = null;
            updateBboxInfo();
            document.getElementById('analyzeBtn').disabled = true;
            document.getElementById('downloadBtn').style.display = 'none';
            document.getElementById('analysisOutput').innerHTML = '';
            document.getElementById('statusText').innerHTML = 'Ready to analyze. Draw a bounding box on the map.';
        }

        function runAnalysis() {
            if (!currentBounds) {
                alert('Please draw a bounding box first!');
                return;
            }

            document.getElementById('analyzeBtn').disabled = true;
            document.getElementById('statusText').innerHTML = 'Starting analysis...';
            document.getElementById('progress').style.display = 'block';

            fetch('/analyze', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(currentBounds)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    document.getElementById('statusText').innerHTML = 'Analysis completed successfully!';
                    document.getElementById('downloadBtn').style.display = 'inline-block';
                    document.getElementById('analysisOutput').innerHTML = data.output;
                } else {
                    document.getElementById('statusText').innerHTML = '<span class="error">Analysis failed: ' + data.error + '</span>';
                    document.getElementById('analysisOutput').innerHTML = data.output || '';
                }
                document.getElementById('progress').style.display = 'none';
                document.getElementById('analyzeBtn').disabled = false;
            })
            .catch(error => {
                document.getElementById('statusText').innerHTML = '<span class="error">Error: ' + error.message + '</span>';
                document.getElementById('progress').style.display = 'none';
                document.getElementById('analyzeBtn').disabled = false;
            });
        }

        function downloadResult() {
            window.open('/download', '_blank');
        }

        // Update progress periodically
        setInterval(function() {
            if (document.getElementById('progress').style.display !== 'none') {
                fetch('/status')
                .then(response => response.json())
                .then(data => {
                    if (data.progress !== undefined) {
                        document.getElementById('progressBar').value = data.progress;
                        document.getElementById('progressText').innerHTML = data.status;
                    }
                });
            }
        }, 1000);
    </script>
</body>
</html>
"""

# ============================================================================
# ANALYSIS FUNCTIONS
# ============================================================================

def run_analysis_async(bounds):
    """Run suitability analysis in a separate thread."""
    global analysis_status

    try:
        analysis_status["running"] = True
        analysis_status["progress"] = 0
        analysis_status["result"] = None
        analysis_status["error"] = None

        lat_min, lat_max = bounds['south'], bounds['north']
        lon_min, lon_max = bounds['west'], bounds['east']

        # Convert to RD (EPSG:28992) properly
        transformer = Transformer.from_crs('EPSG:4326', 'EPSG:28992', always_xy=True)
        rd_minx, rd_miny = transformer.transform(lon_min, lat_min)
        rd_maxx, rd_maxy = transformer.transform(lon_max, lat_max)

        if rd_minx > rd_maxx:
            rd_minx, rd_maxx = rd_maxx, rd_minx
        if rd_miny > rd_maxy:
            rd_miny, rd_maxy = rd_maxy, rd_miny

        analysis_status["status"] = f"Processing area: {rd_minx:.0f}-{rd_maxx:.0f}E, {rd_miny:.0f}-{rd_maxy:.0f}N"

        # Use the temp folder for intermediate files
        temp_dir = Path('temp')
        temp_dir.mkdir(exist_ok=True)
        analysis_temp_dir = temp_dir / f"analysis_{int(time.time())}"
        analysis_temp_dir.mkdir(exist_ok=True)

        print(f"[DEBUG] Using temp directory: {analysis_temp_dir}")

        # Clip LGN input to bbox in RD coordinates and write to temp file
        original_lgn = Path('data/LGN2024/LGN2024.tif')
        clipped_lgn = analysis_temp_dir / 'LGN2024_clipped.tif'

        print(f"[DEBUG] Clipping LGN data from {original_lgn} to {clipped_lgn}")

        with rasterio.open(original_lgn) as src:
            bbox_window = from_bounds(rd_minx, rd_miny, rd_maxx, rd_maxy, src.transform)
            bbox_window = bbox_window.round_offsets().round_shape()

            if bbox_window.width <= 0 or bbox_window.height <= 0:
                raise ValueError('Bounding box does not intersect the LGN dataset')

            print(f"[DEBUG] Window size: {bbox_window.width}x{bbox_window.height} pixels")

            profile = src.profile.copy()
            profile.update({
                'height': int(bbox_window.height),
                'width': int(bbox_window.width),
                'transform': rasterio.windows.transform(bbox_window, src.transform)
            })
            data = src.read(window=bbox_window)

        with rasterio.open(clipped_lgn, 'w', **profile) as dst:
            dst.write(data)

        print(f"[DEBUG] Clipped LGN saved to {clipped_lgn}")

        # Create timestamped output directory
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        output_dir = Path('outputs') / f"analysis_{timestamp}"
        output_dir.mkdir(exist_ok=True, parents=True)

        print(f"[DEBUG] Output directory: {output_dir}")

        analysis_status["progress"] = 15
        analysis_status["status"] = "Running core suitability pipeline..."

        print("[DEBUG] Starting suitability analysis pipeline")

        # Run the real suitability analysis on the clipped input with 5m resolution
        run_suitability_analysis(
            weights=None,
            thresholds=None,
            processing={'compute_final': True, 'target_resolution': 5},  # 5m resolution
            paths={'input_lgn': str(clipped_lgn), 'output_dir': str(output_dir)}
        )

        print("[DEBUG] Suitability analysis completed")

        analysis_status["progress"] = 90
        analysis_status["status"] = "Finalizing output..."

        # Look for the 5m resolution output file
        result_file = output_dir / 'hammock_suitability_5m.tif'

        if not result_file.exists():
            # Fallback to other possible names
            possible_names = ['hammock_suitability_5m.tif', 'hammock_suitability_25m.tif', 'hammock_suitability_50m.tif']
            for name in possible_names:
                candidate = output_dir / name
                if candidate.exists():
                    result_file = candidate
                    break

        if not result_file.exists():
            raise FileNotFoundError(f'Expected output file not found in {output_dir}')

        print(f"[DEBUG] Result file: {result_file}")

        analysis_status["progress"] = 100
        analysis_status["status"] = "Analysis complete!"
        analysis_status["result"] = str(result_file)

        # Cleanup temp directory
        if analysis_temp_dir.exists():
            print(f"[DEBUG] Cleaning up temp directory: {analysis_temp_dir}")
            shutil.rmtree(analysis_temp_dir)

    except Exception as e:
        analysis_status["error"] = str(e)
        analysis_status["status"] = f"Error: {e}"

    finally:
        analysis_status["running"] = False

# ============================================================================
# FLASK ROUTES
# ============================================================================

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        bounds = request.get_json()

        # Start analysis in background thread
        thread = threading.Thread(target=run_analysis_async, args=(bounds,))
        thread.daemon = True
        thread.start()

        return jsonify({"success": True, "message": "Analysis started"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/status')
def status():
    return jsonify({
        "running": analysis_status["running"],
        "progress": analysis_status.get("progress", 0),
        "status": analysis_status.get("status", "")
    })

@app.route('/download')
def download():
    if analysis_status["result"] and Path(analysis_status["result"]).exists():
        return send_file(analysis_status["result"], as_attachment=True)
    return "No result available", 404

@app.route('/results')
def results():
    return jsonify({
        "success": analysis_status.get("error") is None,
        "error": analysis_status.get("error"),
        "output": analysis_status.get("status", ""),
        "result": analysis_status.get("result")
    })

# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    """Main function to start the interactive web interface."""
    print("=" * 80)
    print("HAMMOCK SUITABILITY MAP GENERATOR - INTERACTIVE MODE")
    print("=" * 80)
    print()
    print("Starting web interface...")
    print("Access at: http://localhost:5000")
    print()
    print("Instructions:")
    print("   * Draw rectangles on the map to select areas for analysis")
    print("   * Click 'Run Analysis' to compute suitability scores")
    print("   * Download results when analysis is complete")
    print("   * Press Ctrl+C to stop the server")
    print()
    print("Configuration:")
    print("   * Resolution: 5m (high detail)")
    print("   * Temp files: Stored in temp/ folder")
    print("   * Results: Timestamped in outputs/ folder")
    print()
    print("Starting Flask server... (press Ctrl+C to stop)")
    print()

    try:
        # Start Flask app
        app.run(debug=True, host='0.0.0.0', port=5000)
    except KeyboardInterrupt:
        print()
        print("Server stopped by user")
        print("Thanks for using the Hammock Suitability Map Generator!")
    except Exception as e:
        print(f"Error starting server: {e}")
        print("Make sure all dependencies are installed:")
        print("   pip install -r requirements.txt")

if __name__ == "__main__":
    main()