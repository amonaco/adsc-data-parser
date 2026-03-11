from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Message(Base):
    __tablename__ = 'messages'
    id = Column(Integer, primary_key=True)
    registration = Column(String)
    icao_id = Column(String)
    atsu_address = Column(String)
    channel_freq = Column(Integer)
    raw = Column(Text)
    crc = Column(String)

class Tag(Base):
    __tablename__ = 'tags'
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, ForeignKey('messages.id'))
    tag_number = Column(Integer)
    tag_name = Column(String)
    raw_value = Column(String)
    details_json = Column(Text)

class BasicReport(Base):
    __tablename__ = 'basic_reports'
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, ForeignKey('messages.id'))
    latitude = Column(Float)
    longitude = Column(Float)
    altitude = Column(Float)
    timestamp = Column(String)
    position_accuracy = Column(String)
    nav_redundancy = Column(String)
    tcas = Column(String)
    raw_details = Column(Text)

class PredictedRoute(Base):
    __tablename__ = 'predicted_route'
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, ForeignKey('messages.id'))
    next_lat = Column(Float)
    next_lon = Column(Float)
    next_alt = Column(Float)
    next_eta = Column(String)
    nextp1_lat = Column(Float)
    nextp1_lon = Column(Float)
    nextp1_alt = Column(Float)
    raw_details = Column(Text)

class Meteorological(Base):
    __tablename__ = 'meteorological'
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, ForeignKey('messages.id'))
    wind_speed = Column(Float)
    true_wind_direction = Column(Float)
    temperature = Column(Float)
    raw_details = Column(Text)
