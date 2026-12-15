DO $$
DECLARE
    started_at TIMESTAMPTZ;
    database_ms NUMERIC;
    cache_ms NUMERIC;
    i INTEGER;
    test_round INTEGER;
BEGIN
    IF memcache_get('/students/1') IS NULL THEN
        RAISE EXCEPTION 'Student 1 is missing from cache';
    END IF;

    -- Прогрів перед вимірюванням.
    PERFORM student_json(1);
    PERFORM memcache_get('/students/1');

    FOR test_round IN 1..5 LOOP
        started_at := clock_timestamp();

        FOR i IN 1..1000 LOOP
            PERFORM student_json(1);
        END LOOP;

        database_ms := EXTRACT(
            EPOCH FROM clock_timestamp() - started_at
        ) * 1000;

        started_at := clock_timestamp();

        FOR i IN 1..1000 LOOP
            PERFORM memcache_get('/students/1');
        END LOOP;

        cache_ms := EXTRACT(
            EPOCH FROM clock_timestamp() - started_at
        ) * 1000;

        RAISE NOTICE 'Round %: DB = % ms; cache = % ms (1000 reads)',
            test_round, round(database_ms, 2), round(cache_ms, 2);
    END LOOP;
END;
$$;