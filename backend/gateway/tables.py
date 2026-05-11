from sqlalchemy import Column, ForeignKey
from sqlalchemy import String
from sqlalchemy import Integer
from sqlalchemy.orm import relationship

from db import Base


class Users(Base):
    __tablename__ = "users"

    id = Column(Integer, autoincrement=True, primary_key=True, index=True)
    email = Column(String, unique=True)


class Images(Base):
    __tablename__ = "images"

    id = Column(Integer, autoincrement=True, primary_key=True, index=True)
    unique_code = Column(String, unique=True, index=True)
    url = Column(String)
    user_id = Column(Integer, ForeignKey('users.id'))
    user = relationship('Users')
