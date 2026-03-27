from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt # type: ignore
from flask_migrate import Migrate # type: ignore
from flask_login import LoginManager # type: ignore

app = Flask(__name__)

# ตั้งค่าคอนฟิกฐานข้อมูล
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///resturantdb.sqlite'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your_secret_key_here'

# สร้าง instance ของส่วนประกอบหลัก
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)

# ต้อง import models ทั้งหมด เพื่อให้ Flask-Migrate ตรวจเจอ
from resturant import models

# Import routes หลังจาก app, db ถูกสร้างแล้ว
from resturant import routes