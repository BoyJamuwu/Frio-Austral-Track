-- Ejecutar UNA vez como administrador de MySQL (root):
--   mysql -u root -p < crear_bd.sql
-- Cambie 'CAMBIE_ESTA_CLAVE' por una contraseña propia y úsela en DB_PASSWORD del archivo .env.
CREATE DATABASE IF NOT EXISTS frio_austral_track CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'frio_app'@'localhost' IDENTIFIED BY 'CAMBIE_ESTA_CLAVE';
-- Mínimo privilegio: el usuario de la aplicación sólo accede a su base de datos
-- (y a la base temporal que crean las pruebas automáticas).
GRANT ALL PRIVILEGES ON frio_austral_track.* TO 'frio_app'@'localhost';
GRANT ALL PRIVILEGES ON test_frio_austral_track.* TO 'frio_app'@'localhost';
FLUSH PRIVILEGES;
