from flask import Flask,render_template
from models import db
from flask_login import LoginManager

# Flask app and config
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///parking_app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Login manager
login_manager = LoginManager()
login_manager.login_view = 'user.login'
login_manager.init_app(app)

@app.route('/')
def home():
    return render_template('home.html')


from models.user import User

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

from controllers.admin_controller import admin_bp
from controllers.user_controller import user_bp

app.register_blueprint(admin_bp)
app.register_blueprint(user_bp)

# --- Database and admin user initialization ---
with app.app_context():
    db.create_all()
    if not User.query.filter_by(email='admin@admin.com').first():
        admin = User(
            email='admin@admin.com',    # use a suitable admin email!
            role='admin',
            name='Admin'
        )
        admin.set_password('admin')
        db.session.add(admin)
        db.session.commit()


if __name__ == '__main__':
    app.run(debug=True)
