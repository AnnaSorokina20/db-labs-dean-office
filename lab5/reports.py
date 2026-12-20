
reports = {
    "failed": (
        "Нескладені іспити",
        "department",
        ["Студент", "Група", "Предмет", "Оцінка"],
        """
        SELECT student, group_number, subject, coalesce(grade::text,'Відсутня')
        FROM marks WHERE department_id=:id AND assessment_type='exam'
        AND (grade IS NULL OR grade=2) ORDER BY student, subject""",
    ),
    "groups": (
        "Середній бал груп",
        "faculty",
        ["Група", "Оцінок", "Середній бал"],
        """
        SELECT group_number, count(grade), round(avg(grade),2)
        FROM marks WHERE faculty_id=:id AND assessment_type='exam'
        AND grade IS NOT NULL GROUP BY group_number ORDER BY group_number""",
    ),
    "subjects": (
        "Середній бал із предметів",
        None,
        ["Предмет", "Оцінок", "Середній бал"],
        """
        SELECT subject, count(grade), round(avg(grade),2)
        FROM marks WHERE assessment_type='exam' AND grade IS NOT NULL
        GROUP BY subject ORDER BY subject""",
    ),
    "awards": (
        "Право на стипендію",
        "department",
        ["Студент", "Група", "Підвищення", "Розмір", "Записано в БД"],
        """
        SELECT last_name || ' ' || first_name, group_number,
               (amount-100)||'%', amount||'%', scholarship_percent||'%'
        FROM eligibility JOIN roster USING(student_id,department_id)
        WHERE department_id=:id AND amount>0 ORDER BY last_name,first_name""",
    ),
}
