SELECT
    (SELECT COUNT(*) FROM students) AS total_students,
    (SELECT COUNT(*) FROM session_results) AS total_results,
    (SELECT COUNT(*)
     FROM students
     WHERE record_book_number IN ('RB010', 'RB011')) AS deleted_student,
    (SELECT COUNT(*)
     FROM session_results sr
     LEFT JOIN students s ON sr.student_id = s.student_id
     WHERE s.student_id IS NULL) AS orphan_results;
