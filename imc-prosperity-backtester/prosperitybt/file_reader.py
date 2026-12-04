from abc import abstractmethod
from contextlib import contextmanager
from importlib import resources
from pathlib import Path
from typing import ContextManager, Optional


@contextmanager
def wrap_in_context_manager(value):
    yield value


class FileReader:
    @abstractmethod
    def file(self, path_parts: list[str]) -> ContextManager[Optional[Path]]:
        """Given a path to a file, yields a single Path object to the file or None if the file does not exist."""
        raise NotImplementedError()


class FileSystemReader(FileReader):
    def __init__(self, root: Path) -> None:
        self._root = root

    def file(self, path_parts: list[str]) -> ContextManager[Optional[Path]]:
        nested_file = self._root
        for part in path_parts:
            nested_file = nested_file / part

        if nested_file.is_file():
            return wrap_in_context_manager(nested_file)

        flat_file = self._root / path_parts[-1]
        if flat_file.is_file():
            return wrap_in_context_manager(flat_file)

        return wrap_in_context_manager(None)


class PackageResourcesReader(FileReader):
    def file(self, path_parts: list[str]) -> ContextManager[Optional[Path]]:
        try:
            container = resources.files(f"prosperitybt.resources.{'.'.join(path_parts[:-1])}")
            file = container / path_parts[-1]
            if not file.is_file():
                return wrap_in_context_manager(None)

            return resources.as_file(file)
        except Exception:
            return wrap_in_context_manager(None)
