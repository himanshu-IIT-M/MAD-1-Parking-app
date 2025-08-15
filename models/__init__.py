from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.user import User
from models.parking_lot import ParkingLot
from models.parking_spot import ParkingSpot
from models.reservation import Reservation
