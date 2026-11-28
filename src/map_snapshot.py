"""Read-only, offline GeoJSON projection for the stationary test dashboard."""


def feature(geometry, coordinates, **properties):
    return {"type": "Feature", "geometry": {"type": geometry, "coordinates": coordinates},
            "properties": properties}


def build_map_snapshot(summary):
    """Project the selected test-run view without notes, raw events or model data.

    Station aliases are scoped to this snapshot. They remove original IDs, not
    the sensitivity of the coordinates themselves.
    """
    if summary["run"]["mode"] != "test":
        raise ValueError("Kartenexport ist nur für stationäre Testläufe verfügbar.")

    points = {}
    features = []
    for station in sorted(summary["stations"], key=lambda item: item["id"]):
        position = station["position"]
        if position is None or position["lat"] is None or position["lon"] is None:
            continue
        # Assumptions are not observations. Keep the distinction in the export.
        if position["source"] == "external-estimate":
            continue
        alias = f"S{len(points) + 1}"
        coordinates = [position["lon"], position["lat"]]
        points[station["id"]] = alias, coordinates
        features.append(feature("Point", coordinates, kind="station", station=alias,
                                source=position["source"], observedAt=position["observedAt"],
                                knowledge=position["knowledge"], accuracyM=position["accuracyM"]))

    for link in sorted(summary["links"], key=lambda item: (item["from"], item["to"])):
        start, end = points.get(link["from"]), points.get(link["to"])
        if not start or not end:
            continue
        features.append(feature("LineString", [start[1], end[1]], kind="reported-link",
                                fromStation=start[0], toStation=end[0],
                                firstSeenAt=link["firstSeenAt"], lastSeenAt=link["lastSeenAt"],
                                evidenceCount=link["evidenceCount"],
                                evidenceState="recent" if link["current"] else "historical"))

    return {"type": "FeatureCollection", "snapshotAt": summary["at"], "mode": "test",
            "description": "Stationärer Testlauf. Verbindungslinien sind gemeldete Belege, keine Aussage zur Nutzbarkeit.",
            "features": features}
