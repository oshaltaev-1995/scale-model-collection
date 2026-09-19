-- Aggregate-only operator view: no application rows or private field values.
SELECT current_database() AS database_name,
       pg_database_size(current_database()) AS database_bytes,
       pg_size_pretty(pg_database_size(current_database())) AS database_size;
SELECT schemaname, relname,
       pg_total_relation_size(relid) AS total_bytes,
       pg_relation_size(relid) AS table_bytes,
       pg_indexes_size(relid) AS index_bytes
FROM pg_stat_user_tables
ORDER BY total_bytes DESC, schemaname, relname
LIMIT 15;
