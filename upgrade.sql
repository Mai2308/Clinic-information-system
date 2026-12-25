-- Brings a clinic_information database created from an older schema.sql up to date.
-- It keeps the existing data and is safe to run more than once.
USE clinic_information;

-- DOCTOR.user_id: links a doctor to a login account.
SET @statement = IF(
    (SELECT COUNT(*) FROM information_schema.COLUMNS
     WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'DOCTOR' AND COLUMN_NAME = 'user_id') = 0,
    'ALTER TABLE DOCTOR ADD COLUMN user_id INT NULL UNIQUE, ADD CONSTRAINT fk_doctor_user FOREIGN KEY (user_id) REFERENCES USER_ACCOUNT(user_id) ON DELETE SET NULL',
    'DO 0');
PREPARE upgrade_step FROM @statement;
EXECUTE upgrade_step;
DEALLOCATE PREPARE upgrade_step;

-- ADMISSION.room_id: records the room of an admitted patient.
SET @statement = IF(
    (SELECT COUNT(*) FROM information_schema.COLUMNS
     WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'ADMISSION' AND COLUMN_NAME = 'room_id') = 0,
    'ALTER TABLE ADMISSION ADD COLUMN room_id INT NULL, ADD CONSTRAINT fk_admission_room FOREIGN KEY (room_id) REFERENCES ROOM(room_id) ON DELETE SET NULL, ADD INDEX ix_admission_room (room_id, status)',
    'DO 0');
PREPARE upgrade_step FROM @statement;
EXECUTE upgrade_step;
DEALLOCATE PREPARE upgrade_step;

-- Link the demo doctor login to its doctor record, unless either is already linked.
SET @demo_user = (SELECT user_id FROM USER_ACCOUNT WHERE username = 'doctor.demo');
SET @already_linked = (SELECT COUNT(*) FROM DOCTOR WHERE user_id = @demo_user);
UPDATE DOCTOR SET user_id = @demo_user
WHERE ssn = 'DOC-1001' AND user_id IS NULL AND @already_linked = 0;

SELECT 'Database is up to date' AS result;
