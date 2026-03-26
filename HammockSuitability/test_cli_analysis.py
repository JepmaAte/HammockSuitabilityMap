#!/usr/bin/env python3
"""
Test script for the CLI hammock suitability analysis.
"""

import sys
import os
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from scripts.interactive_suitability import run_analysis_async

def test_analysis():
    """Test the analysis with a small area in Utrecht."""

    # Small test area in Utrecht (about 1km x 1km)
    bounds = {
        'north': 52.091,  # North
        'south': 52.081,  # South
        'east': 5.131,    # East
        'west': 5.121     # West
    }

    print("Testing hammock suitability analysis...")
    print(f"Bounds: {bounds}")

    try:
        result_file = run_analysis_async(bounds)
        print(f"✅ Analysis completed! Result: {result_file}")

        # Check if file exists
        if Path(result_file).exists():
            print(f"✅ Output file exists: {result_file}")
        else:
            print(f"❌ Output file not found: {result_file}")

    except Exception as e:
        print(f"❌ Analysis failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_analysis()