import requests
from bs4 import BeautifulSoup
import json
import time

HEADERS = {
    "User-Agent": "SquareOneChessFinder/1.0 (https://github.com)"
}

# Chess-Results status endpoints:
# flag=30 -> Running tournaments | flag=2 -> Starting in next 7 days | flag=1 -> Finished in last 7 days
FEEDS = [
    {"status": "live", "url": "https://chess-results.com", "badge": "LIVE • In Progress", "action": "View Live Pairings →"},
    {"status": "upcoming", "url": "https://chess-results.com", "badge": "Starts Within 7 Days", "action": "View Tournament →"},
    {"status": "finished", "url": "https://chess-results.com", "badge": "✓ Finished Recently", "action": "Final Standings →"},
]

# Fast federation lookup for region + fallback coordinates (avoids slow rate-limits)
FED_DATA = {
    "JAM": {"name": "Jamaica", "region": "americas", "lat": 18.0124, "lng": -76.7981},
    "USA": {"name": "United States", "region": "americas", "lat": 39.8283, "lng": -98.5795},
    "CAN": {"name": "Canada", "region": "americas", "lat": 45.4215, "lng": -75.6972},
    "BRA": {"name": "Brazil", "region": "americas", "lat": -23.5505, "lng": -46.6333},
    "ARG": {"name": "Argentina", "region": "americas", "lat": -34.6037, "lng": -58.3816},
    "COL": {"name": "Colombia", "region": "americas", "lat": 4.7110, "lng": -74.0721},
    "PER": {"name": "Peru", "region": "americas", "lat": -12.0464, "lng": -77.0428},
    "CUB": {"name": "Cuba", "region": "americas", "lat": 23.1136, "lng": -82.3666},
    "TTO": {"name": "Trinidad & Tobago", "region": "americas", "lat": 10.6549, "lng": -61.5019},
    "BAR": {"name": "Barbados", "region": "americas", "lat": 13.0969, "lng": -59.6145},
    "ENG": {"name": "England, UK", "region": "europe", "lat": 51.5072, "lng": -0.1276},
    "GER": {"name": "Germany", "region": "europe", "lat": 52.5200, "lng": 13.4050},
    "FRA": {"name": "France", "region": "europe", "lat": 48.8566, "lng": 2.3522},
    "ESP": {"name": "Spain", "region": "europe", "lat": 40.4168, "lng": -3.7038},
    "ITA": {"name": "Italy", "region": "europe", "lat": 41.9028, "lng": 12.4964},
    "NED": {"name": "Netherlands", "region": "europe", "lat": 52.3676, "lng": 4.9041},
    "POL": {"name": "Poland", "region": "europe", "lat": 52.2297, "lng": 21.0122},
    "CRO": {"name": "Croatia", "region": "europe", "lat": 45.8150, "lng": 15.9819},
    "POR": {"name": "Portugal", "region": "europe", "lat": 38.7223, "lng": -9.1393},
    "RUS": {"name": "Russia", "region": "europe", "lat": 55.7558, "lng": 37.6173},
    "IND": {"name": "India", "region": "asia", "lat": 20.5937, "lng": 78.9629},
    "PHI": {"name": "Philippines", "region": "asia", "lat": 14.5995, "lng": 120.9842},
    "VIE": {"name": "Vietnam", "region": "asia", "lat": 21.0278, "lng": 105.8342},
    "INA": {"name": "Indonesia", "region": "asia", "lat": -6.2088, "lng": 106.8456},
    "MAS": {"name": "Malaysia", "region": "asia", "lat": 3.1390, "lng": 101.6869},
    "JPN": {"name": "Japan", "region": "asia", "lat": 35.6762, "lng": 139.6503},
    "CHN": {"name": "China", "region": "asia", "lat": 39.9042, "lng": 116.4074},
    "AUS": {"name": "Australia", "region": "asia", "lat": -33.8688, "lng": 151.2093},
    "EGY": {"name": "Egypt", "region": "africa", "lat": 30.0444, "lng": 31.2357},
    "RSA": {"name": "South Africa", "region": "africa", "lat": -26.2041, "lng": 28.0473},
    "NGR": {"name": "Nigeria", "region": "africa", "lat": 6.5244, "lng": 3.3792},
    "KEN": {"name": "Kenya", "region": "africa", "lat": -1.2921, "lng": 36.8219},
}

geo_cache = {}

def geocode_city(query, fallback_lat, fallback_lng):
    """Tries OpenStreetMap geocoding for specific city names; falls back to federation center."""
    if query in geo_cache:
        return geo_cache[query]
    try:
        res = requests.get(
            "https://openstreetmap.org",
            params={"q": query, "format": "json", "limit": 1},
            headers=HEADERS,
            timeout=8,
        ).json()
        time.sleep(1.05)  # Respect OpenStreetMap 1 req/sec rule
        if res:
            coords = (float(res[0]["lat"]), float(res[0]["lon"]))
            geo_cache[query] = coords
            return coords
    except Exception:
        pass
    geo_cache[query] = (fallback_lat, fallback_lng)
    return fallback_lat, fallback_lng

def parse_format(code):
    if "Rp" in code:
        return "Rapid"
    if "Bz" in code:
        return "Blitz"
    return "Classical"

def scrape_all():
    all_tournaments = []
    seen_urls = set()
    counter = 1

    # Also pull Jamaica specifically so local events always appear
    feeds_to_check = FEEDS + [
        {"status": "upcoming", "url": "https://chess-results.com", "badge": "Jamaica Federation", "action": "View Tournament →"}
    ]

    for feed in feeds_to_check:
        try:
            resp = requests.get(feed["url"], headers=HEADERS, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")
            rows = soup.select("table.CRs2 tr")

            for row in rows[1:25]:  # Top 25 per feed
                cols = [c.get_text(strip=True) for c in row.find_all("td")]
                link_tag = row.find("a")
                if len(cols) < 4 or not link_tag:
                    continue

                href = link_tag.get("href", "")
                if not href.startswith("http"):
                    href = "https://chess-results.com" + href.lstrip("/")

                if href in seen_urls:
                    continue
                seen_urls.add(href)

                title = link_tag.get_text(strip=True)
                fed_code = cols[2].upper() if len(cols) > 2 else ""
                fmt_code = cols[3] if len(cols) > 3 else ""

                fed_info = FED_DATA.get(fed_code)
                if fed_info:
                    city_label = fed_info["name"]
                    region = fed_info["region"]
                    # Slight offset so pins in the same country don't stack on one exact pixel
                    lat = fed_info["lat"] + ((counter % 7) - 3) * 0.08
                    lng = fed_info["lng"] + ((counter % 5) - 2) * 0.08
                else:
                    city_label = fed_code or "International"
                    region = "europe"
                    lat, lng = geocode_city(city_label, 48.8566, 2.3522)

                fmt = parse_format(fmt_code)

                all_tournaments.append({
                    "id": counter,
                    "title": title,
                    "city": city_label,
                    "region": region,
                    "lat": round(lat, 5),
                    "lng": round(lng, 5),
                    "status": feed["status"],
                    "badgeText": feed["badge"],
                    "dateText": cols[4] if len(cols) > 4 else "See Pairing Link",
                    "format": fmt,
                    "timeControl": fmt,
                    "extraTag": fed_code or "FIDE / OTB",
                    "actionText": feed["action"],
                    "url": href
                })
                counter += 1
        except Exception as e:
            print(f"Error fetching {feed['url']}: {e}")

    with open("tournaments.json", "w", encoding="utf-8") as f:
        json.dump(all_tournaments, f, indent=2, ensure_ascii=False)

    print(f"Successfully saved {len(all_tournaments)} worldwide tournaments.")

if __name__ == "__main__":
    scrape_all()
