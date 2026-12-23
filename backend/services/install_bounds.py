"""InstallBounds — the folder a removal of an install's content stays inside, and what holds a change to it back."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from domain.package_install import drive_game_folder
from domain.retrodeck_folders import FolderRefused, folder_of
from domain.rom_install import LIBRARY_FOLDER, RemovalBounds
from lib.errors import NamedRefused, Refused
from lib.path_safety import safe_join

if TYPE_CHECKING:
    from collections.abc import Sequence

    from domain.refusal import DomainRefused
    from domain.rom_install import RomInstall
    from services.protocols import RetroDeckFolders, TenderFolderRecordsRefusalFn, UnitOfWorkFactory


class PlatformFolderUnknown(NamedRefused):
    """A library install whose game holds no platform folder in RomM yet, so its bound is not known."""

    reason = "platform_folder_unknown"


_PLATFORM_FOLDER_UNKNOWN_MESSAGE = (
    "Tender does not know this game's platform folder in RomM yet, so it cannot tell where its files may be "
    "removed. Sync the library, then try again."
)


@dataclass(frozen=True)
class InstallBoundsConfig:
    """Frozen wiring bundle handed to ``InstallBounds.__init__``."""

    retrodeck_folders: RetroDeckFolders
    records_refusal: TenderFolderRecordsRefusalFn
    uow_factory: UnitOfWorkFactory


class InstallBounds:
    """Answers ``InstallBoundReader`` for every install: RetroDECK's folder, the library's, or an emulator drive's.

    A game installed into its emulator from a package (ADR-0051) is bounded by
    the drive's game folder, which no RetroDECK answer decides.
    """

    def __init__(self, *, config: InstallBoundsConfig) -> None:
        self._retrodeck_folders = config.retrodeck_folders
        self._records_refusal = config.records_refusal
        self._uow_factory = config.uow_factory

    def refusal(self, install: RomInstall) -> Refused | None:
        return None if install.folder is None else self._records_refusal(install.folder)

    def bounds(self, installs: Sequence[RomInstall]) -> RemovalBounds[Refused | DomainRefused]:
        packaged = [install for install in installs if install.package_boot_file is not None]
        placed = [install for install in installs if install.package_boot_file is None]
        retrodeck = [install for install in placed if install.folder is None]
        folders = self._retrodeck_folders.rom_folders(install.system for install in retrodeck) if retrodeck else {}
        answer: dict[int, str | Refused | DomainRefused] = {
            install.rom_id: folder_of(folders, install.system) for install in retrodeck
        }
        answer.update((install.rom_id, _drive_bound(install)) for install in packaged)
        library = [(install.rom_id, install.folder) for install in placed if install.folder is not None]
        if not library:
            whole = folders if isinstance(folders, FolderRefused) and not packaged else None
            return RemovalBounds(by_rom_id=answer, whole=whole)
        with self._uow_factory() as uow:
            platform_folders = {
                rom_id: rom.platform_fs_slug if (rom := uow.roms.get(rom_id)) is not None else None
                for rom_id, _ in library
            }
        refusals: dict[str, Refused | None] = {}
        for rom_id, folder in library:
            if folder not in refusals:
                refusals[folder] = self._records_refusal(folder)
            refusal = refusals[folder]
            answer[rom_id] = refusal if refusal is not None else _library_bound(folder, platform_folders[rom_id])
        return RemovalBounds(by_rom_id=answer, whole=None)


def _drive_bound(install: RomInstall) -> str | Refused:
    bound = drive_game_folder(install.rom_dir or "")
    if bound is None:
        return Refused(
            "path_traversal", f"The installed title lies in no emulator drive's game folder: {install.rom_dir}"
        )
    return bound


def _library_bound(folder: str, platform_folder: str | None) -> str | Refused:
    if platform_folder is None:
        return PlatformFolderUnknown(_PLATFORM_FOLDER_UNKNOWN_MESSAGE)
    try:
        return safe_join(safe_join(folder, LIBRARY_FOLDER), platform_folder)
    except ValueError as exc:
        return Refused("path_traversal", f"The game's platform folder in RomM is no folder inside the library: {exc}")
