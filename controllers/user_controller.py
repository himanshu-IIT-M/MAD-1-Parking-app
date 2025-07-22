from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from models.user import User
from models import db
from models.parking_lot import ParkingLot
from models.parking_spot import ParkingSpot
from models.reservation import Reservation
from datetime import datetime
from werkzeug.security import check_password_hash
from flask_login import LoginManager

user_bp = Blueprint('user', __name__, url_prefix='/user')

# Registration
@user_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        name = request.form.get('name', '').strip()
        address = request.form.get('address', '').strip()
        pin_code = request.form.get('pin_code', '').strip()
        phone = request.form.get('phone', '').strip()

        if not all([email, password, name, address, pin_code, phone]):
            flash('All fields are required.','danger')
            return redirect(url_for('user.register'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered.','danger')
            return redirect(url_for('user.register'))

        user = User(email=email, role='user', name=name, address=address, pin_code=pin_code, phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please log in.','success')
        return redirect(url_for('user.login'))

    return render_template('register.html')


# Login
@user_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            if user.role == "admin":
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('user.dashboard'))
        else:
            flash('Invalid email or password.','danger')
            return redirect(url_for('user.login'))
    return render_template('login.html')



# Logout
@user_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.','success')
    return redirect(url_for('user.login'))

# User Dashboard (protected)
@user_bp.route('/dashboard')
@login_required
def dashboard():
    # Fetch active (ongoing) reservation
    active_reservation = Reservation.query.filter_by(user_id=current_user.id, leaving_timestamp=None).first()

    # Fetch all reservations (history)
    reservations = Reservation.query.filter_by(user_id=current_user.id).order_by(Reservation.parking_timestamp.desc()).all()

    # Calculate total visits and total money spent
    total_visits = len(reservations)
    total_spent = sum(r.parking_cost or 0 for r in reservations)

    # Prepare data for a usage-over-time chart (monthly or daily summary)
    # Simple example: aggregate total parking duration by day for last 30 days
    from collections import defaultdict
    import datetime

    usage_data = defaultdict(float)
    today = datetime.datetime.utcnow().date()
    days = [(today - datetime.timedelta(days=i)) for i in range(29, -1, -1)]

    for res in reservations:
        if res.leaving_timestamp is not None:
            date_key = res.parking_timestamp.date()
            duration_hours = (res.leaving_timestamp - res.parking_timestamp).total_seconds() / 3600
            usage_data[date_key] += duration_hours

    # Generate lists for dates and corresponding usage hours for the last 30 days
    usage_dates = [d.strftime('%Y-%m-%d') for d in days]
    usage_hours = [round(usage_data.get(d, 0), 2) for d in days]

    return render_template(
        'user_dashboard.html',
        user=current_user,
        active_reservation=active_reservation,
        reservations=reservations,
        total_visits=total_visits,
        total_spent=total_spent,
        usage_dates=usage_dates,
        usage_hours=usage_hours
    )
# lots
@user_bp.route('/lots', methods=['GET'])
@login_required
def view_lots():
    q = request.args.get('q', '').strip()
    lots_query = ParkingLot.query
    if q:
        lots_query = lots_query.filter(
            (ParkingLot.prime_location_name.ilike(f'%{q}%')) |
            (ParkingLot.address.ilike(f'%{q}%')) |
            (ParkingLot.pin_code.ilike(f'%{q}%'))
        )
    lots = lots_query.all()
    lot_statuses = []
    for lot in lots:
        total = lot.max_number_of_spots
        available = ParkingSpot.query.filter_by(lot_id=lot.id, status='A').count()
        lot_statuses.append({'lot': lot, 'available': available, 'total': total})
    return render_template('user_view_lots.html', lots=lot_statuses, query=q)



@user_bp.route('/reserve/<int:lot_id>', methods=['POST'])
@login_required
def reserve_spot(lot_id):
    # Assign first available spot in this lot
    spot = ParkingSpot.query.filter_by(lot_id=lot_id, status='A').first()
    if not spot:
        flash("No available spots in selected lot.",'danger')
        return redirect(url_for('user.view_lots'))
    # Mark as occupied and create reservation
    spot.status = 'O'
    reservation = Reservation(
        spot_id=spot.id,
        user_id=current_user.id,
        parking_timestamp=datetime.utcnow()
    )
    db.session.add(reservation)
    db.session.commit()
    flash(f"Spot {spot.id} reserved in lot {spot.lot.prime_location_name}",'success')
    return redirect(url_for('user.my_reservations'))

@user_bp.route('/my_reservations', methods=['GET'])
@login_required
def my_reservations():
    q = request.args.get('q', '').strip()
    query_obj = Reservation.query.filter_by(user_id=current_user.id)
    if q:
        query_obj = query_obj.join(ParkingSpot).join(ParkingLot).filter(
            (ParkingLot.prime_location_name.ilike(f'%{q}%')) |
            (Reservation.parking_timestamp.ilike(f'%{q}%'))
        )
    reservations = query_obj.order_by(Reservation.parking_timestamp.desc()).all()
    return render_template('user_my_reservations.html', reservations=reservations, query=q)


@user_bp.route('/release/<int:reservation_id>', methods=['POST'])
@login_required
def release_spot(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    if reservation.leaving_timestamp is not None:
        flash("This reservation is already completed.",'danger')
        return redirect(url_for('user.my_reservations'))
    reservation.leaving_timestamp = datetime.utcnow()
    # Calculate cost
    lot_price = reservation.spot.lot.price
    duration = (reservation.leaving_timestamp - reservation.parking_timestamp).total_seconds() / 3600  # hours
    reservation.parking_cost = round(duration * lot_price, 2)
    # Free the spot
    reservation.spot.status = 'A'
    db.session.commit()
    flash(f"Spot {reservation.spot.id} released. Total cost: ₹{reservation.parking_cost}",'success')
    return redirect(url_for('user.my_reservations'))