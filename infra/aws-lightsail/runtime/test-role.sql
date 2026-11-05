\set ON_ERROR_STOP on
DO $$
BEGIN
  IF current_database() <> 'cybersim_lightsail_test' THEN
    RAISE EXCEPTION 'Refusing role setup outside the trial database';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'cybersim_app') THEN
    CREATE ROLE cybersim_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
  END IF;
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE cybersim_lightsail_test TO cybersim_app;
GRANT USAGE ON SCHEMA public TO cybersim_app;
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public'
    AND tablename NOT LIKE 'knex\_%' ESCAPE '\'
  LOOP
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO cybersim_app', t.tablename);
  END LOOP;
END $$;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO cybersim_app;
\echo Set the dedicated trial app password; then store the same value in the private runtime env file.
\password cybersim_app
