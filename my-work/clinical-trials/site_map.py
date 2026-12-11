"""Small map images of trial hospitals, drawn on our server from OpenStreetMap.

Privacy: the visitor's browser only receives a finished PNG from our own server. It never contacts a
map provider, so no visitor IP address goes to Google or OpenStreetMap.

    locate(facility, zip, city, country) -> (lat, lon, precise)
        The registry has one point per city, not per hospital. So the hospital's address is looked up
        once in OpenStreetMap's address search (Nominatim) and remembered. "Research Site" entries,
        or addresses not found, fall back to the postcode area, then to the city (precise = False).
    render(lat, lon) -> PNG bytes, 480 x 260 pixels, with a pin and the required "© OpenStreetMap" credit.

OpenStreetMap usage rules this follows: an identifying User-Agent, at most 1 address search per second,
every result and map tile cached, the credit shown on the image.
"""

import io
import math
import threading
import time

import httpx
from PIL import Image, ImageDraw, ImageFont

import trials

USER_AGENT = "KlinischeStudienSuchmaschine/1.0 (bootcamp project; trial-site maps)"
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
WIDTH, HEIGHT, TILE = 480, 260, 256

_places: dict[tuple, tuple[float, float, bool]] = {}
_tiles: dict[tuple[int, int, int], Image.Image] = {}
_images: dict[tuple, bytes] = {}
_search_lock = threading.Lock()
_last_search = 0.0


def _nominatim(params: dict) -> tuple[float, float] | None:
    """One address search, never more than one per second (OpenStreetMap's rule)."""
    global _last_search
    with _search_lock:
        wait = 1.0 - (time.monotonic() - _last_search)
        if wait > 0:
            time.sleep(wait)
        _last_search = time.monotonic()
        response = httpx.get(NOMINATIM_URL, params={**params, "format": "json", "limit": 1},
                             headers={"User-Agent": USER_AGENT}, timeout=15)
    response.raise_for_status()
    found = response.json()
    return (float(found[0]["lat"]), float(found[0]["lon"])) if found else None


DEPARTMENT_WORDS = ("frauenklinik", "klinik für", "klinik und poliklinik", "abteilung", "department", "zentrum für",
                    "brustzentrum", "studienzentrale", "praxis")


def _shorter_names(facility: str) -> list[str]:
    """The registry name, then simpler versions: parts before a comma or dash, without department words."""
    names = [facility]
    for sep in (",", " - ", " – ", "/"):
        if sep in facility:
            names.append(facility.split(sep)[0].strip())
    words = facility.split()
    for i, word in enumerate(words):
        if any(" ".join(words[i:]).lower().startswith(d) for d in DEPARTMENT_WORDS) and i > 0:
            names.append(" ".join(words[:i]))
            break
    names += [" ".join(words[:n]) for n in (4, 3) if len(words) > n]  # "Klinikum rechts der Isar"
    return list(dict.fromkeys(n for n in names if len(n) > 3))[:4]  # At most 4 searches (1 per second).


def _near(point: tuple[float, float] | None, city_point: tuple[float, float] | None) -> bool:
    """A match far away from the trial's city is a wrong match (another town with a similar name)."""
    return point is not None and (city_point is None or trials.distance_km(point, city_point) <= 30)


def locate(facility: str, zip_code: str, city: str, country: str) -> tuple[float, float, bool]:
    key = (facility, zip_code, city, country)
    if key in _places:
        return _places[key]
    city_point = trials.site_point({"city": city, "country": country})
    point, precise = None, False
    try:
        if trials.has_real_name(facility):
            for name in _shorter_names(facility):
                found = _nominatim({"q": f"{name}, {city}, {country}"})
                if _near(found, city_point):
                    point, precise = found, True
                    break
        if point is None and zip_code:
            found = _nominatim({"postalcode": zip_code, "country": country})
            point = found if _near(found, city_point) else None
    except httpx.HTTPError:
        point = None
    if point is None:  # Last resort: the city itself (our checked list, or the registry's point).
        point = city_point or (51.16, 10.45)
    _places[key] = (point[0], point[1], precise)
    return _places[key]


def _tile_xy(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Position in tile units (Web Mercator, as used by OpenStreetMap)."""
    n = 2 ** zoom
    x = (lon + 180.0) / 360.0 * n
    lat_rad = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def _tile(z: int, x: int, y: int) -> Image.Image:
    if (z, x, y) not in _tiles:
        response = httpx.get(TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": USER_AGENT}, timeout=15)
        response.raise_for_status()
        _tiles[(z, x, y)] = Image.open(io.BytesIO(response.content)).convert("RGB")
    return _tiles[(z, x, y)]


def render(lat: float, lon: float, zoom: int = 15) -> bytes:
    key = (round(lat, 5), round(lon, 5), zoom)
    if key in _images:
        return _images[key]
    cx, cy = _tile_xy(lat, lon, zoom)
    left, top = cx * TILE - WIDTH / 2, cy * TILE - HEIGHT / 2
    image = Image.new("RGB", (WIDTH, HEIGHT), "#EEF2F0")
    for tx in range(int(left // TILE), int((left + WIDTH) // TILE) + 1):
        for ty in range(int(top // TILE), int((top + HEIGHT) // TILE) + 1):
            image.paste(_tile(zoom, tx, ty), (int(tx * TILE - left), int(ty * TILE - top)))
    draw = ImageDraw.Draw(image)
    px, py = WIDTH / 2, HEIGHT / 2  # The pin: a teal dot with a white ring, as in the logo.
    draw.ellipse((px - 11, py - 11, px + 11, py + 11), fill="#FFFFFF")
    draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill="#2F7D6D")
    credit = "© OpenStreetMap"
    box = draw.textbbox((0, 0), credit)
    w, h = box[2] - box[0], box[3] - box[1]
    draw.rectangle((WIDTH - w - 10, HEIGHT - h - 8, WIDTH, HEIGHT), fill="#FFFFFF")
    draw.text((WIDTH - w - 5, HEIGHT - h - 5), credit, fill="#333333")
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    _images[key] = out.getvalue()
    return _images[key]


GERMANY_CENTRE = (51.16, 10.45)
OVERVIEW_W, OVERVIEW_H, OVERVIEW_ZOOM = 300, 330, 5  # At zoom 5 Germany is about 207 x 277 pixels.


def overview(city: str, country: str, zip_code: str = "", label: str = "") -> bytes:
    """Germany as a whole, with a dot where the hospital is and the city name beside it.

    For "where in Germany is this?" the city's position is precise enough, so this usually needs no
    address search; only an unknown city falls back to the postcode search.
    """
    point = trials.site_point({"city": city, "country": country})
    if point is None:
        point = locate("Research Site", zip_code, city, country)[:2]
    key = ("overview", round(point[0], 3), round(point[1], 3), label)
    if key in _images:
        return _images[key]
    cx, cy = _tile_xy(*GERMANY_CENTRE, OVERVIEW_ZOOM)
    left, top = cx * TILE - OVERVIEW_W / 2, cy * TILE - OVERVIEW_H / 2
    image = Image.new("RGB", (OVERVIEW_W, OVERVIEW_H), "#EEF2F0")
    for tx in range(int(left // TILE), int((left + OVERVIEW_W) // TILE) + 1):
        for ty in range(int(top // TILE), int((top + OVERVIEW_H) // TILE) + 1):
            image.paste(_tile(OVERVIEW_ZOOM, tx, ty), (int(tx * TILE - left), int(ty * TILE - top)))
    image = Image.blend(image, Image.new("RGB", image.size, "#FFFFFF"), 0.25)  # Calmer, so the dot stands out.
    draw = ImageDraw.Draw(image)
    px, py = _tile_xy(*point, OVERVIEW_ZOOM)
    px, py = px * TILE - left, py * TILE - top
    draw.ellipse((px - 9, py - 9, px + 9, py + 9), fill="#FFFFFF")
    draw.ellipse((px - 6.5, py - 6.5, px + 6.5, py + 6.5), fill="#E8836B")
    if label:  # City name beside the dot, on a white box so it stays readable.
        font = ImageFont.load_default(size=13)  # A real font: the tiny bitmap one cannot draw umlauts.
        box = draw.textbbox((0, 0), label, font=font)
        w, h = box[2] - box[0], box[3] - box[1]
        x = px + 12 if px + 12 + w + 6 < OVERVIEW_W else px - 12 - w - 6
        draw.rectangle((x - 3, py - h / 2 - 4, x + w + 3, py + h / 2 + 4), fill="#FFFFFF", outline="#2F7D6D")
        draw.text((x, py - h / 2 - box[1] - 1), label, fill="#1F2D2A", font=font)
    credit = "© OpenStreetMap"
    box = draw.textbbox((0, 0), credit)
    w, h = box[2] - box[0], box[3] - box[1]
    draw.rectangle((OVERVIEW_W - w - 10, OVERVIEW_H - h - 8, OVERVIEW_W, OVERVIEW_H), fill="#FFFFFF")
    draw.text((OVERVIEW_W - w - 5, OVERVIEW_H - h - 5), credit, fill="#333333")
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    _images[key] = out.getvalue()
    return _images[key]
