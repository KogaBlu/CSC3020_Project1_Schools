'''
CSC3020 - Software Engineering Fundamentals - Fall 2025
Instructor: Thyago Mota
Student(s): Kobe Gamble
Description: Project 1 - Schools
'''

from . import app, db
from .models import User, School, TransportationCost
from .forms import (
    SignUpForm, LoginForm,
    SchoolCreateForm, SchoolUpdateForm, SchoolDeleteForm,
    TransportationCostForm
)
from flask import render_template, redirect, url_for, request, flash
from flask_login import login_required, login_user, logout_user, current_user
import bcrypt

# ----- helpers -----

TYPE_MAP = {'elementary': 0, 'middle': 1, 'high school': 2}
TYPE_MAP_R = {v: k for k, v in TYPE_MAP.items()}

STATUS_MAP = {'Open': 1, 'Closed': 0}
STATUS_MAP_R = {v: k for k, v in STATUS_MAP.items()}

def ensure_authed():
    # tiny guard used in templates
    return current_user.is_authenticated

# ----- routes -----

@app.route('/')
@app.route('/index')
@app.route('/index.html')
def index():
    return render_template('index.html', title='Welcome')

# --- auth ---

@app.route('/users/signup', methods=['GET', 'POST'])
def signup():
    form = SignUpForm()
    if form.validate_on_submit():
        if form.passwd.data != form.passwd_confirm.data:
            flash('Passwords do not match.', 'error')
            return render_template('signup.html', form=form, title='Sign Up')

        # id uniqueness
        if db.session.get(User, form.id.data):
            flash('User id already exists.', 'error')
            return render_template('signup.html', form=form, title='Sign Up')

        pw_hash = bcrypt.hashpw(form.passwd.data.encode('utf-8'), bcrypt.gensalt())
        user = User(id=form.id.data, name=form.name.data, about=form.about.data, passwd=pw_hash)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('list_schools'))
    return render_template('signup.html', form=form, title='Sign Up')

@app.route('/users/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.get(User, form.id.data)
        if user and bcrypt.checkpw(form.passwd.data.encode('utf-8'), user.passwd):
            login_user(user)
            return redirect(url_for('list_schools'))
        flash('Invalid credentials.', 'error')
    return render_template('login.html', form=form, title='Login')

@app.route('/users/signout')
@login_required
def signout():
    logout_user()
    return redirect(url_for('index'))

# --- schools ---

@app.route('/schools')
@login_required
def list_schools():
    schools = db.session.query(School).order_by(School.id.asc()).all()
    return render_template('schools.html', schools=schools, type_r=TYPE_MAP_R, status_r=STATUS_MAP_R,
                           title='Schools', authed=ensure_authed())

@app.route('/schools/create', methods=['GET', 'POST'])
@login_required
def create_school():
    form = SchoolCreateForm()
    if form.validate_on_submit():
        school = School(
            name=form.name.data,
            address=form.address.data,
            _type=TYPE_MAP[form.type.data],
            status=STATUS_MAP[form.status.data]
        )
        db.session.add(school)
        db.session.commit()
        return redirect(url_for('list_schools'))
    return render_template('school_create.html', form=form, title='Create School')

@app.route('/schools/<int:id>', methods=['GET', 'POST'])
@login_required
def update_school(id):
    school = db.session.get(School, id)
    if not school:
        flash('School not found.', 'error')
        return redirect(url_for('list_schools'))

    form = SchoolUpdateForm(
        name=school.name,
        address=school.address,
        type=TYPE_MAP_R.get(school._type, 'elementary'),
        status=STATUS_MAP_R.get(school.status, 'Open')
    )
    if request.method == 'POST' and form.validate_on_submit():
        school.name = form.name.data
        school.address = form.address.data
        school._type = TYPE_MAP[form.type.data]
        school.status = STATUS_MAP[form.status.data]
        db.session.commit()
        return redirect(url_for('list_schools'))
    return render_template('school_update.html', form=form, id=id, title='Update School')

@app.route('/schools/<int:id>/delete', methods=['GET', 'POST'])
@login_required
def delete_school(id):
    school = db.session.get(School, id)
    if not school:
        flash('School not found.', 'error')
        return redirect(url_for('list_schools'))

    form = SchoolDeleteForm(
        name=school.name,
        address=school.address,
        type=TYPE_MAP_R.get(school._type, 'elementary'),
        status=STATUS_MAP_R.get(school.status, 'Open')
    )
    if request.method == 'POST' and form.validate_on_submit():
        # remove any edges involving this school
        TransportationCost.query.filter(
            (TransportationCost.from_school_id == id) | (TransportationCost.to_school_id == id)
        ).delete(synchronize_session=False)
        db.session.delete(school)
        db.session.commit()
        return redirect(url_for('list_schools'))
    return render_template('school_delete.html', form=form, id=id, title='Delete School')

# --- edges & routes ---

@app.route('/schools/<int:id>/cost', methods=['GET', 'POST'])
@login_required
def school_transportation_cost(id):
    school = db.session.get(School, id)
    if not school:
        flash('School not found.', 'error')
        return redirect(url_for('list_schools'))

    form = TransportationCostForm(from_school_id=id)
    if form.validate_on_submit():
        to_id = form.to_school_id.data
        cost = form.cost.data

        if to_id == id:
            flash('From and To cannot be the same.', 'error')
            return render_template('transportation_cost.html', form=form, id=id,
                                   title='Add Cost', school=school)

        if not db.session.get(School, to_id):
            flash('Destination school does not exist.', 'error')
            return render_template('transportation_cost.html', form=form, id=id,
                                   title='Add Cost', school=school)

        # upsert
        edge = db.session.get(TransportationCost, (id, to_id))
        if edge:
            edge.cost = cost
        else:
            edge = TransportationCost(from_school_id=id, to_school_id=to_id, cost=cost)
            db.session.add(edge)
        db.session.commit()
        return redirect(url_for('list_schools'))

    return render_template('transportation_cost.html', form=form, id=id, title='Add Cost', school=school)

@app.route('/schools/<int:id>/routes')
@login_required
def school_routes(id):
    # Build adjacency dict
    schools = db.session.query(School).all()
    nodes = [s.id for s in schools]
    graph = {n: {} for n in nodes}
    for e in db.session.query(TransportationCost).all():
        graph[e.from_school_id][e.to_school_id] = e.cost

    if id not in graph:
        flash('School not found.', 'error')
        return redirect(url_for('list_schools'))

    # Dijkstra
    from .sp import dijkstra
    dist, pred_path = dijkstra(graph, id)   # pred_path[v] excludes v

    # Build display routes that INCLUDE the destination
    INF = 2**31 - 1  # treat very large as unreachable (dijkstra uses sys.maxsize)
    routes = {}
    for dest in nodes:
        if dest not in dist or dist[dest] >= INF:
            routes[dest] = []  # unreachable
        else:
            routes[dest] = pred_path.get(dest, []) + [dest]

    return render_template(
        'school_routes.html',
        source=id,
        dist=dist,
        path=pred_path,   # keep for compatibility
        routes=routes,    # preferred
        title='Routes'
    )

