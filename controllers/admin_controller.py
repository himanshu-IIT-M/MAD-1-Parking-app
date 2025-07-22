from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models.parking_lot import ParkingLot
from models.parking_spot import ParkingSpot
from models.reservation import Reservation
from models.user import User
from models import db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# Decorator to restrict access to admin only
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash("Admin access required.",'danger')
            return redirect(url_for('user.login'))
        return f(*args, **kwargs)
    return wrapped

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    lots = ParkingLot.query.all()
    users = User.query.filter_by(role='user').all()

    # Stats for overall summary
    total_spots = sum(lot.max_number_of_spots for lot in lots)
    occupied = sum(len([spot for spot in lot.spots if spot.status == 'O']) for lot in lots)
    available = sum(len([spot for spot in lot.spots if spot.status == 'A']) for lot in lots)

    # For the chart: lot names and occupied counts
    lot_names = [lot.prime_location_name for lot in lots]
    lot_occupied = [
        len([spot for spot in lot.spots if spot.status == 'O'])
        for lot in lots
    ]

    return render_template('admin_dashboard.html',
                           lots=lots,
                           users=users,
                           total_spots=total_spots,
                           occupied_spots=occupied,
                           available_spots=available,
                           lot_names=lot_names,
                           lot_occupied=lot_occupied
    )


@admin_bp.route('/lots/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_lot():
    if request.method == 'POST':
        name = request.form['prime_location_name']
        price = float(request.form['price'])
        address = request.form['address']
        pin_code = request.form['pin_code']
        max_spots = int(request.form['max_number_of_spots'])

        lot = ParkingLot(
            prime_location_name=name,
            price=price,
            address=address,
            pin_code=pin_code,
            max_number_of_spots=max_spots
        )
        db.session.add(lot)
        db.session.commit()

        # Create associated parking spots
        for _ in range(max_spots):
            spot = ParkingSpot(lot_id=lot.id, status='A')
            db.session.add(spot)
        db.session.commit()
        flash('Parking Lot created successfully!','success')
        return redirect(url_for('admin.dashboard'))
    return render_template('admin_create_lot.html')

@admin_bp.route('/lots/<int:lot_id>/spots', methods=['GET'])
@login_required
@admin_required
def lot_spots(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    q = request.args.get('q', '').strip()
    spots_query = ParkingSpot.query.filter_by(lot_id=lot_id)
    if q:
        if q.lower() in ['a', 'available']:
            spots_query = spots_query.filter_by(status='A')
        elif q.lower() in ['o', 'occupied']:
            spots_query = spots_query.filter_by(status='O')
        else:
            spots_query = spots_query.filter(ParkingSpot.id == int(q))  # Ensure correct int comparison
    spots = spots_query.all()

    # Build spot_details:
    from models.reservation import Reservation
    from models.user import User

    spot_details = []
    for spot in spots:
        current_res = Reservation.query.filter_by(spot_id=spot.id, leaving_timestamp=None).first()
        user = None
        if current_res:
            user = User.query.get(current_res.user_id)
        # If using vehicle_number or similar in Reservation, you can include it here as well
        spot_details.append({
            'spot': spot,
            'reservation': current_res,
            'user': user
        })

    return render_template('admin_lot_spots.html', lot=lot, spot_details=spot_details, query=q)



@admin_bp.route('/lots/delete/<int:lot_id>', methods=['POST'])
@login_required
@admin_required
def delete_lot(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    # Delete only if all spots are available
    occupied_spots = ParkingSpot.query.filter_by(lot_id=lot_id, status='O').count()
    if occupied_spots > 0:
        flash('Cannot delete lot with occupied spots.','danger')
        return redirect(url_for('admin.dashboard'))
    # Delete spots then lot
    ParkingSpot.query.filter_by(lot_id=lot_id).delete()
    db.session.delete(lot)
    db.session.commit()
    flash('Parking Lot deleted.','success')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/users', methods=['GET'])
@login_required
@admin_required
def view_users():
    q = request.args.get('q', '').strip()
    if q:
        users = User.query.filter(
            (User.name.ilike(f'%{q}%')) |
            (User.email.ilike(f'%{q}%')) |
            (User.address.ilike(f'%{q}%')) |
            (User.pin_code.ilike(f'%{q}%'))
        ).filter_by(role='user').all()
    else:
        users = User.query.filter_by(role='user').all()
    return render_template('admin_users.html', users=users, query=q)


