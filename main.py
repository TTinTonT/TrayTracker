from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from sqlalchemy import create_engine, Column, String, DateTime, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import json
import os

# Database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./tray_tracker.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Models
class Tray(Base):
    __tablename__ = "trays"
    
    id = Column(Integer, primary_key=True, index=True)
    serial_number = Column(String, unique=True, index=True)
    current_station = Column(String)  # "ETF" or "MTF"
    verified_by_etf = Column(String, default="false")  # "true" or "false"
    verified_by_mtf = Column(String, default="false")  # "true" or "false"
    pending_verification_from = Column(String, default=None)  # Track which station OUT from, waiting for IN to verify
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    history = Column(String, default="[]")  # JSON array of station movements

# Create tables
Base.metadata.create_all(bind=engine)

# Migration: Add pending_verification_from column if it doesn't exist
def migrate_add_pending_verification():
    """Add pending_verification_from column to existing database"""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    columns = [col['name'] for col in inspector.get_columns('trays')]
    
    if 'pending_verification_from' not in columns:
        with engine.connect() as conn:
            conn.execute(text('ALTER TABLE trays ADD COLUMN pending_verification_from VARCHAR'))
            conn.commit()
        print("Migration: Added pending_verification_from column")

# Run migration
try:
    migrate_add_pending_verification()
except Exception as e:
    print(f"Migration note: {e}")
    print("If this is a new database, the column will be created automatically.")

# Pydantic models
class TrayScan(BaseModel):
    serial_number: str
    station: str  # "ETF" or "MTF"
    action: str  # "IN" or "OUT"

class TrayOutAction(BaseModel):
    serial_number: str
    from_station: str
    to_station: Optional[str] = None  # "ETF", "MTF", or None for delete

class RescanRequest(BaseModel):
    station: str
    scanned_sns: List[str]

# FastAPI app
app = FastAPI(title="Tray Tracker - RPA Orchestrator")

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Helper functions
def update_tray_history(db: Session, tray: Tray, action: str, from_station: str, to_station: str = None):
    """Update tray movement history"""
    import json
    history = json.loads(tray.history) if tray.history else []
    history.append({
        "action": action,
        "from_station": from_station,
        "to_station": to_station,
        "timestamp": datetime.utcnow().isoformat()
    })
    tray.history = json.dumps(history)

def group_similar_trays(trays: List[Tray]) -> dict:
    """Group trays by similar prefix (first 6-7 digits)"""
    groups = {}
    for tray in trays:
        # Group by first 6 digits
        prefix = tray.serial_number[:6] if len(tray.serial_number) >= 6 else tray.serial_number
        if prefix not in groups:
            groups[prefix] = []
        groups[prefix].append(tray)
    
    # Sort each group
    for prefix in groups:
        groups[prefix].sort(key=lambda x: x.serial_number)
    
    return groups

# API Endpoints
@app.get("/")
async def read_root():
    """Serve the main HTML page"""
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.post("/api/scan/in")
async def scan_in(scan: TrayScan, db: Session = Depends(get_db)):
    """Scan tray IN to a station"""
    if len(scan.serial_number) != 13:
        raise HTTPException(status_code=400, detail="Serial number must be 13 digits")
    
    # Check if tray exists
    tray = db.query(Tray).filter(Tray.serial_number == scan.serial_number).first()
    
    if scan.action == "IN":
        if tray:
            # Tray exists, update station
            old_station = tray.current_station
            tray.current_station = scan.station
            
            # Logic verify: chỉ verify khi OUT từ station A và IN vào station B (A != B)
            if tray.pending_verification_from and tray.pending_verification_from != scan.station:
                # Tray đã OUT từ pending_verification_from và đang IN vào station khác -> VERIFY
                tray.verified_by_etf = "true"
                tray.verified_by_mtf = "true"
                tray.pending_verification_from = None
                update_tray_history(db, tray, "IN_VERIFY", old_station, scan.station)
            else:
                # Reset verify về false (scan lại, hoặc IN vào cùng station, hoặc không có pending)
                tray.verified_by_etf = "false"
                tray.verified_by_mtf = "false"
                tray.pending_verification_from = None
                update_tray_history(db, tray, "IN", old_station, scan.station)
        else:
            # New tray - không verify
            tray = Tray(
                serial_number=scan.serial_number,
                current_station=scan.station,
                verified_by_etf="false",
                verified_by_mtf="false",
                pending_verification_from=None
            )
            update_tray_history(db, tray, "IN", None, scan.station)
            db.add(tray)
        
        tray.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(tray)
        
        # Broadcast update
        await manager.broadcast({"type": "tray_updated", "data": get_tray_dict(tray)})
        
        return {"success": True, "tray": get_tray_dict(tray), "is_verified": check_verification(tray)}
    
    raise HTTPException(status_code=400, detail="Invalid action")

@app.post("/api/scan/out")
async def scan_out(action: TrayOutAction, db: Session = Depends(get_db)):
    """Scan tray OUT from a station"""
    tray = db.query(Tray).filter(Tray.serial_number == action.serial_number).first()
    
    if not tray:
        # Tray doesn't exist - create it at destination station (allow scanning SN not in list)
        if action.to_station is None:
            raise HTTPException(status_code=400, detail="Cannot delete non-existent tray")
        
        tray = Tray(
                serial_number=action.serial_number,
                current_station=action.to_station,
                verified_by_etf="false",
                verified_by_mtf="false",
                pending_verification_from=None
            )
        update_tray_history(db, tray, "OUT_CREATED_AT", action.from_station, action.to_station)
        db.add(tray)
        db.commit()
        db.refresh(tray)
        
        await manager.broadcast({"type": "tray_updated", "data": get_tray_dict(tray)})
        return {"success": True, "tray": get_tray_dict(tray), "is_verified": check_verification(tray), "created": True}
    
    # Tray exists - check if it's at the from_station
    if tray.current_station != action.from_station:
        # Tray is not at from_station, but allow moving anyway (user might be scanning from different location)
        # Just move it to destination
        old_station = tray.current_station
        tray.current_station = action.to_station if action.to_station else old_station
        
        if action.to_station:
            # Reset verify và set pending_verification_from
            tray.verified_by_etf = "false"
            tray.verified_by_mtf = "false"
            tray.pending_verification_from = old_station  # Đã OUT từ old_station, chờ IN vào action.to_station để verify
            update_tray_history(db, tray, f"OUT_MOVED_FROM_{old_station}", old_station, action.to_station)
        else:
            # Delete
            update_tray_history(db, tray, "DELETE", old_station, None)
            db.delete(tray)
            db.commit()
            await manager.broadcast({"type": "tray_deleted", "serial_number": action.serial_number})
            return {"success": True, "action": "deleted"}
    else:
        # Tray is at from_station - normal OUT flow
        if action.to_station is None:
            # Delete tray
            update_tray_history(db, tray, "DELETE", action.from_station, None)
            db.delete(tray)
            db.commit()
            
            await manager.broadcast({"type": "tray_deleted", "serial_number": action.serial_number})
            return {"success": True, "action": "deleted"}
        else:
            # Move to another station - OUT từ from_station
            old_station = tray.current_station
            tray.current_station = action.to_station
            
            # Reset verify và set pending_verification_from để chờ IN vào action.to_station
            tray.verified_by_etf = "false"
            tray.verified_by_mtf = "false"
            tray.pending_verification_from = action.from_station  # Đã OUT từ from_station, chờ IN vào action.to_station để verify
            
            # Mark in history as moved from old station
            update_tray_history(db, tray, f"OUT_MOVED_FROM_{old_station}", old_station, action.to_station)
    
    tray.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(tray)
    
    await manager.broadcast({"type": "tray_updated", "data": get_tray_dict(tray)})
    return {"success": True, "tray": get_tray_dict(tray), "is_verified": check_verification(tray)}

@app.post("/api/rescan")
async def rescan_everything(request: RescanRequest, db: Session = Depends(get_db)):
    """Rescan all trays at a station"""
    # Remove duplicate SNs from the request
    unique_sns = list(dict.fromkeys(request.scanned_sns))  # Preserves order while removing duplicates
    
    # Get current trays at station
    current_trays = db.query(Tray).filter(Tray.current_station == request.station).all()
    current_sns = {tray.serial_number for tray in current_trays}
    new_sns = set(unique_sns)
    
    # Calculate differences
    removed = current_sns - new_sns
    added = new_sns - current_sns
    unchanged = current_sns & new_sns
    
    return {
        "before": sorted(list(current_sns)),
        "after": sorted(list(new_sns)),
        "removed": sorted(list(removed)),
        "added": sorted(list(added)),
        "unchanged": sorted(list(unchanged))
    }

@app.post("/api/rescan/confirm")
async def confirm_rescan(request: RescanRequest, db: Session = Depends(get_db)):
    """Confirm and apply rescan changes"""
    # Remove duplicate SNs from the request
    unique_sns = list(dict.fromkeys(request.scanned_sns))  # Preserves order while removing duplicates
    
    # Remove trays that are no longer at this station
    current_trays = db.query(Tray).filter(Tray.current_station == request.station).all()
    for tray in current_trays:
        if tray.serial_number not in unique_sns:
            # Remove from current station (set to None or delete based on business logic)
            # For now, we'll just remove them
            update_tray_history(db, tray, "RESCAN_REMOVED", request.station, None)
            db.delete(tray)
    
    # Process each unique SN
    for sn in unique_sns:
        tray = db.query(Tray).filter(Tray.serial_number == sn).first()
        if not tray:
            # Create new tray - không verify
            tray = Tray(
                serial_number=sn,
                current_station=request.station,
                verified_by_etf="false",
                verified_by_mtf="false",
                pending_verification_from=None
            )
            update_tray_history(db, tray, "RESCAN_ADDED", None, request.station)
            db.add(tray)
        else:
            # Update existing tray - move it to current station
            old_station = tray.current_station
            tray.current_station = request.station
            
            # Reset verify vì rescan là action khác, không phải OUT -> IN flow
            tray.verified_by_etf = "false"
            tray.verified_by_mtf = "false"
            tray.pending_verification_from = None
            
            # Only update history if station actually changed
            if old_station != request.station:
                update_tray_history(db, tray, "RESCAN_UPDATED", old_station, request.station)
            else:
                # Tray already at this station, just update timestamp
                tray.updated_at = datetime.utcnow()
    
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    # Broadcast update
    await manager.broadcast({"type": "rescan_completed", "station": request.station})
    
    return {"success": True}

@app.get("/api/trays")
async def get_trays(station: Optional[str] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    """Get all trays, optionally filtered by station or search"""
    query = db.query(Tray)
    
    if station:
        query = query.filter(Tray.current_station == station)
    
    if search:
        query = query.filter(Tray.serial_number.contains(search))
    
    trays = query.all()
    
    # Group similar trays
    grouped = group_similar_trays(trays)
    
    # Convert to dict format
    result = {}
    for prefix, tray_list in grouped.items():
        result[prefix] = [get_tray_dict(tray) for tray in tray_list]
    
    return {
        "trays": [get_tray_dict(tray) for tray in trays],
        "grouped": result,
        "total": len(trays)
    }

def get_tray_dict(tray: Tray) -> dict:
    """Convert tray model to dict"""
    return {
        "id": tray.id,
        "serial_number": tray.serial_number,
        "current_station": tray.current_station,
        "verified_by_etf": tray.verified_by_etf == "true",
        "verified_by_mtf": tray.verified_by_mtf == "true",
        "is_verified": check_verification(tray),
        "created_at": tray.created_at.isoformat() if tray.created_at else None,
        "updated_at": tray.updated_at.isoformat() if tray.updated_at else None,
        "history": json.loads(tray.history) if tray.history else []
    }

def check_verification(tray: Tray) -> bool:
    """Check if tray is verified by both stations"""
    return tray.verified_by_etf == "true" and tray.verified_by_mtf == "true"

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Echo back or handle client messages if needed
            await websocket.send_json({"type": "pong", "data": data})
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Mount static files
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

