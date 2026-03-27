from sqlalchemy.orm import *
from sqlalchemy import *
from resturant import db
from datetime import datetime, date
from resturant import login_manager
from flask_login import UserMixin # type: ignore

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# Association table for Promotion <-> Room
promotion_room = Table(
    'promotion_room',
    db.metadata,
    Column('promotion_id', Integer, ForeignKey('promotion.id', ondelete="CASCADE"), primary_key=True),
    Column('room_id', Integer, ForeignKey('room.id', ondelete="CASCADE"), primary_key=True)
)


class Role(db.Model):
    __tablename__ = 'role'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)

    users: Mapped[list['User']] = relationship(back_populates='role')

    def __repr__(self):
        return f'<Role: {self.name}>'


class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    password: Mapped[str] = mapped_column(String, nullable=False)
    fullname: Mapped[str] = mapped_column(String, nullable=True)
    mobile: Mapped[str] = mapped_column(String, nullable=True)
    address: Mapped[str] = mapped_column(Text, nullable=True)
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey(Role.id))

    role: Mapped[Role] = relationship(back_populates='users')
    reservations: Mapped[list['Reservation']] = relationship(back_populates='user')

    def __repr__(self):
        return f'<User: {self.username}>'


class Promotion(db.Model):
    __tablename__ = "promotion"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)    # ชื่อโปรโมชั่น
    description: Mapped[str] = mapped_column(Text, nullable=True) # รายละเอียด
    discount: Mapped[float] = mapped_column(Float, nullable=False) # ส่วนลด %
    image: Mapped[str] = mapped_column(String, nullable=True)     # เก็บ path รูป
    active: Mapped[bool] = mapped_column(Boolean, default=True)   # ยังใช้อยู่ไหม
    start_date: Mapped[date] = mapped_column(Date(), default=date.today())
    days: Mapped[int] = mapped_column(Integer, nullable=False)

    # ปรับเป็น Mapped และเพิ่ม passive_deletes=True เพื่อให้ลบ safe
    rooms: Mapped[list['Room']] = relationship(
        back_populates='promotions',
        secondary=promotion_room,
        passive_deletes=True
    )

    def __repr__(self):
        return f"<Promotion {self.title} ({'Active' if self.active else 'Inactive'})>"


class Room(db.Model):
    __tablename__ = "room"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)  # ชื่อห้อง
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)          # ความจุ
    price: Mapped[float] = mapped_column(Float, nullable=False)             # ราคา
    status: Mapped[str] = mapped_column(String, default="available")        # available / booked
    image: Mapped[str] = mapped_column(String, nullable=True)               # เก็บ path รูปห้อง

    reservations: Mapped[list['Reservation']] = relationship(back_populates="room")
    promotions: Mapped[list['Promotion']] = relationship(
        back_populates='rooms',
        secondary=promotion_room,
        passive_deletes=True
    )

    def __repr__(self):
        return f"<Room {self.name} ({self.status})>"


class Reservation(db.Model):
    __tablename__ = "reservation"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date_reserv: Mapped[str] = mapped_column(String, nullable=False)
    time_reserv: Mapped[str] = mapped_column(String, nullable=False)
    people: Mapped[int] = mapped_column(Integer, nullable=True)
    note: Mapped[str] = mapped_column(String, nullable=True)

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey(User.id))
    room_id: Mapped[int] = mapped_column(Integer, ForeignKey(Room.id)) 

    user: Mapped[User] = relationship(back_populates='reservations')
    room: Mapped[Room] = relationship(back_populates='reservations')

    def __repr__(self):
        return f'<Reservation by {self.user.username} on {self.date_reserv} [{self.status}]>'

