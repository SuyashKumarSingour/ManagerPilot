-- For an existing database whose projects table has no owner_id.
-- Create the users table first, and back up the database before applying.
-- Existing projects will remain unowned until explicitly assigned.

ALTER TABLE projects
    ADD COLUMN owner_id VARCHAR(36) NULL,
    ADD CONSTRAINT fk_projects_owner
        FOREIGN KEY (owner_id) REFERENCES users(id);