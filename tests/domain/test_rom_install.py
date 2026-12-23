"""Unit tests for the ``RomInstall`` aggregate."""

from __future__ import annotations

import pytest

from domain.package_install import InstalledTitle
from domain.rom_install import InstallOrigin, RomInstall


class TestMarkInstalled:
    def test_sets_all_fields_multi_file(self):
        install = RomInstall.mark_installed(
            rom_id=42,
            file_path="/roms/psx/FF7/FF7.m3u",
            rom_dir="/roms/psx/FF7",
            platform_slug="psx",
            system="psx",
            installed_at="2026-05-28T10:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )
        assert install.rom_id == 42
        assert install.file_path == "/roms/psx/FF7/FF7.m3u"
        assert install.rom_dir == "/roms/psx/FF7"
        assert install.platform_slug == "psx"
        assert install.system == "psx"
        assert install.installed_at == "2026-05-28T10:00:00"

    def test_single_file_has_no_rom_dir(self):
        """A single-file ROM owns no folder — ``rom_dir`` is ``None``."""
        install = RomInstall.mark_installed(
            rom_id=7,
            file_path="/roms/snes/Super Metroid.sfc",
            rom_dir=None,
            platform_slug="snes",
            system="snes",
            installed_at="2026-05-28T10:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )
        assert install.file_path == "/roms/snes/Super Metroid.sfc"
        assert install.rom_dir is None

    def test_non_positive_rom_id_raises(self):
        with pytest.raises(ValueError, match="rom_id must be positive"):
            RomInstall.mark_installed(
                rom_id=0,
                file_path="/x",
                rom_dir=None,
                platform_slug="snes",
                system="snes",
                installed_at="2026-05-28T10:00:00",
                origin=InstallOrigin.DOWNLOADED,
            )


class TestRelocate:
    def test_updates_both_rom_dir_and_file_path(self):
        """A folder-backed ROM relocates its dedicated directory and launch file."""
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/old/dir/game.iso",
            rom_dir="/old/dir",
            platform_slug="ps",
            system="psx",
            installed_at="2026-05-28T10:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )
        install.relocate("/new/dir", "/new/dir/game.iso")
        assert install.rom_dir == "/new/dir"
        assert install.file_path == "/new/dir/game.iso"

    def test_single_file_relocates_with_none_rom_dir(self):
        """A single-file ROM relocates its launch file and keeps ``rom_dir`` ``None``."""
        install = RomInstall.mark_installed(
            rom_id=2,
            file_path="/old/roms/n64/zelda.z64",
            rom_dir=None,
            platform_slug="n64",
            system="n64",
            installed_at="2026-05-28T10:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )
        install.relocate(None, "/new/roms/n64/zelda.z64")
        assert install.rom_dir is None
        assert install.file_path == "/new/roms/n64/zelda.z64"


class TestTheFetchedSize:
    def test_an_install_records_the_size_it_fetched(self):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/r/g",
            rom_dir=None,
            platform_slug="gc",
            system="gc",
            installed_at="t",
            origin=InstallOrigin.DOWNLOADED,
            fetched_size_bytes=7,
        )
        assert install.fetched_size_bytes == 7

    def test_a_size_that_states_nothing_is_refused(self):
        with pytest.raises(ValueError, match="fetched_size_bytes"):
            RomInstall.mark_installed(
                rom_id=1,
                file_path="/r/g",
                rom_dir=None,
                platform_slug="gc",
                system="gc",
                installed_at="t",
                origin=InstallOrigin.DOWNLOADED,
                fetched_size_bytes=0,
            )


class TestExtraContent:
    @staticmethod
    def _folder_install() -> RomInstall:
        return RomInstall.mark_installed(
            rom_id=1,
            file_path="/roms/switch/Game/Game.nsp",
            rom_dir="/roms/switch/Game",
            platform_slug="switch",
            system="switch",
            installed_at="2026-11-17T00:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )

    def test_a_fresh_install_records_none(self):
        assert self._folder_install().extra_content == ()

    def test_added_files_are_recorded_by_id_with_their_place_and_size(self):
        install = self._folder_install()

        install.add_extra_content(12, "update/U.nsp", 300)
        install.add_extra_content(14, "dlc/D.nsp", 50)

        assert [(e.file_id, e.rel_path, e.size_bytes) for e in install.extra_content] == [
            (12, "update/U.nsp", 300),
            (14, "dlc/D.nsp", 50),
        ]
        assert install.extra_content_bytes == 350

    def test_a_file_added_again_is_recorded_once_at_its_new_place(self):
        install = self._folder_install()
        install.add_extra_content(12, "update/U.nsp", 300)

        install.add_extra_content(12, "update/U2.nsp", 310)

        assert [(e.file_id, e.rel_path) for e in install.extra_content] == [(12, "update/U2.nsp")]

    def test_a_removed_file_is_forgotten_and_one_not_recorded_changes_nothing(self):
        install = self._folder_install()
        install.add_extra_content(12, "update/U.nsp", 300)

        install.remove_extra_content(99)
        install.remove_extra_content(12)

        assert install.extra_content == ()

    def test_a_game_kept_as_one_file_keeps_none(self):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/roms/snes/Game.sfc",
            rom_dir=None,
            platform_slug="snes",
            system="snes",
            installed_at="2026-11-17T00:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )

        with pytest.raises(ValueError, match="one file"):
            install.add_extra_content(12, "update/U.nsp", 300)

    def test_extra_content_needs_a_place(self):
        with pytest.raises(ValueError, match="place"):
            self._folder_install().add_extra_content(12, "", 300)


class TestInstallFromPackage:
    _TITLE = InstalledTitle(
        "/drive/game/NPUB30000",
        "/drive/game/NPUB30000/USRDIR/EBOOT.BIN",
        "/in-emulator/game/NPUB30000/USRDIR/EBOOT.BIN",
    )

    @staticmethod
    def _download() -> RomInstall:
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/roms/ps3/Game/Game.pkg",
            rom_dir="/roms/ps3/Game",
            platform_slug="ps3",
            system="ps3",
            installed_at="2026-11-18T00:00:00",
            origin=InstallOrigin.DOWNLOADED,
        )
        install.add_extra_content(12, "Update.pkg", 300)
        return install

    def test_the_record_names_the_installed_title_and_says_it_was_installed_so(self):
        install = self._download()

        install.install_from_package(self._TITLE)

        assert install.rom_dir == "/drive/game/NPUB30000"
        assert install.file_path == "/drive/game/NPUB30000/USRDIR/EBOOT.BIN"
        assert install.package_boot_file == "/in-emulator/game/NPUB30000/USRDIR/EBOOT.BIN"
        assert install.extra_content == ()

    def test_a_download_is_not_installed_from_a_package(self):
        assert self._download().package_boot_file is None

    def test_an_installed_title_keeps_no_extra_content_of_its_own(self):
        install = self._download()
        install.install_from_package(self._TITLE)

        with pytest.raises(ValueError, match="package"):
            install.add_extra_content(13, "DLC.pkg", 1)


class TestOriginAndFolder:
    @pytest.mark.parametrize("origin", list(InstallOrigin))
    def test_an_install_records_its_origin(self, origin: InstallOrigin):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/r/g",
            rom_dir=None,
            platform_slug="gc",
            system="gc",
            installed_at="t",
            origin=origin,
        )
        assert install.origin is origin

    def test_an_install_lies_under_no_tender_folder_unless_one_is_given(self):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/r/g",
            rom_dir=None,
            platform_slug="gc",
            system="gc",
            installed_at="t",
            origin=InstallOrigin.DOWNLOADED,
        )
        assert install.folder is None

    def test_an_install_records_the_tender_folder_it_lies_under(self):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/home/deck/Tender/roms/gc/g.rvz",
            rom_dir=None,
            platform_slug="gc",
            system="gc",
            installed_at="t",
            origin=InstallOrigin.DOWNLOADED,
            folder="/home/deck/Tender",
        )
        assert install.folder == "/home/deck/Tender"

    def test_an_empty_folder_is_refused(self):
        with pytest.raises(ValueError, match="folder"):
            RomInstall.mark_installed(
                rom_id=1,
                file_path="/r/g",
                rom_dir=None,
                platform_slug="gc",
                system="gc",
                installed_at="t",
                origin=InstallOrigin.DOWNLOADED,
                folder="",
            )

    def test_relocating_keeps_the_origin_and_the_folder(self):
        install = RomInstall.mark_installed(
            rom_id=1,
            file_path="/old/g",
            rom_dir=None,
            platform_slug="gc",
            system="gc",
            installed_at="t",
            origin=InstallOrigin.RECOGNISED,
            folder="/home/deck/Tender",
        )
        install.relocate(None, "/new/g")
        assert (install.origin, install.folder) == (InstallOrigin.RECOGNISED, "/home/deck/Tender")
