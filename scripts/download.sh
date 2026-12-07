
#!/bin/bash

# Stop if a command fails or an undefined variable is used
set -euo pipefail

# Project directory (the parent of the scripts folder)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Raw data directory
RAW_DIR="$PROJECT_ROOT/data/raw"

# Create raw directory if it doesn't exist
mkdir -p "$RAW_DIR"

# Download function
download_if_missing() {
    local url="$1"
    local filename="$2"
    local output="$RAW_DIR/$filename"
    local temp_file="${output}.part"

    # Skip download if a valid file already exists
    if [[ -s "$output" ]]; then
        echo "File already exists, skipping: $filename"
        return 0
    fi

    echo "Downloading: $filename"

    # Download to a temporary file first
    rm -f "$temp_file"

    curl --fail --location --retry 3 \
        --show-error \
        --output "$temp_file" \
        "$url"

    # Check that the downloaded file is not empty
    if [[ ! -s "$temp_file" ]]; then
        echo "Error: Downloaded file is empty: $filename"
        rm -f "$temp_file"
        return 1
    fi

    # Rename temporary file to its final name
    mv "$temp_file" "$output"

    echo "Successfully downloaded: $filename"
}

# Download Taxi Zone Lookup
download_if_missing \
    "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv" \
    "taxi_zone_lookup.csv"

# Download January 2024 Yellow Taxi data
download_if_missing \
    "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet" \
    "yellow_tripdata_2024-01.parquet"

echo "All downloads completed!"

