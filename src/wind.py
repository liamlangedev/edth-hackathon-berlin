"""Wind-layer drift model for balloon-borne stations.

Purpose
-------
Turn a public forecast of wind on pressure levels into a *drifting* ground
track, and answer the reverse question used for planning: from a fixed launch
site, which release time lets the station reach a wanted area.

Honesty rules that match the rest of this repository
---------------------------------------------------
* The forecast is a model output, not a measurement. Every profile carries its
  provider, retrieval time and model name. Nothing here claims where a station
  *will* be; it returns a modelled track with a stated sensitivity band.
* The sensitivity band is a spread from an *assumed* wind error, not a
  calibrated forecast uncertainty. It is labelled as such.
* The network call is isolated in :func:`fetch_profile`. The trajectory model
  and every test run completely offline against a recorded fixture.

Scope: this module only moves a point with wind. It contains no transmitter,
release, valve or drop control and no electronic-warfare function.
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.request
from datetime import datetime, timezone

EARTH_RADIUS_M = 6371000.0
DEFAULT_ENDPOINT = "https://api.open-meteo.com/v1/forecast"
# Pressure levels with useful lower/mid troposphere winds for a drifting station.
DEFAULT_LEVELS = (1000, 925, 850, 700, 500)
KMH_TO_MS = 1000.0 / 3600.0


# --------------------------------------------------------------------------- #
# Wind vectors and geodesy
# --------------------------------------------------------------------------- #
def wind_components(from_deg: float, speed_ms: float) -> tuple[float, float]:
    """Convert meteorological wind into eastward (u) and northward (v) m/s.

    ``from_deg`` is the direction the wind blows *from*, clockwise from north,
    following the weather convention used by the forecast provider.
    """
    rad = math.radians(from_deg)
    return (-speed_ms * math.sin(rad), -speed_ms * math.cos(rad))


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in metres between two (lat, lon) points."""
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def step_point(lat: float, lon: float, u: float, v: float, dt_s: float) -> tuple[float, float]:
    """Advance a point by wind (u, v in m/s) for ``dt_s`` seconds."""
    dlat = math.degrees((v * dt_s) / EARTH_RADIUS_M)
    coslat = max(0.01, math.cos(math.radians(lat)))
    dlon = math.degrees((u * dt_s) / (EARTH_RADIUS_M * coslat))
    return lat + dlat, lon + dlon


# --------------------------------------------------------------------------- #
# Forecast ingestion
# --------------------------------------------------------------------------- #
def build_url(lat: float, lon: float, levels=DEFAULT_LEVELS, forecast_days: int = 2,
              endpoint: str = DEFAULT_ENDPOINT, model: str | None = "icon_eu") -> str:
    variables = []
    for level in levels:
        variables += [f"wind_speed_{level}hPa", f"wind_direction_{level}hPa",
                      f"geopotential_height_{level}hPa"]
    url = (f"{endpoint}?latitude={lat}&longitude={lon}&hourly={','.join(variables)}"
           f"&forecast_days={forecast_days}&timezone=UTC")
    if model:
        url += f"&models={model}"
    return url


def parse_forecast(raw: dict, provenance: dict | None = None) -> dict:
    """Normalise a provider response into the profile contract.

    Result::

        {"provenance": {...}, "latitude", "longitude", "elevation",
         "levels": [1000, 925, 850, 700, 500],
         "hours": [{"time": "...Z", "epoch": 123.0,
                    "levels": {850: {"height_m", "speed_ms", "from_deg"}}}, ...]}

    Incomplete levels are dropped, never guessed.
    """
    units = raw.get("hourly_units", {})
    for level in DEFAULT_LEVELS:
        key = f"wind_speed_{level}hPa"
        if key in units and units[key] != "km/h":
            raise ValueError(f"Unexpected unit for {key}: {units[key]} (expected km/h)")
    present = [level for level in DEFAULT_LEVELS if f"wind_speed_{level}hPa" in raw.get("hourly", {})]
    if not present:
        raise ValueError("Forecast contains no pressure-level wind variables")

    hours = []
    times = raw["hourly"]["time"]
    for i, stamp in enumerate(times):
        levels = {}
        for level in present:
            speed = raw["hourly"][f"wind_speed_{level}hPa"][i]
            direction = raw["hourly"][f"wind_direction_{level}hPa"][i]
            height = raw["hourly"].get(f"geopotential_height_{level}hPa", [None] * len(times))[i]
            if speed is None or direction is None or height is None:
                continue
            levels[level] = {"height_m": float(height), "speed_ms": float(speed) * KMH_TO_MS,
                             "from_deg": float(direction)}
        epoch = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).timestamp()
        hours.append({"time": stamp + "Z", "epoch": epoch, "levels": levels})

    return {
        "provenance": provenance or {"source": "open-meteo", "endpoint": DEFAULT_ENDPOINT,
                                     "model": None, "retrievedAt": None},
        "latitude": float(raw["latitude"]), "longitude": float(raw["longitude"]),
        "elevation": float(raw.get("elevation", 0.0)),
        "levels": present, "hours": hours,
    }


def fetch_profile(lat: float, lon: float, levels=DEFAULT_LEVELS, forecast_days: int = 2,
                  timeout: float = 20.0, endpoint: str = DEFAULT_ENDPOINT,
                  model: str | None = "icon_eu") -> dict:
    """Fetch and normalise a live forecast. The only network entry point."""
    url = build_url(lat, lon, levels, forecast_days, endpoint, model)
    request = urllib.request.Request(url, headers={"User-Agent": "edth-mesh-wind/1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = json.loads(response.read())
    provenance = {"source": "open-meteo", "endpoint": endpoint, "model": model,
                  "retrievedAt": datetime.now(timezone.utc).isoformat(),
                  "note": "Public forecast model output; not a measurement."}
    return parse_forecast(raw, provenance)


# --------------------------------------------------------------------------- #
# Vertical interpolation and per-hour wind
# --------------------------------------------------------------------------- #
def wind_at_height(hour: dict, height_m: float, *, speed_scale: float = 1.0,
                   direction_offset_deg: float = 0.0) -> tuple[float, float] | None:
    """Wind (u, v) at an altitude, interpolated between the forecast levels.

    Below the lowest or above the highest level the nearest level is used
    unchanged (a documented clamp, never an invented gradient). The optional
    perturbations exist for the sensitivity band only.
    """
    column = []
    for data in hour["levels"].values():
        u, v = wind_components(data["from_deg"] + direction_offset_deg,
                               data["speed_ms"] * speed_scale)
        column.append((data["height_m"], u, v))
    if not column:
        return None
    column.sort()
    if height_m <= column[0][0]:
        return column[0][1], column[0][2]
    if height_m >= column[-1][0]:
        return column[-1][1], column[-1][2]
    for (h0, u0, v0), (h1, u1, v1) in zip(column, column[1:]):
        if h0 <= height_m <= h1:
            frac = 0.0 if h1 == h0 else (height_m - h0) / (h1 - h0)
            return u0 + frac * (u1 - u0), v0 + frac * (v1 - v0)
    return column[-1][1], column[-1][2]


def sample_wind(profile: dict, t_s: float, height_m: float, *, speed_scale: float = 1.0,
                direction_offset_deg: float = 0.0) -> tuple[float, float] | None:
    """Wind (u, v) at ``t_s`` seconds after the first forecast hour and altitude."""
    hours = profile["hours"]
    if not hours:
        return None
    h = max(0.0, t_s / 3600.0)
    i = min(int(h), len(hours) - 1)
    j = min(i + 1, len(hours) - 1)
    frac = h - i if i != j else 0.0
    first = wind_at_height(hours[i], height_m, speed_scale=speed_scale,
                           direction_offset_deg=direction_offset_deg)
    second = wind_at_height(hours[j], height_m, speed_scale=speed_scale,
                            direction_offset_deg=direction_offset_deg)
    if first is None or second is None:
        return first or second
    return (first[0] + frac * (second[0] - first[0]),
            first[1] + frac * (second[1] - first[1]))


def _float_height(profile: dict, hour_index: int, level: int) -> float | None:
    data = profile["hours"][hour_index]["levels"].get(level)
    return data["height_m"] if data else None


# --------------------------------------------------------------------------- #
# Forward trajectory model
# --------------------------------------------------------------------------- #
def simulate(profile: dict, *, mode: str = "float", float_level: int = 850,
             launch: tuple[float, float] | None = None, start_hour: int = 0,
             duration_s: float = 3 * 3600.0, dt_s: float = 30.0,
             rise_m_per_min: float = 300.0, speed_scale: float = 1.0,
             direction_offset_deg: float = 0.0) -> dict:
    """Integrate a balloon ground track from the forecast wind column.

    ``mode="float"``: the station drifts at the geopotential height of
    ``float_level`` from the chosen hour (constant-pressure balloon).

    ``mode="lift"``: it starts at the site elevation and rises at
    ``rise_m_per_min`` until it reaches the target level height, then floats.

    The result is a model track, not a location fix.
    """
    hours = profile["hours"]
    if not hours:
        raise ValueError("Profile has no hours")
    if not 0 <= start_hour < len(hours):
        raise ValueError("start_hour outside the profile")
    if mode not in ("float", "lift"):
        raise ValueError("mode must be float or lift")
    if launch is None:
        launch = (profile["latitude"], profile["longitude"])
    float_height = _float_height(profile, start_hour, float_level)
    if float_height is None:
        raise ValueError(f"Level {float_level} hPa is missing from the profile")

    height = profile["elevation"] if mode == "lift" else float_height
    lat, lon = float(launch[0]), float(launch[1])
    track = [{"t_s": 0.0, "lat": lat, "lon": lon, "height_m": height}]
    steps = max(1, int(duration_s / dt_s))
    for step in range(1, steps + 1):
        t = step * dt_s
        if mode == "lift" and height < float_height:
            height = min(float_height, height + rise_m_per_min / 60.0 * dt_s)
        wind = sample_wind(profile, start_hour * 3600.0 + t - dt_s / 2.0, height,
                           speed_scale=speed_scale,
                           direction_offset_deg=direction_offset_deg)
        if wind is None:
            break
        lat, lon = step_point(lat, lon, wind[0], wind[1], dt_s)
        track.append({"t_s": t, "lat": lat, "lon": lon, "height_m": height})
    return {"mode": mode, "float_level": float_level, "float_height_m": float_height,
            "launch": [float(launch[0]), float(launch[1])],
            "start_hour_epoch": hours[start_hour]["epoch"], "track": track,
            "end": track[-1]}


# --------------------------------------------------------------------------- #
# Reverse question: which release reaches the wanted area
# --------------------------------------------------------------------------- #
def plan_release(profile: dict, target: tuple[float, float], *,
                 launch: tuple[float, float] | None = None, mode: str = "float",
                 float_level: int = 850, arrival_s: float = 3 * 3600.0,
                 start_hours: range | None = None, dt_s: float = 60.0,
                 rise_m_per_min: float = 300.0, wind_error: float = 0.0,
                 direction_error_deg: float = 0.0) -> dict:
    """Search forecast hours for the release that ends nearest ``target``.

    Time-based route finding from a fixed launch site: for each candidate start
    hour the forward model is integrated and the end position compared with the
    target. Returns candidates sorted by miss distance plus an optional band
    from an *assumed* wind error.
    """
    hours = profile["hours"]
    if start_hours is None:
        start_hours = range(len(hours))
    perturbations = _perturbations(wind_error, direction_error_deg)
    candidates = []
    for hour in start_hours:
        if not 0 <= hour < len(hours):
            continue
        track = simulate(profile, mode=mode, float_level=float_level, launch=launch,
                         start_hour=hour, duration_s=arrival_s, dt_s=dt_s,
                         rise_m_per_min=rise_m_per_min)
        end = track["end"]
        candidate = {"start_hour": hour, "start_time": hours[hour]["time"],
                     "end_lat": end["lat"], "end_lon": end["lon"],
                     "end_height_m": end["height_m"],
                     "miss_m": haversine_m((end["lat"], end["lon"]), target)}
        if perturbations:
            misses = []
            for scale, offset in perturbations:
                biased = simulate(profile, mode=mode, float_level=float_level, launch=launch,
                                  start_hour=hour, duration_s=arrival_s, dt_s=dt_s,
                                  rise_m_per_min=rise_m_per_min, speed_scale=scale,
                                  direction_offset_deg=offset)
                misses.append(haversine_m((biased["end"]["lat"], biased["end"]["lon"]), target))
            candidate["miss_band_m"] = [min(misses), max(misses)]
        candidates.append(candidate)
    candidates.sort(key=lambda c: c["miss_m"])
    return {"launch": list(launch or (profile["latitude"], profile["longitude"])),
            "target": list(target), "arrival_s": arrival_s, "mode": mode,
            "float_level": float_level,
            "assumption": (f"Sensitivity band uses an assumed wind error of {wind_error:.0%} "
                           f"and {direction_error_deg:g} deg direction offset; it is not a "
                           "calibrated forecast uncertainty."),
            "candidates": candidates}


def _perturbations(wind_error: float, direction_error_deg: float):
    """Five distinct (speed_scale, direction_offset) perturbations, or none."""
    if not wind_error and not direction_error_deg:
        return []
    scale = max(0.0, wind_error)
    angle = max(0.0, direction_error_deg)
    return [(1.0 + scale, 0.0), (1.0 - scale, 0.0), (1.0, angle), (1.0, -angle),
            (1.0 + scale, angle), (1.0 - scale, -angle)]


# --------------------------------------------------------------------------- #
# Loading and CLI
# --------------------------------------------------------------------------- #
def load_profile(path: str) -> dict:
    """Load a profile, or a raw provider response, from a local JSON file."""
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    if "hours" in raw:
        return raw
    return parse_forecast(raw, raw.get("provenance"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", help="Recorded forecast JSON (offline)")
    parser.add_argument("--lat", type=float, default=52.52)
    parser.add_argument("--lon", type=float, default=13.41)
    parser.add_argument("--mode", choices=("float", "lift"), default="float")
    parser.add_argument("--float-level", type=int, default=850)
    parser.add_argument("--hours", type=float, default=3.0, help="Drift duration in hours")
    parser.add_argument("--rise-m-per-min", type=float, default=300.0)
    parser.add_argument("--target-lat", type=float)
    parser.add_argument("--target-lon", type=float)
    parser.add_argument("--wind-error", type=float, default=0.15)
    parser.add_argument("--direction-error-deg", type=float, default=10.0)
    args = parser.parse_args()

    profile = load_profile(args.profile) if args.profile else fetch_profile(args.lat, args.lon)
    if args.target_lat is not None and args.target_lon is not None:
        result = plan_release(profile, (args.target_lat, args.target_lon), mode=args.mode,
                              float_level=args.float_level, arrival_s=args.hours * 3600,
                              wind_error=args.wind_error,
                              direction_error_deg=args.direction_error_deg)
    else:
        result = simulate(profile, mode=args.mode, float_level=args.float_level,
                          duration_s=args.hours * 3600, rise_m_per_min=args.rise_m_per_min)
    print(json.dumps({"provenance": profile["provenance"], **result}, indent=1))


if __name__ == "__main__":
    main()
