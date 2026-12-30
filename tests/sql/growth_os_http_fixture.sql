-- Disposable test login using the migration's runtime grants, never the owner.
CREATE ROLE growth_http_test LOGIN NOSUPERUSER NOBYPASSRLS;
GRANT growth_os_app TO growth_http_test;
