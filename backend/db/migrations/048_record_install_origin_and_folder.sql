-- =============================================================================
-- 048_record_install_origin_and_folder.sql — an install records where its file
-- came from and the Tender folder it lies under
-- #2735 (D1), #2223 (D2, D20, D39)
-- =============================================================================
--
--   * rom_installs.origin — added: `downloaded` (Tender fetched the file) or
--     `recognised` (Tender found it on the device and adopted it).
--   * rom_installs.folder — added, nullable: Tender's folder the install lies
--     under, as the folder service gave it; NULL where it lies under none.
--   * rom_installs.system — now nullable, so an install in the library can
--     record none.
--   * roms.fs_size_bytes — dropped: RomM's size of the whole game, which
--     nothing reads since an install records the size of what it fetched.
--
-- Every install from before this migration is marked recognised at its path,
-- under no Tender folder: the records cannot tell Tender's downloads from
-- files it adopted, and recognised is the safe side. A game installed from a
-- package is the exception: only a download of Tender's is ever installed so.
--
-- Upstream ships this rung as 046; here 046 and 047 were taken by the fork's own
-- rungs before it arrived, so the rebuild also carries 047's package_boot_file.
--
-- SQLite cannot ALTER a NOT NULL constraint, so rom_installs is rebuilt in
-- place: create the twin, copy every row, drop the old table, rename. No table
-- references rom_installs and it has no index beyond its primary key.
--
-- Transaction-safe DDL only — the runner (adapters/sqlite_migrations.py) wraps
-- BEGIN/COMMIT and stamps PRAGMA user_version = 48.
-- -----------------------------------------------------------------------------
CREATE TABLE rom_installs_new (
    rom_id             INTEGER PRIMARY KEY REFERENCES roms(rom_id) ON DELETE CASCADE,
    file_path          TEXT NOT NULL,               -- the specific launch file
    rom_dir            TEXT,                        -- dedicated per-ROM dir; NULL for a one-file game kept as it arrived
    platform_slug      TEXT NOT NULL,               -- RomM platform slug (no platforms table)
    system             TEXT,                        -- emulator system slug; nullable so an install in the library can record none
    installed_at       TEXT NOT NULL,               -- ISO-8601
    fetched_size_bytes INTEGER,                     -- RomM's size of the files fetched; NULL = none recorded
    origin             TEXT NOT NULL CHECK (origin IN ('downloaded', 'recognised')),
    folder             TEXT,                        -- Tender's folder it lies under; NULL = none
    package_boot_file  TEXT                         -- the installed title's boot file, for a package install (047)
) STRICT;

INSERT INTO rom_installs_new
    (rom_id, file_path, rom_dir, platform_slug, system, installed_at, fetched_size_bytes, origin, folder,
     package_boot_file)
SELECT rom_id, file_path, rom_dir, platform_slug, system, installed_at, fetched_size_bytes,
       CASE WHEN package_boot_file IS NULL THEN 'recognised' ELSE 'downloaded' END, NULL,
       package_boot_file
FROM rom_installs;

DROP TABLE rom_installs;

ALTER TABLE rom_installs_new RENAME TO rom_installs;

ALTER TABLE roms DROP COLUMN fs_size_bytes;
