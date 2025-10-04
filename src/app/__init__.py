'''
CSC3020 - Software Engineering Fundamentals - Fall 2025
Instructor: Thyago Mota
Student(s): Kobe Gamble
Description: Project 1 - Schools
'''

from flask import Flask
import os

app = Flask(
    __name__,
    template_folder='../../templates',
    static_folder='../../static')
# app.secret_key = os.environ['SECRET_KEY']
app.secret_key = 'you will never know'

# db initialization
from flask_sqlalchemy import SQLAlchemy
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///schools.db'
app.config['WTF_CSRF_ENABLED'] = True
db = SQLAlchemy(app)

# models initialization
from . import models
with app.app_context():
    db.create_all()

# login manager
from flask_login import LoginManager
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

from .models import User

@login_manager.user_loader
def load_user(id):
    try:
        return db.session.query(User).filter(User.id == id).one()
    except:
        return None

from . import routes  # noqa: E402,F401
