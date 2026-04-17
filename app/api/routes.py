from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db import models
import cv2
import numpy as np
import base64
import json
import datetime
import os
import pandas as pd
import asyncio
from typing import List

router = APIRouter()
# Connection Manager for Broadcasting
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        if not self.active_connections:
            return
            
        # Parallel broadcasting to prevent one slow client from blocking others
        failed_connections = []
        async def send_message(connection: WebSocket):
            try:
                await connection.send_text(message)
            except Exception:
                failed_connections.append(connection)

        await asyncio.gather(*(send_message(conn) for conn in self.active_connections))
        
        # Cleanup failed connections
        for conn in failed_connections:
            self.disconnect(conn)

manager = ConnectionManager()

_face_processor = None

def get_face_processor():
    global _face_processor
    if _face_processor is None:
        print("Initializing FaceProcessor (Deep Lazy Load)...")
        from app.core.engine import FaceProcessor
        _face_processor = FaceProcessor()
    return _face_processor

@router.get("/today_attendees")
def get_today_attendees(db: Session = Depends(get_db)):
    today = datetime.date.today()
    logs = db.query(models.Attendance, models.Student).join(models.Student).filter(models.Attendance.date == today).order_by(models.Attendance.time.desc()).all()
    result = []
    for attendance, student in logs:
        result.append({
            "name": student.name,
            "id": student.id,
            "time": attendance.time.strftime("%H:%M:%S"),
            "status": attendance.status
        })
    return result


@router.post("/register")
async def register_student(
    student_id: str = Form(...),
    name: str = Form(...),
    email: str = Form(None),
    department: str = Form(None),
    db: Session = Depends(get_db)
):
    # Check if student exists
    db_student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if db_student:
        raise HTTPException(status_code=400, detail="Student ID already registered")
    
    new_student = models.Student(id=student_id, name=name, email=email, department=department)
    db.add(new_student)
    db.commit()
    return {"message": "Student metadata registered. Please capture faces now."}

@router.post("/upload_samples/{student_id}")
async def upload_samples(student_id: str, files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    samples = []
    for file in files:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        samples.append(img)
        
        # Save sample image
        save_path = f"data/faces/{student_id}"
        os.makedirs(save_path, exist_ok=True)
        cv2.imwrite(f"{save_path}/{len(os.listdir(save_path))}.jpg", img)

    success, msg = get_face_processor().register_user(student_id, samples)
    if success:
        return {"message": msg}
    else:
        # If registration fails, remove the partial data/metadata
        db_student = db.query(models.Student).filter(models.Student.id == student_id).first()
        if db_student:
            db.delete(db_student)
            db.commit()
            
        shutil_path = f"data/faces/{student_id}"
        if os.path.exists(shutil_path):
            import shutil
            shutil.rmtree(shutil_path)
        raise HTTPException(status_code=400, detail=msg)

@router.get("/attendance_count")
def get_attendance_count(db: Session = Depends(get_db)):
    today = datetime.date.today()
    count = db.query(models.Attendance).filter(models.Attendance.date == today).count()
    return {"count": count}

@router.get("/logs")
def get_logs(db: Session = Depends(get_db)):
    logs = db.query(models.Attendance, models.Student).join(models.Student).order_by(models.Attendance.date.desc(), models.Attendance.time.desc()).all()
    result = []
    for attendance, student in logs:
        result.append({
            "id": attendance.id,
            "student_id": student.id,
            "name": student.name,
            "date": attendance.date.strftime("%Y-%m-%d"),
            "time": attendance.time.strftime("%H:%M:%S"),
            "status": attendance.status
        })
    return result

@router.get("/student_summary")
def get_student_summary(db: Session = Depends(get_db)):
    students = db.query(models.Student).all()
    result = []
    for s in students:
        total_punches = db.query(models.Attendance).filter(models.Attendance.student_id == s.id).count()
        last_punch = db.query(models.Attendance).filter(models.Attendance.student_id == s.id).order_by(models.Attendance.time.desc()).first()
        result.append({
            "id": s.id,
            "name": s.name,
            "department": s.department,
            "total_punches": total_punches,
            "last_punch": last_punch.time.strftime("%Y-%m-%d %H:%M") if last_punch else "Never"
        })
    return result

@router.get("/student_history/{student_id}")
def get_student_history(student_id: str, db: Session = Depends(get_db)):
    logs = db.query(models.Attendance).filter(models.Attendance.student_id == student_id).order_by(models.Attendance.date.desc(), models.Attendance.time.desc()).all()
    result = []
    for attendance in logs:
        result.append({
            "date": attendance.date.strftime("%Y-%m-%d"),
            "time": attendance.time.strftime("%H:%M:%S"),
            "status": attendance.status
        })
    return result

@router.get("/export")
def export_logs(db: Session = Depends(get_db)):
    logs = db.query(models.Attendance, models.Student).join(models.Student).all()
    data = []
    for attendance, student in logs:
        data.append({
            "Roll No": student.id,
            "Name": student.name,
            "Date": attendance.date,
            "Time": attendance.time.strftime("%H:%M:%S"),
            "Status": attendance.status
        })
    df = pd.DataFrame(data)
    export_path = "data/attendance_report.csv"
    df.to_csv(export_path, index=False)
    return {"message": f"Report exported to {export_path}", "path": export_path}

@router.websocket("/ws/attendance")
async def attendance_socket(websocket: WebSocket, db: Session = Depends(get_db)):
    await manager.connect(websocket)
    print("Client joined attendance broadcast network")
    try:
        # Session-based verification state
        verification_state = {} # student_id: {"hits": 0, "blinked": False}

        while True:
            # Receive base64 encoded frame from frontend
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # HEARTBEAT: Ignore ping messages
            if message.get('type') == 'ping':
                continue
            
            # Decode image
            if 'image' not in message:
                continue
                
            img_data = base64.b64decode(message['image'].split(',')[1])
            nparr = np.frombuffer(img_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            # Recognize faces (Non-blocking thread offload)
            results = await asyncio.to_thread(get_face_processor().recognize_face, frame)
            
            # Mark attendance if identity found
            for res in results:
                student_id = res['identity']
                
                if student_id == "Unknown":
                    continue
                    
                # Initialization session state
                if student_id not in verification_state:
                    verification_state[student_id] = {"hits": 0, "blinked": False}
                
                state = verification_state[student_id]
                state["hits"] += 1
                if res['liveness']['blinking']:
                    state["blinked"] = True
                
                # Log progress
                print(f"Student: {student_id} | Hits: {state['hits']}/1 | Blinked: {state['blinked']}")

                # Instant Response Strategy (1 hit) - Liveness Disabled
                if state['hits'] >= 1:
                    today = datetime.date.today()
                    # Punch-in / Punch-out Logic - STABILITY UPDATE (2min cooldown)
                    last_record = db.query(models.Attendance).filter(
                        models.Attendance.student_id == student_id,
                        models.Attendance.date == today
                    ).order_by(models.Attendance.time.desc()).first()
                    
                    punch_count = db.query(models.Attendance).filter(
                        models.Attendance.student_id == student_id,
                        models.Attendance.date == today
                    ).count()

                    # Check for accidental double-punch (2 minute cooldown)
                    if last_record:
                        last_punch_time = last_record.time
                        if (datetime.datetime.utcnow() - last_punch_time).total_seconds() < 120:
                            res['status'] = "Cooldown Active (2m)"
                            continue

                    if punch_count == 0:
                        new_attendance = models.Attendance(student_id=student_id, status="Check-in")
                        db.add(new_attendance)
                        db.commit()
                        res['status'] = "Check-in Successful!"
                        verification_state[student_id] = {"hits": 0, "blinked": False}
                    elif punch_count == 1:
                        new_attendance = models.Attendance(student_id=student_id, status="Check-out")
                        db.add(new_attendance)
                        db.commit()
                        res['status'] = "Check-out Successful!"
                        verification_state[student_id] = {"hits": 0, "blinked": False}
                    else:
                        res['status'] = "Already Checked-out"

                    # GUARANTEED SYNC: Broadcast update event to all dashboards
                    if "Successful" in res['status']:
                        await manager.broadcast(json.dumps({"type": "attendance_update"}))
                else:
                    res['status'] = f"Verifying... ({state['hits']}/5)"

            # Broadcast results to all connected clients (Dashboard + Terminal)
            await manager.broadcast(json.dumps(results))
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        print("Client left broadcast network")
    except Exception as e:
        import traceback
        print(f"WS Error: {e}")
        traceback.print_exc()
        await websocket.close()
