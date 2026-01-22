"""File watcher for automatic reindexing."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from lgrep.config import Config
from lgrep.core.indexer import Indexer
from lgrep.processing.file_reader import FileReader
from lgrep.processing.filters import FileFilter


class IndexEventHandler(FileSystemEventHandler):
    """Handles file system events and triggers reindexing."""

    def __init__(
        self,
        indexer: Indexer,
        project_path: Path,
        file_filter: FileFilter,
        file_reader: FileReader,
        on_index: Callable[[str, str], None] | None = None,
        debounce_seconds: float = 1.0,
    ):
        """Initialize the event handler.

        Args:
            indexer: Indexer instance for reindexing.
            project_path: Root path of the project.
            file_filter: Filter for determining which files to index.
            file_reader: File reader for checking file support.
            on_index: Callback when a file is indexed (file_path, action).
            debounce_seconds: Minimum time between reindexing the same file.
        """
        self.indexer = indexer
        self.project_path = project_path
        self.file_filter = file_filter
        self.file_reader = file_reader
        self.on_index = on_index
        self.debounce_seconds = debounce_seconds
        self._last_indexed: dict[str, float] = {}

    def _should_process(self, path: Path) -> bool:
        """Check if a file should be processed."""
        if not path.is_file():
            return False
        if not self.file_filter.should_include(path):
            return False
        if not self.file_reader.is_supported(path):
            return False
        return True

    def _debounce(self, path: str) -> bool:
        """Check if enough time has passed since last index."""
        now = time.time()
        last = self._last_indexed.get(path, 0)
        if now - last < self.debounce_seconds:
            return False
        self._last_indexed[path] = now
        return True

    def on_created(self, event: FileSystemEvent) -> None:
        """Handle file creation."""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self._should_process(path) and self._debounce(str(path)):
            self.indexer.reindex_file(path, self.project_path)
            if self.on_index:
                self.on_index(str(path), "created")

    def on_modified(self, event: FileSystemEvent) -> None:
        """Handle file modification."""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self._should_process(path) and self._debounce(str(path)):
            self.indexer.reindex_file(path, self.project_path)
            if self.on_index:
                self.on_index(str(path), "modified")

    def on_deleted(self, event: FileSystemEvent) -> None:
        """Handle file deletion."""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self.file_filter.should_include(path):
            self.indexer.remove_file(path, self.project_path)
            if self.on_index:
                self.on_index(str(path), "deleted")

    def on_moved(self, event: FileSystemEvent) -> None:
        """Handle file move/rename."""
        if event.is_directory:
            return

        src_path = Path(event.src_path)
        dest_path = Path(event.dest_path)

        if self.file_filter.should_include(src_path):
            self.indexer.remove_file(src_path, self.project_path)
            if self.on_index:
                self.on_index(str(src_path), "deleted")

        if self._should_process(dest_path) and self._debounce(str(dest_path)):
            self.indexer.reindex_file(dest_path, self.project_path)
            if self.on_index:
                self.on_index(str(dest_path), "created")


class FileWatcher:
    """Watches a directory for changes and triggers reindexing."""

    def __init__(
        self,
        indexer: Indexer,
        project_path: Path,
        config: Config,
        on_index: Callable[[str, str], None] | None = None,
    ):
        """Initialize the file watcher.

        Args:
            indexer: Indexer instance for reindexing.
            project_path: Root path of the project.
            config: Configuration object.
            on_index: Callback when a file is indexed (file_path, action).
        """
        self.indexer = indexer
        self.project_path = project_path.resolve()
        self.config = config
        self.on_index = on_index

        self.file_filter = FileFilter(
            root_path=self.project_path,
            include_patterns=config.index.include,
            exclude_patterns=config.index.exclude,
        )
        self.file_reader = FileReader()

        self._observer: Observer | None = None
        self._running = False

    def start(self) -> None:
        """Start watching for file changes."""
        if self._running:
            return

        event_handler = IndexEventHandler(
            indexer=self.indexer,
            project_path=self.project_path,
            file_filter=self.file_filter,
            file_reader=self.file_reader,
            on_index=self.on_index,
        )

        self._observer = Observer()
        self._observer.schedule(
            event_handler,
            str(self.project_path),
            recursive=True,
        )
        self._observer.start()
        self._running = True

    def stop(self) -> None:
        """Stop watching for file changes."""
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            self._observer = None
        self._running = False

    @property
    def is_running(self) -> bool:
        """Check if the watcher is running."""
        return self._running

    def run_forever(self) -> None:
        """Run the watcher until interrupted."""
        self.start()
        try:
            while self._running:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()


def create_watcher(
    project_path: Path,
    config: Config | None = None,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    on_index: Callable[[str, str], None] | None = None,
) -> FileWatcher:
    """Factory function to create a file watcher.

    Args:
        project_path: Path to the project.
        config: Optional configuration.
        provider: Optional embedding provider override.
        model: Optional model override.
        api_key: Optional API key for API providers.
        on_index: Callback when a file is indexed.

    Returns:
        Configured FileWatcher instance.
    """
    from lgrep.core.indexer import create_indexer

    if config is None:
        config = Config.load()

    indexer = create_indexer(
        project_path=project_path,
        config=config,
        provider=provider,
        model=model,
        api_key=api_key,
    )

    return FileWatcher(
        indexer=indexer,
        project_path=project_path,
        config=config,
        on_index=on_index,
    )
