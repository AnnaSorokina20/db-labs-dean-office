
import os
import re
from functools import wraps
from urllib.parse import urlsplit

import bottle
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from reports import reports

app = application = bottle.Bottle()
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
fields = dict(
    last_name="Прізвище",
    first_name="Ім’я",
    patronymic="По батькові (необов’язково)",
    record_book_number="Номер залікової книжки",
    permanent_city="Місто реєстрації",
    permanent_street="Вулиця реєстрації",
    permanent_building="Будинок",
    current_city="Місто проживання",
    current_street="Вулиця проживання",
    current_building="Будинок",
)
groups_sql = """SELECT group_id, group_number || ' · ' || code || ' · ' || sp.name || ' · ' || d.name
 FROM student_groups JOIN specialties sp USING(specialty_id)
 JOIN departments d USING(department_id) ORDER BY group_number"""


def page(mode, title, **values):
    return bottle.template(
        "page", mode=mode, title=title, reports=reports, fields=fields, **values
    )


def transaction(handler):
    @wraps(handler)
    def run(**kwargs):
        request = bottle.request
        if request.method == "POST":
            origin = request.headers.get("Origin")
            if origin and urlsplit(origin).netloc != request.headers.get("Host"):
                bottle.abort(403)
        try:
            with engine.begin() as db:
                if request.method == "POST":
                    # Серіалізуємо запис оцінок, переведення та перерахунок.
                    db.execute(text("SELECT pg_advisory_xact_lock(52615)"))
                result = handler(db, **kwargs)
            if request.method == "POST":
                bottle.redirect(result, 303)
            return result
        except ValueError as exc:
            message = str(exc)
        except DBAPIError as exc:
            if exc.orig.pgcode == "23505":
                message = "Такий номер залікової книжки вже існує."
            elif "Resolve unmatched" in str(exc.orig):
                message = "Переведення неможливе. У новій групі немає відповідного предмета або відрізняється вид контролю."
            elif exc.orig.pgcode in ("23503", "23514", "P0001"):
                message = "Перевірте групу, предмет і вид контролю."
            else:
                raise
        bottle.response.status = 422
        return page("error", "Зміни не збережено", message=message)

    return run


def number(value):
    if not re.fullmatch("[1-9][0-9]{0,8}", value or ""):
        raise ValueError("Оберіть запис зі списку.")
    return int(value)


def student(db, sid):
    row = (
        db.execute(text("SELECT * FROM roster WHERE student_id=:id"), {"id": sid})
        .mappings()
        .first()
    )
    if not row:
        bottle.abort(404, "Студента не знайдено")
    return row


@app.get("/static/<filename:path>")
def static(filename):
    return bottle.static_file(filename, root="./static")


@app.get("/")
@transaction
def index(db):
    q = bottle.request.query.getunicode("q", "").strip()
    rows = (
        db.execute(
            text("""SELECT * FROM roster
        WHERE strpos(lower(concat_ws(' ', last_name,first_name,group_number,record_book_number)),
                     lower(:q))>0 ORDER BY last_name,first_name"""),
            {"q": q},
        )
        .mappings()
        .all()
    )
    return page("index", "Студенти", rows=rows, q=q)


@app.get("/new")
@app.get("/edit/<sid:int>")
@transaction
def edit(db, sid=None):
    return page(
        "edit",
        "Картка студента" if sid else "Новий студент",
        s=student(db, sid) if sid else {},
        groups=db.execute(text(groups_sql)).all(),
    )


def validate(form):
    data = {key: " ".join(form.getunicode(key, "").split()) for key in fields}
    for key, value in data.items():
        if not value and key == "patronymic":
            continue
        if not value or len(value) > 100 or not any(c.isalnum() for c in value):
            raise ValueError("Перевірте поле «" + fields[key] + "».")
        if key in (
            "last_name",
            "first_name",
            "patronymic",
            "permanent_city",
            "current_city",
        ):
            if not value[0].isalpha() or not all(
                c.isalpha() or c in " ’ʼ'-." for c in value
            ):
                raise ValueError(
                    "Поле «"
                    + fields[key]
                    + "» має починатися з літери й не містити цифр."
                )
        if key.endswith("building") and not any(c.isdigit() for c in value):
            raise ValueError("Вкажіть номер будинку.")
    book = data["record_book_number"].upper()
    if not re.fullmatch(r"[A-ZА-ЯІЇЄҐ0-9][A-ZА-ЯІЇЄҐ0-9/-]{1,29}", book) or not any(
        c.isdigit() for c in book
    ):
        raise ValueError(
            "Номер залікової книжки має містити цифру та від 2 до 30 символів."
        )
    data.update(
        record_book_number=book,
        group_id=number(form.get("group_id")),
        patronymic=data["patronymic"] or None,
    )
    return data


@app.post("/new")
@app.post("/edit/<sid:int>")
@transaction
def save(db, sid=None):
    data = validate(bottle.request.forms)
    # Назви стовпців походять лише з фіксованого списку полів.
    if sid:
        old = student(db, sid)
        if (
            old["group_id"] != data["group_id"]
            or old["permanent_city"] != data["permanent_city"]
        ):
            data["scholarship_percent"] = 0
        assignments = ", ".join(f"{key}=:{key}" for key in data)
        db.execute(
            text(f"UPDATE students SET {assignments} WHERE student_id=:id"),
            dict(data, id=sid),
        )
    else:
        columns = ", ".join(data)
        params = ", ".join(":" + key for key in data)
        sid = db.scalar(
            text(
                f"INSERT INTO students ({columns}) VALUES ({params}) RETURNING student_id"
            ),
            data,
        )
    return f"/session/{sid}"


@app.post("/delete/<sid:int>")
@transaction
def delete(db, sid):
    student(db, sid)
    if bottle.request.forms.get("confirm") != "yes":
        raise ValueError("Підтвердьте видалення.")
    db.execute(text("DELETE FROM students WHERE student_id=:id"), {"id": sid})
    return "/"


@app.get("/session/<sid:int>")
@transaction
def session(db, sid):
    s = student(db, sid)
    rows = (
        db.execute(
            text("SELECT * FROM marks WHERE student_id=:id ORDER BY subject"),
            {"id": sid},
        )
        .mappings()
        .all()
    )
    return page("session", s["last_name"] + " " + s["first_name"], s=s, rows=rows)


@app.post("/session/<sid:int>")
@transaction
def record(db, sid):
    student(db, sid)
    form = bottle.request.forms
    gid = number(form.get("item"))
    args = {"id": sid, "item": gid}
    kind = db.scalar(
        text(
            "SELECT assessment_type FROM marks WHERE student_id=:id AND group_subject_id=:item"
        ),
        args,
    )
    value = form.get("value")
    if not kind:
        raise ValueError("Цього предмета немає в плані групи.")
    if value == "remove":
        db.execute(
            text(
                "DELETE FROM session_results WHERE student_id=:id AND group_subject_id=:item"
            ),
            args,
        )
    else:
        if value not in (["2", "3", "4", "5"] if kind == "exam" else ["yes", "no"]):
            raise ValueError("Результат не відповідає виду контролю.")
        args.update(
            grade=int(value) if kind == "exam" else None,
            credit=value == "yes" if kind == "credit" else None,
        )
        db.execute(
            text(
                """INSERT INTO session_results(student_id,group_subject_id,grade,credit_passed)
            VALUES (:id,:item,:grade,:credit) ON CONFLICT(student_id,group_subject_id)
            DO UPDATE SET grade=excluded.grade,credit_passed=excluded.credit_passed"""
            ),
            args,
        )
    db.execute(
        text("UPDATE students SET scholarship_percent=0 WHERE student_id=:id"), args
    )
    return f"/session/{sid}"


def options(db, key):
    if not key:
        return []
    table = "faculties" if key == "faculty" else "departments"
    return db.execute(text(f"SELECT {key}_id,name FROM {table} ORDER BY 1")).all()


@app.get("/report/<name>")
@transaction
def report(db, name):
    if name not in reports:
        bottle.abort(404)
    title, key, headers, sql = reports[name]
    choices = options(db, key)
    selected = number(bottle.request.query.get("id", "1")) if key else None
    if key and selected not in dict(choices):
        raise ValueError("Такого підрозділу немає.")
    rows = db.execute(text(sql), {"id": selected}).all()
    return page(
        "report",
        title,
        name=name,
        choices=choices,
        selected=selected,
        headers=headers,
        rows=rows,
    )


@app.post("/award")
@transaction
def award(db):
    dep = number(bottle.request.forms.get("id"))
    if dep not in dict(options(db, "department")):
        raise ValueError("Такої кафедри немає.")
    db.execute(text("CALL award(:id)"), {"id": dep})
    return f"/report/awards?id={dep}"


if __name__ == "__main__":
    bottle.run(app=app, host="127.0.0.1", port=8085)
