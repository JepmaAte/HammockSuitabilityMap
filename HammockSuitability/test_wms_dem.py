import requests
import rasterio
from rasterio.io import MemoryFile

# Small test area in Utrecht (around Amersfoort area)
minx, miny, maxx, maxy = 150000, 460000, 151000, 461000  # Small 1km x 1km area

# WMS GetMap request - try PNG format
wms_url = (
    'https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wms/v1_0?'
    'SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&'
    'LAYERS=ahn4_dtm_0.5m&STYLES=&'
    'CRS=EPSG:28992&'
    f'BBOX={minx},{miny},{maxx},{maxy}&'
    'WIDTH=200&HEIGHT=200&'
    'FORMAT=image/png'
)

print(f'WMS URL: {wms_url}')
print('Fetching DEM data...')

try:
    response = requests.get(wms_url, timeout=30)
    print(f'Response status: {response.status_code}')
    print(f'Content type: {response.headers.get("content-type")}')
    print(f'Content length: {len(response.content)} bytes')

    if response.status_code == 200 and len(response.content) > 0:
        # Check if it's XML (error) or TIFF (success)
        content_type = response.headers.get("content-type", "")
        if "xml" in content_type.lower():
            print("ERROR: Server returned XML instead of TIFF - likely an error response")
            print(f"XML Response: {response.text}")
        else:
            # Try to open with rasterio
            with MemoryFile(response.content) as memfile:
                with memfile.open() as dataset:
                    print(f'DEM shape: {dataset.shape}')
                    print(f'DEM CRS: {dataset.crs}')
                    print(f'DEM bounds: {dataset.bounds}')
                    print(f'DEM nodata: {dataset.nodata}')
                    data = dataset.read(1)
                    print(f'DEM value range: {data.min():.2f} - {data.max():.2f} meters')
                    print('SUCCESS: WMS DEM retrieval works!')
    else:
        print('FAILED: No valid response')
        print(f'Response text: {response.text[:500]}')

except Exception as e:
    print(f'ERROR: {e}')