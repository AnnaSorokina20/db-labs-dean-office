CREATE OR REPLACE FUNCTION student_json(p_student_id INTEGER)
RETURNS JSON
LANGUAGE sql
STABLE
AS $$
    SELECT row_to_json(student_info)
    FROM (
        SELECT
            s.student_id,
            s.record_book_number,
            s.last_name,
            s.first_name,
            s.patronymic,
            s.group_id,
            g.group_number,
            s.scholarship_percent
        FROM students s
        JOIN student_groups g ON g.group_id = s.group_id
        WHERE s.student_id = p_student_id
    ) AS student_info;
$$;

CREATE OR REPLACE FUNCTION refresh_student_cache(p_student_id INTEGER)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    student_data JSON;
    cache_key TEXT;
BEGIN
    cache_key := '/students/' || p_student_id;
    student_data := student_json(p_student_id);

    IF student_data IS NULL THEN
        PERFORM memcache_delete(cache_key);
    ELSE
        IF memcache_set(cache_key, student_data::TEXT) IS NOT TRUE THEN
            RAISE EXCEPTION
                'Could not cache student %', p_student_id;
        END IF;
    END IF;
END;
$$;


CREATE OR REPLACE FUNCTION sync_student_cache()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM refresh_student_cache(OLD.student_id);
    ELSE
        IF TG_OP = 'UPDATE' THEN
            IF OLD.student_id IS DISTINCT FROM NEW.student_id THEN
                PERFORM refresh_student_cache(OLD.student_id);
            END IF;
        END IF;

        PERFORM refresh_student_cache(NEW.student_id);
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER sync_student_cache_trigger
AFTER INSERT OR UPDATE OR DELETE ON students
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION sync_student_cache();

CREATE OR REPLACE PROCEDURE rebuild_student_cache()
LANGUAGE plpgsql
AS $$
DECLARE
    current_student_id INTEGER;
BEGIN
    FOR current_student_id IN
        SELECT student_id
        FROM students
        ORDER BY student_id
    LOOP
        PERFORM refresh_student_cache(current_student_id);
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION sync_group_students_cache()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    current_student_id INTEGER;
BEGIN
    FOR current_student_id IN
        SELECT student_id
        FROM students
        WHERE group_id = NEW.group_id
    LOOP
        PERFORM refresh_student_cache(current_student_id);
    END LOOP;

    RETURN NULL;
END;
$$;



CREATE CONSTRAINT TRIGGER sync_group_students_cache_trigger
AFTER UPDATE ON student_groups
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
WHEN (OLD.group_number IS DISTINCT FROM NEW.group_number)
EXECUTE FUNCTION sync_group_students_cache();

CALL rebuild_student_cache();