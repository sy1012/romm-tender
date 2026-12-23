from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from domain._aggregate import cosmic_aggregate

if TYPE_CHECKING:
    from collections.abc import Mapping

    from domain.package_install import InstalledTitle
    from domain.retrodeck_folders import FolderRefused

LIBRARY_FOLDER = "roms"


@dataclass(frozen=True, slots=True)
class InstalledExtraContent:
    """One file of a game's extra content on this device.

    RomM's id for it, where it lies inside the game's folder, and RomM's size of it.
    """

    file_id: int
    rel_path: str
    size_bytes: int


class InstallOrigin(StrEnum):
    """Where an install's file came from (GLOSSARY.md → Origin: downloaded / recognised)."""

    DOWNLOADED = "downloaded"
    RECOGNISED = "recognised"


@cosmic_aggregate
class RomInstall:
    """Where an installed ROM lives on disk and which file launches it.

    ``extra_content`` is each update or DLC file in the game's folder, by its
    place inside ``rom_dir``. A game installed into its emulator from a package
    (ADR-0051) records the installed title: ``package_boot_file`` is its boot
    file as the emulator spells it, and its being set is what says so.
    """

    rom_id: int
    file_path: str
    rom_dir: str | None
    platform_slug: str
    system: str
    installed_at: str
    origin: InstallOrigin
    fetched_size_bytes: int | None = None
    extra_content: tuple[InstalledExtraContent, ...] = ()
    package_boot_file: str | None = None
    folder: str | None = None

    @classmethod
    def mark_installed(
        cls,
        *,
        rom_id: int,
        file_path: str,
        rom_dir: str | None,
        platform_slug: str,
        system: str,
        installed_at: str,
        origin: InstallOrigin,
        fetched_size_bytes: int | None = None,
        folder: str | None = None,
    ) -> RomInstall:
        """A ``rom_id`` or ``fetched_size_bytes`` of zero or less, or an empty ``folder``, raises ``ValueError``."""
        if rom_id <= 0:
            raise ValueError("rom_id must be positive")
        if fetched_size_bytes is not None and fetched_size_bytes <= 0:
            raise ValueError("fetched_size_bytes must be positive")
        if folder == "":
            raise ValueError("folder must be None or a path")
        return cls(
            rom_id=rom_id,
            file_path=file_path,
            rom_dir=rom_dir,
            platform_slug=platform_slug,
            system=system,
            installed_at=installed_at,
            origin=origin,
            fetched_size_bytes=fetched_size_bytes,
            folder=folder,
        )

    def relocate(self, new_rom_dir: str | None, new_file_path: str) -> None:
        self.rom_dir = new_rom_dir
        self.file_path = new_file_path

    def install_from_package(self, title: InstalledTitle) -> None:
        """Record the game as the title a package install of its download left in the emulator's drive.

        The download goes once this is recorded, and its extra content with it:
        the same install took every package of it into the emulator.
        """
        self.rom_dir = title.folder
        self.file_path = title.boot_file
        self.package_boot_file = title.boot_file_in_emulator
        self.extra_content = ()

    def add_extra_content(self, file_id: int, rel_path: str, size_bytes: int) -> None:
        """Record a file of the game's extra content downloaded to *rel_path* inside the game's folder.

        A game with no folder of its own keeps none, and a *rel_path* that is
        empty names no place: both raise ``ValueError``. A file already recorded
        under *file_id* is recorded again at its new place.
        """
        if self.rom_dir is None:
            raise ValueError("a game kept as one file keeps no extra content")
        if self.package_boot_file is not None:
            raise ValueError("a game installed from a package keeps its extra content in the emulator")
        if not rel_path:
            raise ValueError("extra content needs a place inside the game's folder")
        kept = tuple(entry for entry in self.extra_content if entry.file_id != file_id)
        self.extra_content = (*kept, InstalledExtraContent(file_id, rel_path, max(int(size_bytes), 0)))

    def remove_extra_content(self, file_id: int) -> None:
        """Forget the file of extra content recorded under *file_id*; one not recorded changes nothing."""
        self.extra_content = tuple(entry for entry in self.extra_content if entry.file_id != file_id)

    @property
    def extra_content_bytes(self) -> int:
        """RomM's size of the extra content recorded on this device."""
        return sum(entry.size_bytes for entry in self.extra_content)


@dataclass(frozen=True, slots=True)
class RemovalBounds[R: Exception]:
    """The folder a removal of each install stays inside, by ``rom_id``, or the refusal that stands in for it.

    ``whole`` is RetroDECK's refusal where it answered for every system at
    once and every install asked about lies in its folder, else ``None``.
    """

    by_rom_id: Mapping[int, str | R]
    whole: FolderRefused | None
