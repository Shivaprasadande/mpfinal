from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime

Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(String, index=True)
    rank = Column(Integer)
    score = Column(Float)
    priority = Column(String)
    disease = Column(String)
    vitals = Column(JSON)
    uploaded_at = Column(DateTime, default=datetime.datetime.utcnow)

def init_db(db_url: str = "sqlite:///mpkitsw.db"):
    engine = create_engine(db_url, future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)
