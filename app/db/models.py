from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Date
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

Base = declarative_base()

class Student(Base):
    __tablename__ = 'students'
    
    id = Column(String, primary_key=True) # Roll Number or Unique ID
    name = Column(String, nullable=False)
    email = Column(String)
    department = Column(String)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    attendance_records = relationship("Attendance", back_populates="student")

class Attendance(Base):
    __tablename__ = 'attendance'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String, ForeignKey('students.id'))
    date = Column(Date, default=datetime.date.today)
    time = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String, default="Present")
    
    student = relationship("Student", back_populates="attendance_records")
