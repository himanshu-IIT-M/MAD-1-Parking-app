from flask import Flask,render_template
from models import db
from flask_login import LoginManager

app = Flask(__name__)
DATABASE_NAME = "parking_app.db"
app.config['SECRET_KEY'] = '_9a-r_S3-g9fK5c9d-'
app.config['SQLALCHEMY_DATABASE_URI'] =  f'sqlite:///{DATABASE_NAME}'

db.init_app(app)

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

with app.app_context():
    db.create_all()
    if not User.query.filter_by(email='admin@gmail.com').first():
        admin = User(
            email='admin@gmail.com',
            role='admin',
            name='Admin'
        )
        admin.set_password('admin@123')
        db.session.add(admin)
        db.session.commit()


if __name__ == '__main__':
    app.run(debug=True)
