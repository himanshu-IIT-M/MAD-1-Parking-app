from models import db

class ParkingSpot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey('parking_lot.id'), nullable=False)
    status = db.Column(db.String(1), nullable=False, default='A')  # 'A' = available, 'O' = occupied

    reservations = db.relationship('Reservation', backref='spot', lazy=True)

    def __repr__(self):
        return f'<ParkingSpot {self.id} in Lot {self.lot_id} Status: {self.status}>'
