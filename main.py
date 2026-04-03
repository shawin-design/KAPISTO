from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, text
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime
from dotenv import load_dotenv
from apscheduler.schedulers.background import BackgroundScheduler
import os
import math
import africastalking
import ssl
ssl._create_default_https_context = ssl._create_unverified_context

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
AT_USERNAME = os.getenv("AT_USERNAME")
AT_API_KEY = os.getenv("AT_API_KEY")

africastalking.initialize(AT_USERNAME, AT_API_KEY)

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ─── MODELS ───────────────────────────────────────────────

class Vehicle(Base):
    __tablename__ = "vehicles"
    id = Column(Integer, primary_key=True, index=True)
    plate = Column(String, unique=True, index=True)
    driver = Column(String)
    route = Column(String)
    speed = Column(Float, default=0)
    status = Column(String, default="parked")
    lat = Column(Float, default=0)
    lng = Column(Float, default=0)
    last_seen = Column(DateTime, default=datetime.now)
    last_sms = Column(DateTime, default=None, nullable=True)
    last_geo_sms = Column(DateTime, default=None, nullable=True)

class Driver(Base):
    __tablename__ = "drivers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    phone = Column(String)
    license = Column(String)
    vehicle_plate = Column(String)
    safety_score = Column(Float, default=100)
    fines = Column(Float, default=0)
    trips_today = Column(Integer, default=0)
    joined = Column(DateTime, default=datetime.now)

class TripPoint(Base):
    __tablename__ = "trip_points"
    id = Column(Integer, primary_key=True, index=True)
    plate = Column(String, index=True)
    lat = Column(Float)
    lng = Column(Float)
    speed = Column(Float)
    status = Column(String)
    recorded_at = Column(DateTime, default=datetime.now)

class Geofence(Base):
    __tablename__ = "geofences"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    type = Column(String, default="circle")
    lat = Column(Float, default=0)
    lng = Column(Float, default=0)
    radius = Column(Float, default=2000)
    points = Column(String, default="[]")
    buffer = Column(Float, default=500)
    assigned_to = Column(String, default="all")
    alert_on = Column(String, default="exit")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)

# ─── SCHEMAS ──────────────────────────────────────────────

class VehicleCreate(BaseModel):
    plate: str
    driver: str
    route: str

class GPSUpdate(BaseModel):
    plate: str
    speed: float
    lat: float
    lng: float
    status: str

class DriverCreate(BaseModel):
    name: str
    phone: str
    license: str
    vehicle_plate: str

class GeofenceCreate(BaseModel):
    name: str
    type: str = "circle"
    lat: float = 0
    lng: float = 0
    radius: float = 2000
    points: str = "[]"
    buffer: float = 500
    assigned_to: str = "all"
    alert_on: str = "exit"

# FIX: Pydantic model for score update (previously bare float param)
class ScoreUpdate(BaseModel):
    score: float

# ─── DATABASE SETUP ───────────────────────────────────────

Base.metadata.create_all(bind=engine)

# FIX: Use text() wrapper for raw SQL (required in SQLAlchemy 2.x)
try:
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE drivers ADD COLUMN fines FLOAT DEFAULT 0"))
        conn.execute(text("COMMIT"))
        print("Added fines column to drivers table")
except Exception as e:
    print(f"Fines column already exists or error: {e}")

try:
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE vehicles ADD COLUMN last_geo_sms TIMESTAMP"))
        conn.execute(text("COMMIT"))
        print("Added last_geo_sms column to vehicles table")
except Exception as e:
    print(f"last_geo_sms column already exists or error: {e}")

# ─── APP SETUP ────────────────────────────────────────────

app = FastAPI(title="ManyangaOS — Nairobi Express SACCO", version="7.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── DAILY RESET ──────────────────────────────────────────

def reset_scores_daily():
    db = SessionLocal()
    try:
        drivers = db.query(Driver).all()
        for driver in drivers:
            driver.safety_score = 100
            driver.fines = 0
            driver.trips_today = 0
        db.commit()
        print(f"Midnight reset complete for {len(drivers)} drivers at {datetime.now()}")
    except Exception as e:
        print(f"Reset error: {e}")
    finally:
        db.close()

scheduler = BackgroundScheduler()
scheduler.add_job(reset_scores_daily, 'cron', hour=0, minute=0)
scheduler.start()

# ─── SMS ALERTS ───────────────────────────────────────────

def send_sms_alert(plate, driver, speed, route):
    try:
        import requests
        import urllib3
        urllib3.disable_warnings()
        message = (
            f"FLEET ALERT - Nairobi Express SACCO\n"
            f"Vehicle: {plate}\n"
            f"Driver: {driver}\n"
            f"Alert: SPEEDING - {speed} km/h\n"
            f"Route: {route}\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )
        session = requests.Session()
        session.verify = False
        response = session.post(
            "https://api.sandbox.africastalking.com/version1/messaging",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "apiKey": AT_API_KEY
            },
            data={
                "username": AT_USERNAME,
                "to": "+254113638778",
                "message": message
            }
        )
        print(f"SMS response: {response.status_code} - {response.text}")
        return True
    except Exception as e:
        print(f"SMS error: {e}")
        return False

def send_sms_geofence(plate, driver, zone_name, alert_type):
    try:
        import requests
        import urllib3
        urllib3.disable_warnings()
        action = "LEFT" if alert_type == "exit" else "ENTERED"
        message = (
            f"GEOFENCE ALERT - Nairobi Express SACCO\n"
            f"Vehicle: {plate}\n"
            f"Driver: {driver}\n"
            f"Alert: Vehicle has {action} zone '{zone_name}'\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )
        session = requests.Session()
        session.verify = False
        response = session.post(
            "https://api.sandbox.africastalking.com/version1/messaging",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "apiKey": AT_API_KEY
            },
            data={
                "username": AT_USERNAME,
                "to": "+254113638778",
                "message": message
            }
        )
        print(f"Geofence SMS: {response.status_code}")
        return True
    except Exception as e:
        print(f"Geofence SMS error: {e}")
        return False

# ─── SCORE AND FINE UPDATE ────────────────────────────────

def update_driver_score_and_fine(plate, speed, db, fine_normal=100, fine_severe=200):
    try:
        driver = db.query(Driver).filter(Driver.vehicle_plate == plate).first()
        if driver:
            if speed > 100:
                driver.safety_score = max(0, driver.safety_score - 10)
                driver.fines = (driver.fines or 0) + fine_severe
                print(f"Score -10 | Fine +KES{fine_severe} for {driver.name} → Score:{driver.safety_score} | Fines:KES{driver.fines}")
            elif speed > 80:
                driver.safety_score = max(0, driver.safety_score - 5)
                driver.fines = (driver.fines or 0) + fine_normal
                print(f"Score -5 | Fine +KES{fine_normal} for {driver.name} → Score:{driver.safety_score} | Fines:KES{driver.fines}")
            db.commit()
    except Exception as e:
        print(f"Score/fine update error: {e}")

# ─── GEOFENCE CHECK ───────────────────────────────────────

def haversine(lat1, lng1, lat2, lng2):
    R = 6371000
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlng/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def point_to_segment_distance(px, py, ax, ay, bx, by):
    R = 6371000
    # Convert to approximate metres using equirectangular
    cos_lat = math.cos(math.radians((py + ay) / 2))
    pxm = math.radians(px) * R
    pym = math.radians(py) * R * cos_lat
    axm = math.radians(ax) * R
    aym = math.radians(ay) * R * cos_lat
    bxm = math.radians(bx) * R
    bym = math.radians(by) * R * cos_lat
    dx, dy = bxm - axm, bym - aym
    if dx == 0 and dy == 0:
        return math.sqrt((pxm - axm)**2 + (pym - aym)**2)
    t = max(0, min(1, ((pxm - axm)*dx + (pym - aym)*dy) / (dx**2 + dy**2)))
    return math.sqrt((pxm - (axm + t*dx))**2 + (pym - (aym + t*dy))**2)

def check_geofences(plate, lat, lng, db):
    try:
        import json
        zones = db.query(Geofence).filter(Geofence.active == True).all()
        violations = []
        for zone in zones:
            if zone.assigned_to != "all" and zone.assigned_to != plate:
                continue

            if zone.type == "circle":
                distance = haversine(lat, lng, zone.lat, zone.lng)
                outside = distance > zone.radius
                if zone.alert_on == "exit" and outside:
                    violations.append({"zone": zone.name, "distance": round(distance), "type": "exit"})
                elif zone.alert_on == "enter" and not outside:
                    violations.append({"zone": zone.name, "distance": round(distance), "type": "enter"})

            elif zone.type == "route":
                try:
                    waypoints = json.loads(zone.points)
                    if len(waypoints) < 2:
                        continue
                    min_dist = float('inf')
                    for i in range(len(waypoints) - 1):
                        a = waypoints[i]
                        b = waypoints[i+1]
                        d = point_to_segment_distance(lat, lng, a['lat'], a['lng'], b['lat'], b['lng'])
                        if d < min_dist:
                            min_dist = d
                    outside = min_dist > zone.buffer
                    if zone.alert_on == "exit" and outside:
                        violations.append({"zone": zone.name, "distance": round(min_dist), "type": "exit"})
                    elif zone.alert_on == "enter" and not outside:
                        violations.append({"zone": zone.name, "distance": round(min_dist), "type": "enter"})
                except Exception as e:
                    print(f"Route check error: {e}")
        return violations
    except Exception as e:
        print(f"Geofence check error: {e}")
        return []
# ─── ROUTES ───────────────────────────────────────────────

@app.get("/")
def home():
    return {
        "message": "ManyangaOS is running!",
        "version": "7.0",
        "database": "connected",
        "sms": "enabled",
        "auto_scoring": "enabled",
        "fines": "enabled",
        "trip_history": "enabled",
        "geofencing": "enabled",
        "daily_reset": "midnight"
    }

# ─── VEHICLES ─────────────────────────────────────────────

@app.post("/vehicles")
def add_vehicle(vehicle: VehicleCreate):
    db = SessionLocal()
    try:
        existing = db.query(Vehicle).filter(Vehicle.plate == vehicle.plate).first()
        if existing:
            raise HTTPException(status_code=400, detail="Vehicle already exists")
        new_vehicle = Vehicle(
            plate=vehicle.plate,
            driver=vehicle.driver,
            route=vehicle.route
        )
        db.add(new_vehicle)
        db.commit()
        db.refresh(new_vehicle)
        return {"message": "Vehicle added!", "vehicle": vehicle.plate}
    finally:
        db.close()

@app.get("/vehicles")
def get_vehicles():
    db = SessionLocal()
    try:
        vehicles = db.query(Vehicle).all()
        return {
            "total": len(vehicles),
            "vehicles": [
                {
                    "id": v.id,
                    "plate": v.plate,
                    "driver": v.driver,
                    "route": v.route,
                    "speed": v.speed,
                    "status": v.status,
                    "location": {"lat": v.lat, "lng": v.lng},
                    "last_seen": v.last_seen
                } for v in vehicles
            ]
        }
    finally:
        db.close()

@app.get("/vehicles/{vehicle_id}")
def get_vehicle(vehicle_id: int):
    db = SessionLocal()
    try:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        return {
            "id": vehicle.id,
            "plate": vehicle.plate,
            "driver": vehicle.driver,
            "route": vehicle.route,
            "speed": vehicle.speed,
            "status": vehicle.status,
            "location": {"lat": vehicle.lat, "lng": vehicle.lng},
            "last_seen": vehicle.last_seen
        }
    finally:
        db.close()

@app.delete("/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int):
    db = SessionLocal()
    try:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        db.delete(vehicle)
        db.commit()
        return {"message": "Vehicle deleted!"}
    finally:
        db.close()

# ─── GPS UPDATE ───────────────────────────────────────────

@app.post("/gps-update")
def gps_update(data: GPSUpdate):
    db = SessionLocal()
    try:
        vehicle = db.query(Vehicle).filter(Vehicle.plate == data.plate).first()
        if not vehicle:
            raise HTTPException(status_code=404, detail="Vehicle not found")

        vehicle.speed = data.speed
        vehicle.lat = data.lat
        vehicle.lng = data.lng
        vehicle.status = data.status
        vehicle.last_seen = datetime.now()

        trip_point = TripPoint(
            plate=data.plate,
            lat=data.lat,
            lng=data.lng,
            speed=data.speed,
            status=data.status,
            recorded_at=datetime.now()
        )
        db.add(trip_point)
        db.commit()

        alert = None
        sms_sent = False
        geo_alerts = []

        # ── Geofence check ────────────────────────────────────
        geo_violations = check_geofences(data.plate, data.lat, data.lng, db)
        for violation in geo_violations:
            print(f"GEOFENCE: {data.plate} {violation['type']}ed zone '{violation['zone']}' — {violation['distance']}m from center (radius: {violation['radius']}m)")
            now = datetime.now()
            last_geo = vehicle.last_geo_sms
            # FIX: use total_seconds() instead of .seconds to handle gaps over 1 hour correctly
            if last_geo is None or (now - last_geo).total_seconds() > 300:
                send_sms_geofence(data.plate, vehicle.driver, violation['zone'], violation['type'])
                vehicle.last_geo_sms = now
                db.commit()
            geo_alerts.append(f"{violation['type'].upper()}: {violation['zone']}")

        # ── Speeding check ────────────────────────────────────
        if data.speed > 80:
            alert = f"SPEEDING: {data.plate} at {data.speed} km/h!"
            now = datetime.now()
            last_sms = vehicle.last_sms
            # FIX: use total_seconds() instead of .seconds
            if last_sms is None or (now - last_sms).total_seconds() > 300:
                sms_sent = send_sms_alert(
                    data.plate,
                    vehicle.driver,
                    data.speed,
                    vehicle.route
                )
                if sms_sent:
                    vehicle.last_sms = now
                    db.commit()
            update_driver_score_and_fine(data.plate, data.speed, db)

        return {
            "message": "GPS updated!",
            "alert": alert,
            "sms_sent": sms_sent,
            "geo_alerts": geo_alerts
        }
    finally:
        db.close()

# ─── ALERTS & SUMMARY ─────────────────────────────────────

@app.get("/alerts")
def get_alerts():
    db = SessionLocal()
    try:
        vehicles = db.query(Vehicle).all()
        alerts = []
        for v in vehicles:
            if v.speed > 80:
                alerts.append({
                    "plate": v.plate,
                    "driver": v.driver,
                    "alert": "Speeding",
                    "speed": v.speed,
                    "time": v.last_seen
                })
        return {"total_alerts": len(alerts), "alerts": alerts}
    finally:
        db.close()

@app.get("/summary")
def get_summary():
    db = SessionLocal()
    try:
        vehicles = db.query(Vehicle).all()
        drivers = db.query(Driver).all()
        total_fines = sum(d.fines or 0 for d in drivers)
        return {
            "total_vehicles": len(vehicles),
            "moving": len([v for v in vehicles if v.status == "moving"]),
            "speeding": len([v for v in vehicles if v.speed > 80]),
            "parked": len([v for v in vehicles if v.status == "parked"]),
            "total_fines_today": total_fines,
            "generated_at": datetime.now().isoformat()
        }
    finally:
        db.close()

# ─── DRIVERS ──────────────────────────────────────────────

@app.post("/drivers")
def add_driver(driver: DriverCreate):
    db = SessionLocal()
    try:
        existing = db.query(Driver).filter(Driver.phone == driver.phone).first()
        if existing:
            raise HTTPException(status_code=400, detail="Driver already exists")
        new_driver = Driver(
            name=driver.name,
            phone=driver.phone,
            license=driver.license,
            vehicle_plate=driver.vehicle_plate
        )
        db.add(new_driver)
        vehicle = db.query(Vehicle).filter(Vehicle.plate == driver.vehicle_plate).first()
        if vehicle:
            vehicle.driver = driver.name
        db.commit()
        db.refresh(new_driver)
        return {"message": "Driver added!", "driver": driver.name}
    finally:
        db.close()

@app.get("/drivers")
def get_drivers():
    db = SessionLocal()
    try:
        drivers = db.query(Driver).all()
        return {
            "total": len(drivers),
            "drivers": [
                {
                    "id": d.id,
                    "name": d.name,
                    "phone": d.phone,
                    "license": d.license,
                    "vehicle_plate": d.vehicle_plate,
                    "safety_score": d.safety_score,
                    "fines": d.fines or 0,
                    "trips_today": d.trips_today,
                    "joined": d.joined
                } for d in drivers
            ]
        }
    finally:
        db.close()

@app.get("/drivers/{driver_id}")
def get_driver(driver_id: int):
    db = SessionLocal()
    try:
        driver = db.query(Driver).filter(Driver.id == driver_id).first()
        if not driver:
            raise HTTPException(status_code=404, detail="Driver not found")
        return {
            "id": driver.id,
            "name": driver.name,
            "phone": driver.phone,
            "license": driver.license,
            "vehicle_plate": driver.vehicle_plate,
            "safety_score": driver.safety_score,
            "fines": driver.fines or 0,
            "trips_today": driver.trips_today,
            "joined": driver.joined
        }
    finally:
        db.close()

@app.delete("/drivers/{driver_id}")
def delete_driver(driver_id: int):
    db = SessionLocal()
    try:
        driver = db.query(Driver).filter(Driver.id == driver_id).first()
        if not driver:
            raise HTTPException(status_code=404, detail="Driver not found")
        db.delete(driver)
        db.commit()
        return {"message": "Driver deleted!"}
    finally:
        db.close()

# FIX: score now comes from a proper Pydantic request body
@app.put("/drivers/{driver_id}/score")
def update_score(driver_id: int, body: ScoreUpdate):
    db = SessionLocal()
    try:
        driver = db.query(Driver).filter(Driver.id == driver_id).first()
        if not driver:
            raise HTTPException(status_code=404, detail="Driver not found")
        driver.safety_score = max(0, min(100, body.score))
        db.commit()
        return {"message": "Score updated!", "safety_score": driver.safety_score}
    finally:
        db.close()

# ─── LEADERBOARD ──────────────────────────────────────────

@app.get("/leaderboard")
def get_leaderboard():
    db = SessionLocal()
    try:
        drivers = db.query(Driver).order_by(Driver.safety_score.desc()).all()
        return {
            "leaderboard": [
                {
                    "rank": i + 1,
                    "id": d.id,
                    "name": d.name,
                    "vehicle_plate": d.vehicle_plate,
                    "phone": d.phone,
                    "safety_score": d.safety_score,
                    "fines": d.fines or 0,
                    "award": i < 3
                } for i, d in enumerate(drivers)
            ]
        }
    finally:
        db.close()

# ─── TRIP HISTORY ─────────────────────────────────────────

@app.get("/trips/{plate}")
def get_trip_history(plate: str, date: str = None):
    db = SessionLocal()
    try:
        query = db.query(TripPoint).filter(TripPoint.plate == plate)
        if date:
            day_start = datetime.strptime(date, "%Y-%m-%d")
            day_end = day_start.replace(hour=23, minute=59, second=59)
            query = query.filter(
                TripPoint.recorded_at >= day_start,
                TripPoint.recorded_at <= day_end
            )
        else:
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            query = query.filter(TripPoint.recorded_at >= today)
        points = query.order_by(TripPoint.recorded_at.asc()).all()
        return {
            "plate": plate,
            "total_points": len(points),
            "points": [
                {
                    "lat": p.lat,
                    "lng": p.lng,
                    "speed": p.speed,
                    "status": p.status,
                    "time": p.recorded_at.strftime("%H:%M:%S")
                } for p in points
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.get("/trips/{plate}/dates")
def get_trip_dates(plate: str):
    db = SessionLocal()
    try:
        points = db.query(TripPoint).filter(TripPoint.plate == plate).all()
        dates = list(set([p.recorded_at.strftime("%Y-%m-%d") for p in points]))
        dates.sort(reverse=True)
        return {"plate": plate, "dates": dates}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.delete("/trips/{plate}")
def clear_trip_history(plate: str):
    db = SessionLocal()
    try:
        db.query(TripPoint).filter(TripPoint.plate == plate).delete()
        db.commit()
        return {"message": f"Trip history cleared for {plate}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

# ─── GEOFENCING ───────────────────────────────────────────

@app.post("/geofences")
def create_geofence(data: GeofenceCreate):
    db = SessionLocal()
    try:
        new_zone = Geofence(
            name=data.name,
            lat=data.lat,
            lng=data.lng,
            radius=data.radius,
            assigned_to=data.assigned_to,
            alert_on=data.alert_on
        )
        db.add(new_zone)
        db.commit()
        db.refresh(new_zone)
        return {"message": "Geofence created!", "id": new_zone.id}
    finally:
        db.close()

@app.get("/geofences")
def get_geofences():
    db = SessionLocal()
    zones = db.query(Geofence).filter(Geofence.active == True).all()
    db.close()
    return {
        "total": len(zones),
        "geofences": [
            {
                "id": z.id,
                "name": z.name,
                "type": z.type,
                "lat": z.lat,
                "lng": z.lng,
                "radius": z.radius,
                "points": z.points,
                "buffer": z.buffer,
                "assigned_to": z.assigned_to,
                "alert_on": z.alert_on,
                "active": z.active,
                "created_at": z.created_at
            } for z in zones
        ]
    }

@app.delete("/geofences/{zone_id}")
def delete_geofence(zone_id: int):
    db = SessionLocal()
    try:
        zone = db.query(Geofence).filter(Geofence.id == zone_id).first()
        if not zone:
            raise HTTPException(status_code=404, detail="Geofence not found")
        db.delete(zone)
        db.commit()
        return {"message": "Geofence deleted!"}
    finally:
        db.close()

# ─── RESET ────────────────────────────────────────────────

@app.post("/reset-scores")
def manual_reset():
    reset_scores_daily()
    return {"message": "All driver scores and fines reset successfully!"}