"""The rules Tender applies to a package install: the one game it records, the bound its removal keeps, the verdict."""

from __future__ import annotations

from domain.launchability import (
    CONTENT_UNCHECKED,
    FRONTEND_WOULD_NOT_LIST,
    STARTS,
    Launchability,
    LaunchStatement,
)
from domain.package_install import (
    COMMAND_INCOMPLETE,
    SEVERAL_GAMES,
    InstalledTitle,
    PackageGameTarget,
    PackageInstallRefused,
    drive_game_folder,
    installed_title,
    package_folder,
    package_installed_verdict,
)

_DRIVE = "/home/deck/.var/app/net.retrodeck.retrodeck/config/rpcs3/dev_hdd0"
_GAME = PackageGameTarget(
    f"{_DRIVE}/game/NPUB30000", f"{_DRIVE}/game/NPUB30000/USRDIR/EBOOT.BIN", "/var/x/game/NPUB30000/USRDIR/EBOOT.BIN"
)


class TestTheInstalledTitle:
    def test_no_game_target_is_no_title(self):
        assert installed_title(()) is None

    def test_a_game_and_its_patch_in_one_folder_are_one_title(self):
        patch = PackageGameTarget(_GAME.folder, None, None)

        assert installed_title((_GAME, patch)) == InstalledTitle(
            f"{_DRIVE}/game/NPUB30000",
            f"{_DRIVE}/game/NPUB30000/USRDIR/EBOOT.BIN",
            "/var/x/game/NPUB30000/USRDIR/EBOOT.BIN",
        )

    def test_two_folders_are_several_games(self):
        other = PackageGameTarget(f"{_DRIVE}/game/BLUS00001", "/b/EBOOT.BIN", "/b/EBOOT.BIN")

        assert installed_title((_GAME, other)) == PackageInstallRefused(SEVERAL_GAMES)

    def test_a_title_not_placed_on_the_host_cannot_be_checked(self):
        unplaced = PackageGameTarget(_GAME.folder, None, _GAME.boot_file_in_emulator)

        assert installed_title((unplaced,)) == PackageInstallRefused(COMMAND_INCOMPLETE)


class TestTheDrivesGameFolder:
    def test_a_title_folder_is_bounded_by_the_game_folder_it_lies_in(self):
        assert drive_game_folder(f"{_DRIVE}/game/NPUB30000") == f"{_DRIVE}/game"
        assert drive_game_folder(f"{_DRIVE}/game/NPUB30000/") == f"{_DRIVE}/game"

    def test_a_folder_outside_a_game_folder_has_no_bound(self):
        assert drive_game_folder(f"{_DRIVE}/home/00000001/savedata/NPUB30000-SAVE") is None
        assert drive_game_folder(f"{_DRIVE}/home") is None
        assert drive_game_folder("/home/deck/retrodeck/roms/ps3/Game") is None

    def test_the_game_folder_itself_or_an_unplain_name_has_no_bound(self):
        assert drive_game_folder(f"{_DRIVE}/game") is None
        assert drive_game_folder(f"{_DRIVE}/game/..") is None
        assert drive_game_folder(f"{_DRIVE}/game/Some Game") is None
        assert drive_game_folder("") is None


def _verdict(*reasons: str) -> Launchability:
    statements = tuple(LaunchStatement(reason) for reason in reasons)
    return Launchability(
        state=STARTS,
        entry="RPCS3 Directory (Standalone)",
        system="ps3",
        extension=".bin",
        content_path="/in/EBOOT.BIN",
        starts_from=(".iso", ".ps3"),
        reason=statements[0].reason if statements else None,
        statements=statements,
    )


class TestTheVerdict:
    def test_that_the_frontend_would_not_list_an_installed_title_is_not_said(self):
        verdict = package_installed_verdict(_verdict(FRONTEND_WOULD_NOT_LIST))

        assert (verdict.state, verdict.reason, verdict.statements) == (STARTS, None, ())

    def test_what_else_is_said_beside_the_start_stands(self):
        verdict = package_installed_verdict(_verdict(FRONTEND_WOULD_NOT_LIST, CONTENT_UNCHECKED))

        assert (verdict.reason, verdict.statements) == (CONTENT_UNCHECKED, (LaunchStatement(CONTENT_UNCHECKED),))

    def test_every_other_verdict_stands(self):
        verdict = _verdict(CONTENT_UNCHECKED)

        assert package_installed_verdict(verdict) is verdict


class TestThePackageFolder:
    def test_packages_in_the_download_folder_are_installed_from_it(self):
        files = ["/roms/ps3/Game/a.pkg", "/roms/ps3/Game/a_edat.PKG"]

        assert package_folder(files, "/roms/ps3/Game") == "/roms/ps3/Game"

    def test_packages_one_folder_down_are_installed_from_that_folder(self):
        files = ["/roms/ps3/Game/Game.m3u", "/roms/ps3/Game/ID/a.pkg", "/roms/ps3/Game/ID/a.rap"]

        assert package_folder(files, "/roms/ps3/Game") == "/roms/ps3/Game/ID"

    def test_packages_in_several_folders_or_none_leave_the_download_folder(self):
        assert package_folder(["/g/A/a.pkg", "/g/B/b.pkg"], "/g") == "/g"
        assert package_folder(["/g/x.m3u"], "/g") == "/g"
