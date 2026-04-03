import requests
import time
import random
from datetime import datetime

API = "http://127.0.0.1:8001"

# ── ANSI COLORS FOR TERMINAL ──────────────────────────────
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
BLUE   = "\033[94m"
CYAN   = "\033[96m"
WHITE  = "\033[97m"
GRAY   = "\033[90m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

# ── REAL NAIROBI ROUTES ───────────────────────────────────
ROUTE_46_CBD_THIKA = [
    (-1.2921, 36.8219),  # CBD Kencom
    (-1.2876, 36.8243),  # Ngara
    (-1.2798, 36.8301),  # Pangani
    (-1.2723, 36.8389),  # Muthaiga
    (-1.2634, 36.8456),  # Thika Road Mall
    (-1.2521, 36.8534),  # Roysambu
    (-1.2401, 36.8612),  # Garden City
    (-1.2298, 36.8701),  # Kahawa West
]

ROUTE_58_CBD_WESTLANDS = [
    (-1.2921, 36.8219),  # CBD Kencom
    (-1.2876, 36.8156),  # University Way
    (-1.2845, 36.8089),  # Uhuru Highway
    (-1.2812, 36.8034),  # Westlands Roundabout
    (-1.2798, 36.7989),  # Sarit Centre
    (-1.2756, 36.7934),  # Parklands
    (-1.2712, 36.7878),  # Aga Khan Hospital
]

ROUTE_33_CBD_LANGATA = [
    (-1.2921, 36.8219),  # CBD Kencom
    (-1.2989, 36.8189),  # Haile Selassie
    (-1.3045, 36.8145),  # Nyayo Stadium
    (-1.3134, 36.8067),  # South C
    (-1.3223, 36.7989),  # Langata Road
    (-1.3312, 36.7923),  # Karen Junction
    (-1.3389, 36.7856),  # Bomas of Kenya
]

ROUTE_30_CBD_EASTLEIGH = [
    (-1.2921, 36.8219),  # CBD Kencom
    (-1.2934, 36.8312),  # River Road
    (-1.2912, 36.8389),  # Pumwani
    (-1.2878, 36.8445),  # Eastleigh 1st Ave
    (-1.2845, 36.8512),  # Eastleigh 2nd Ave
    (-1.2812, 36.8567),  # Burma Market
    (-1.2778, 36.8623),  # Mathare
]

ROUTE_34_CBD_RONGAI = [
    (-1.2921, 36.8219),  # CBD Kencom
    (-1.3045, 36.8145),  # Nyayo Stadium
    (-1.3200, 36.8050),  # Langata
    (-1.3380, 36.7900),  # Karen
    (-1.3550, 36.7780),  # Kikuyu Road
    (-1.3720, 36.7650),  # Rongai Centre
    (-1.3900, 36.7520),  # Rongai End
]

# ── VEHICLES WITH ROUTES ──────────────────────────────────
vehicles = [
    {
        "plate": "KCA 001B",
        "driver": "James Mwangi",
        "route_name": "Route 46",
        "waypoints": ROUTE_46_CBD_THIKA,
        "waypoint_index": 0,
        "direction": 1,
        "lat": ROUTE_46_CBD_THIKA[0][0],
        "lng": ROUTE_46_CBD_THIKA[0][1],
        "speed": 60,
        "status": "moving",
        "parked_ticks": 0,
        "park_duration": 0,
        "off_route": False,
        "off_route_ticks": 0,
    },
    {
        "plate": "KBZ 112T",
        "driver": "Peter Otieno",
        "route_name": "Route 58",
        "waypoints": ROUTE_58_CBD_WESTLANDS,
        "waypoint_index": 0,
        "direction": 1,
        "lat": ROUTE_58_CBD_WESTLANDS[0][0],
        "lng": ROUTE_58_CBD_WESTLANDS[0][1],
        "speed": 70,
        "status": "moving",
        "parked_ticks": 0,
        "park_duration": 0,
        "off_route": False,
        "off_route_ticks": 0,
    },
    {
        "plate": "KDD 445K",
        "driver": "Samuel Kariuki",
        "route_name": "Route 46",
        "waypoints": ROUTE_46_CBD_THIKA,
        "waypoint_index": 3,
        "direction": -1,
        "lat": ROUTE_46_CBD_THIKA[3][0],
        "lng": ROUTE_46_CBD_THIKA[3][1],
        "speed": 55,
        "status": "moving",
        "parked_ticks": 0,
        "park_duration": 0,
        "off_route": False,
        "off_route_ticks": 0,
    },
    {
        "plate": "KCX 890P",
        "driver": "Brian Njoroge",
        "route_name": "Route 33",
        "waypoints": ROUTE_33_CBD_LANGATA,
        "waypoint_index": 0,
        "direction": 1,
        "lat": ROUTE_33_CBD_LANGATA[0][0],
        "lng": ROUTE_33_CBD_LANGATA[0][1],
        "speed": 0,
        "status": "parked",
        "parked_ticks": 0,
        "park_duration": 3,
        "off_route": False,
        "off_route_ticks": 0,
    },
    {
        "plate": "KDX 234F",
        "driver": "Komondo Jeff",
        "route_name": "Route 34",
        "waypoints": ROUTE_34_CBD_RONGAI,
        "waypoint_index": 0,
        "direction": 1,
        "lat": ROUTE_34_CBD_RONGAI[0][0],
        "lng": ROUTE_34_CBD_RONGAI[0][1],
        "speed": 65,
        "status": "moving",
        "parked_ticks": 0,
        "park_duration": 0,
        "off_route": False,
        "off_route_ticks": 0,
    },
]

def is_rush_hour():
    hour = datetime.now().hour
    return (7 <= hour <= 9) or (17 <= hour <= 19)

def get_speed(vehicle):
    rush = is_rush_hour()
    plate = vehicle["plate"]

    # Off-route vehicles slow down (navigating back)
    if vehicle.get("off_route"):
        return random.randint(20, 50)

    # Parked
    if vehicle["status"] == "parked":
        return 0

    # KBZ 112T (Peter) — bad driver, speeds a lot
    if plate == "KBZ 112T":
        if rush:
            return random.randint(55, 95)
        if random.random() < 0.45:
            return random.randint(95, 135)
        return random.randint(60, 92)

    # Normal drivers
    if rush:
        return random.randint(20, 60)
    if random.random() < 0.15:
        return random.randint(85, 110)
    return random.randint(40, 78)

def move_vehicle(vehicle):
    """Move vehicle smoothly along its assigned route waypoints."""
    if vehicle.get("off_route"):
        # Vehicle is off route — drift further off for a few ticks then return
        vehicle["lat"] += random.uniform(-0.003, 0.003)
        vehicle["lng"] += random.uniform(-0.003, 0.003)
        vehicle["off_route_ticks"] += 1
        if vehicle["off_route_ticks"] >= 4:
            # Snap back to nearest waypoint on route
            vehicle["off_route"] = False
            vehicle["off_route_ticks"] = 0
            idx = vehicle["waypoint_index"]
            wpt = vehicle["waypoints"][idx]
            vehicle["lat"] = wpt[0] + random.uniform(-0.0003, 0.0003)
            vehicle["lng"] = wpt[1] + random.uniform(-0.0003, 0.0003)
        return

    waypoints = vehicle["waypoints"]
    idx = vehicle["waypoint_index"]
    direction = vehicle["direction"]

    target_lat, target_lng = waypoints[idx]

    # Smooth interpolation toward next waypoint + tiny road jitter
    vehicle["lat"] += (target_lat - vehicle["lat"]) * 0.35 + random.uniform(-0.00015, 0.00015)
    vehicle["lng"] += (target_lng - vehicle["lng"]) * 0.35 + random.uniform(-0.00015, 0.00015)

    # Check if close enough to advance to next waypoint
    dist = abs(vehicle["lat"] - target_lat) + abs(vehicle["lng"] - target_lng)
    if dist < 0.0008:
        next_idx = idx + direction
        if next_idx >= len(waypoints):
            vehicle["direction"] = -1
            next_idx = max(0, idx - 1)
        elif next_idx < 0:
            vehicle["direction"] = 1
            next_idx = min(len(waypoints) - 1, idx + 1)
        vehicle["waypoint_index"] = next_idx

def trigger_off_route(vehicle):
    """Randomly send a vehicle off its route — simulates wrong turn."""
    # Peter goes off route more often (bad driver)
    chance = 0.08 if vehicle["plate"] == "KBZ 112T" else 0.03
    if not vehicle.get("off_route") and vehicle["status"] == "moving" and random.random() < chance:
        vehicle["off_route"] = True
        vehicle["off_route_ticks"] = 0
        return True
    return False

def update_vehicle_state(vehicle):
    # Handle parked vehicles
    if vehicle["status"] == "parked":
        vehicle["parked_ticks"] += 1
        vehicle["speed"] = 0
        if vehicle["parked_ticks"] >= vehicle["park_duration"]:
            vehicle["status"] = "moving"
            vehicle["parked_ticks"] = 0
            vehicle["park_duration"] = 0
        return

    # Random parking — matatu picking/dropping passengers
    if not vehicle.get("off_route") and random.random() < 0.05:
        vehicle["status"] = "parked"
        vehicle["speed"] = 0
        vehicle["park_duration"] = random.randint(1, 3)
        vehicle["parked_ticks"] = 0
        return

    # Maybe go off route
    trigger_off_route(vehicle)

    # Move along route (or drift if off route)
    move_vehicle(vehicle)
    vehicle["speed"] = get_speed(vehicle)
    vehicle["status"] = "moving"

def status_color(vehicle):
    if vehicle.get("off_route"):
        return BLUE
    if vehicle["status"] == "parked":
        return YELLOW
    if vehicle["speed"] > 100:
        return RED
    if vehicle["speed"] > 80:
        return YELLOW
    return GREEN

def print_header():
    now = datetime.now().strftime("%H:%M:%S")
    rush = f" {YELLOW}| RUSH HOUR{RESET}" if is_rush_hour() else ""
    print(f"\n{BOLD}{CYAN}{'─'*64}{RESET}")
    print(f"{BOLD}{CYAN}  ManyangaOS GPS Simulator  {GRAY}{now}{RESET}{rush}")
    print(f"{BOLD}{CYAN}{'─'*64}{RESET}")

def print_vehicle_status(vehicle, alert, sms_sent, geo_alerts):
    color = status_color(vehicle)
    plate = vehicle["plate"]
    driver = vehicle["driver"]
    speed = vehicle["speed"]
    route = vehicle["route_name"]

    if vehicle.get("off_route"):
        status_text = f"{BLUE}{BOLD}OFF ROUTE{RESET}"
    elif vehicle["status"] == "parked":
        ticks_left = vehicle["park_duration"] - vehicle["parked_ticks"]
        status_text = f"{YELLOW}PARKED{RESET} ({ticks_left} ticks)"
    else:
        status_text = f"{color}MOVING{RESET}"

    speed_display = f"{color}{BOLD}{speed:>3} km/h{RESET}"
    wp = vehicle["waypoint_index"]
    total_wps = len(vehicle["waypoints"])

    line = f"  {WHITE}{plate}{RESET} {GRAY}|{RESET} {CYAN}{driver:<16}{RESET} {GRAY}|{RESET} {speed_display} {GRAY}|{RESET} {status_text} {GRAY}| WP {wp+1}/{total_wps} [{route}]{RESET}"
    print(line)

    if alert:
        print(f"    {RED}{BOLD}⚠  SPEED ALERT: {alert}{RESET}" + (f" {YELLOW}[SMS]{RESET}" if sms_sent else ""))

    if geo_alerts:
        for ga in geo_alerts:
            print(f"    {BLUE}{BOLD}⬡  GEOFENCE: {ga}{RESET}")

def print_summary(vehicles):
    moving   = sum(1 for v in vehicles if v["status"] == "moving" and not v.get("off_route"))
    speeding = sum(1 for v in vehicles if v["speed"] > 80)
    parked   = sum(1 for v in vehicles if v["status"] == "parked")
    off_rt   = sum(1 for v in vehicles if v.get("off_route"))
    print(f"\n  {GRAY}Moving: {GREEN}{moving}{GRAY}  Speeding: {RED}{speeding}{GRAY}  Parked: {YELLOW}{parked}{GRAY}  Off-route: {BLUE}{off_rt}{RESET}")

# ── MAIN LOOP ─────────────────────────────────────────────
print(f"\n{BOLD}{GREEN}ManyangaOS GPS Simulator starting...{RESET}")
print(f"{GRAY}Dashboard: http://127.0.0.1:5500/dashboard.html{RESET}")
print(f"{GRAY}Server:    http://127.0.0.1:8001{RESET}")
print(f"{GRAY}Interval:  15 seconds | Vehicles follow real Nairobi routes{RESET}")
print(f"{GRAY}Press Ctrl+C to stop{RESET}\n")

tick = 0
while True:
    tick += 1
    print_header()

    for vehicle in vehicles:
        update_vehicle_state(vehicle)

        try:
            response = requests.post(
                f"{API}/gps-update",
                json={
                    "plate": vehicle["plate"],
                    "speed": vehicle["speed"],
                    "lat": vehicle["lat"],
                    "lng": vehicle["lng"],
                    "status": vehicle["status"]
                },
                timeout=5
            )
            data = response.json()
            alert     = data.get("alert", "")
            sms_sent  = data.get("sms_sent", False)
            geo_alerts = data.get("geo_alerts", [])
            print_vehicle_status(vehicle, alert, sms_sent, geo_alerts)

        except Exception as e:
            print(f"  {RED}Error updating {vehicle['plate']}: {e}{RESET}")

    print_summary(vehicles)
    rush_note = f"  {YELLOW}[RUSH HOUR — speeds reduced]{RESET}" if is_rush_hour() else ""
    print(f"  {GRAY}Tick #{tick} — next update in 15s{rush_note}{RESET}")
    time.sleep(15)