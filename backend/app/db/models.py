from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Float, ForeignKey, DateTime, func
from typing import List
import datetime

class Base(DeclarativeBase):
    pass

class Mandi(Base):
    __tablename__ = "mandis"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, unique=True, index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    
    prices: Mapped[List["MandiPrice"]] = relationship(back_populates="mandi", cascade="all, delete-orphan")

class Commodity(Base):
    __tablename__ = "commodities"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, unique=True, index=True)
    
    prices: Mapped[List["MandiPrice"]] = relationship(back_populates="commodity", cascade="all, delete-orphan")

class MandiPrice(Base):
    __tablename__ = "mandi_prices"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    mandi_id: Mapped[int] = mapped_column(ForeignKey("mandis.id"))
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"))
    price: Mapped[float] = mapped_column(Float)
    last_updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    mandi: Mapped["Mandi"] = relationship(back_populates="prices")
    commodity: Mapped["Commodity"] = relationship(back_populates="prices")
