-- Wardrobe: least-privilege database roles (run ONCE on the server, as the postgres superuser).
--
--   wardrobe_owner  owns the database and its tables. Used ONLY to run migrations
--                   (DOLABA_MIGRATION_DATABASE_URL). Not a superuser.
--   wardrobe_app    what the running site uses (DOLABA_DATABASE_URL). It can read and write
--                   rows, but cannot create, change or drop tables, roles or databases.
--
-- Usage (passwords are passed on the command line, never written in this file):
--   sudo -u postgres psql -v ON_ERROR_STOP=1 \
--        -v owner_password="'...long random...'" -v app_password="'...long random...'" \
--        -v db_name=wardrobe -f create_roles.sql
--
-- Safe to run again: existing roles get their password reset, grants are re-applied.

\if :{?db_name}
\else
  \set db_name wardrobe
\endif

SELECT format('CREATE ROLE wardrobe_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %s', :'owner_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wardrobe_owner') \gexec
SELECT format('CREATE ROLE wardrobe_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %s', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wardrobe_app') \gexec
SELECT format('ALTER ROLE wardrobe_owner PASSWORD %s', :'owner_password') \gexec
SELECT format('ALTER ROLE wardrobe_app PASSWORD %s', :'app_password') \gexec

SELECT format('CREATE DATABASE %I OWNER wardrobe_owner ENCODING ''UTF8'' TEMPLATE template0', :'db_name')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db_name') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'db_name') \gexec
SELECT format('GRANT CONNECT, TEMPORARY ON DATABASE %I TO wardrobe_app', :'db_name') \gexec

\connect :db_name

-- Extensions need a superuser; the migrations only say "IF NOT EXISTS".
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS vector;

ALTER SCHEMA public OWNER TO wardrobe_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO wardrobe_app;

-- Tables that already exist (e.g. after restoring a backup) ...
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO wardrobe_app;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO wardrobe_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO wardrobe_app;
-- ... and every table the migrations create later.
ALTER DEFAULT PRIVILEGES FOR ROLE wardrobe_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO wardrobe_app;
ALTER DEFAULT PRIVILEGES FOR ROLE wardrobe_owner IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO wardrobe_app;
ALTER DEFAULT PRIVILEGES FOR ROLE wardrobe_owner IN SCHEMA public
  GRANT EXECUTE ON FUNCTIONS TO wardrobe_app;
