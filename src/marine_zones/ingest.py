from __future__ import annotations

import argparse

from marine_zones.sources import (
    fetch_arcgis_geojson,
    ingest_local_table,
    ingest_local_vector,
    load_sources,
    output_path_for_source,
)


def run_ingest(config_path: str, force: bool = False) -> None:
    sources = load_sources(config_path)
    if not sources:
        raise ValueError("No sources found in config.")

    for source in sources:
        if not source.enabled:
            continue
        destination = output_path_for_source(source)
        if destination.exists() and not force:
            print(f"[skip] {source.name}: already ingested at {destination}")
            continue

        if source.source_type == "arcgis_rest":
            fetch_arcgis_geojson(source, destination)
        elif source.source_type == "local_vector":
            ingest_local_vector(source, destination)
        elif source.source_type == "local_table":
            ingest_local_table(source, destination)
        else:
            raise ValueError(f"Unsupported source_type '{source.source_type}' for {source.name}")

        print(f"[ok] {source.name}: wrote {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest configured marine/coastal data sources.")
    parser.add_argument("--config", default="config/sources.yaml", help="Path to source registry YAML.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing ingested files.")
    args = parser.parse_args()
    run_ingest(config_path=args.config, force=args.force)


if __name__ == "__main__":
    main()
