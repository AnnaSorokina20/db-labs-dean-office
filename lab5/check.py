"""Інтеграційна перевірка в окремій тимчасовій схемі PostgreSQL"""

from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text
from webtest import TestApp
import lab5

schema = "test_" + uuid4().hex
base = lab5.engine
lab5.engine = create_engine(
    base.url, connect_args={"options": "-csearch_path=" + schema}
)
a = TestApp(lab5.app)


def scalar(sql):
    with lab5.engine.begin() as c:
        return c.scalar(text(sql))


def verify():
    with lab5.engine.begin() as c:
        for path in ("schema.sql", "data.sql"):
            c.exec_driver_sql(Path(path).read_text())
    assert "Петренко" in a.get("/", params={"q": "Петренко"}).text
    assert a.get("/new").form
    failed = a.get("/report/failed").text
    assert "Відсутня" in failed and "<td>2</td>" in failed
    assert "4.50" in a.get("/report/groups").text
    assert "Програмування" in a.get("/report/subjects").text
    assert "150%" in a.get("/report/awards?id=2").text
    assert "200%" in a.get("/report/awards").text
    assert scalar("SELECT array_agg(amount ORDER BY student_id) FROM eligibility") == [
        200,
        0,
        150,
        0,
        100,
        0,
        100,
        0,
        0,
    ]
    print("OK  4 звіти та 9 розрахунків стипендій")
    data = dict(a.get("/edit/1").forms[0].submit_fields())
    a.post("/new", data, status=422)
    a.post("/new", dict(data, first_name="123"), status=422)
    a.post("/new", dict(data, record_book_number="RB010"), status=303).follow()
    sid = scalar("SELECT student_id FROM students WHERE record_book_number='RB010'")
    a.post(
        "/edit/" + str(sid),
        dict(data, record_book_number="RB011", group_id="2"),
        status=303,
    )
    assert "RB011" in a.get("/session/" + str(sid)).text
    a.post("/session/" + str(sid), dict(item=4, value="4"), status=303)
    a.post("/delete/" + str(sid), dict(confirm="yes"), status=303)
    assert scalar(f"SELECT count(*) FROM session_results WHERE student_id={sid}") == 0
    a.get("/edit/" + str(sid), status=404)
    print("OK  додавання, валідація, зміна та каскадне видалення")
    a.post("/edit/1", dict(data, group_id="2", record_book_number="RB013"), status=422)
    assert (
        scalar("SELECT record_book_number FROM students WHERE student_id=1") == "RB001"
    )
    other = dict(a.get("/edit/9").forms[0].submit_fields())
    a.post("/edit/9", dict(other, group_id="1"), status=303)
    assert (
        scalar("SELECT group_subject_id FROM session_results WHERE student_id=9") == 2
    )
    print("OK  відкат несумісного та збереження сумісного переведення")
    for item, value in [(1, "yes"), (3, "5"), (1, "6"), (4, "4")]:
        a.post("/session/1", dict(item=item, value=value), status=422)
    for item, value, amount in [
        (3, "no", 0),
        (3, "yes", 200),
        (1, "4", 150),
        (1, "3", 0),
        (1, "remove", 0),
    ]:
        a.post("/session/1", dict(item=item, value=value), status=303).follow()
        a.post("/award", dict(id=1), status=303).follow()
        assert (
            scalar("SELECT scholarship_percent FROM students WHERE student_id=1")
            == amount
        )
    print("OK  іспити, заліки, видалення результату та повторне нарахування")


if __name__ == "__main__":
    with base.begin() as c:
        c.exec_driver_sql("CREATE SCHEMA " + schema)
    try:
        verify()
    finally:
        lab5.engine.dispose()
        with base.begin() as c:
            c.exec_driver_sql("DROP SCHEMA " + schema + " CASCADE")
