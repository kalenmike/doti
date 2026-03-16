"""Core engine for Doti dotfile management."""

from doti.utils.data import ConfigNode, ChangeType, ConfigTree, NodeOrigin
from doti.core.settings import SettingsManager
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set
import shutil


class Doti:
    """
    Core engine for managing dotfile symlinks between source and target directories.

    This class handles scanning, creating backups, symlinking, and restoring
    configuration files between a dotfiles repository and the home directory.

    Attributes:
        cfg: Settings manager instance.
        tree: ConfigTree representing the configuration file tree.
        allowed_dirs: Set of directory names allowed for recursive scanning.
    """

    def __init__(self, settings: SettingsManager) -> None:
        """
        Initialize the Doti engine.

        Args:
            settings: Settings manager instance.
        """
        self.cfg = settings

        self.tree = ConfigTree(self.cfg.source, self.cfg.target)
        self.allowed_dirs: Set[str] = set()
        self.generate_tree()

    def exists(self, target: Path) -> bool:
        """
        Check if a target path exists (file, directory, or symlink).

        Args:
            target: Path to check.

        Returns:
            True if target exists, False otherwise.
        """
        return target.exists() or target.is_symlink()

    def create_backup(self, target: Path) -> None:
        """
        Create a backup of an existing file or directory.

        Args:
            target: Path to the file/directory to back up.
        """
        if self.exists(target):
            backup = self.get_backup_path(target)
            target.rename(backup)

    def restore_backup(self, target: Path) -> None:
        """
        Restore a file from its backup.

        Args:
            target: Path to restore the backup to.
        """
        backup = self.get_backup_path(target)
        if backup.exists():
            backup.rename(target)

    def has_backup(self, target: Path) -> bool:
        """
        Check if a backup exists for a target path.

        Args:
            target: Path to check for backup.

        Returns:
            True if backup exists, False otherwise.
        """
        backup = self.get_backup_path(target)
        return backup.exists()

    def is_linked_to_src(self, node: ConfigNode) -> bool:
        """Check if target is a symlink pointing to source.

        Args:
            node: The ConfigNode to check.

        Returns:
            True if target is a symlink to source.

        Raises:
            ValueError: If source and target are the same path or missing.
        """

        if node.src_rel_path == node.dst_rel_path:
            raise ValueError("Source and Target cannot be the same!\n")

        if node.src_rel_path is None or node.dst_rel_path is None:
            raise ValueError("There is nothing to compare!\n")

        src_path = self.cfg.source / node.src_rel_path
        dst_path = self.cfg.target / node.dst_rel_path

        return dst_path.is_symlink() and dst_path.resolve() == src_path.resolve()

    def create_symlink(self, source: Path, target: Path) -> None:
        """
        Create a symlink from target to source, backing up target first if it exists.

        Args:
            source: Source path (in dotfiles repository).
            target: Target path (in home directory).
        """
        target.parent.mkdir(parents=True, exist_ok=True)

        self.create_backup(target)
        target.symlink_to(source)

    def remove_symlink(self, target: Path) -> None:
        """
        Remove a symlink and restore from backup if available.

        Args:
            target: Path to the symlink to remove.
        """
        target.unlink()
        self.restore_backup(target)

    def get_backup_path(self, p: Path) -> Path:
        """
        Generate the backup path for a given file or directory.

        Inserts the backup suffix before the extension or at the end of the name.

        Args:
            p: Original path.

        Returns:
            Path for the backup file.
        """
        if p.is_dir():
            return p.with_name(f"{p.name}{self.cfg.backup_suffix}")

        parts = p.name.split(".")
        if len(parts) <= 2:
            return p.with_name(f"{p.name}{self.cfg.backup_suffix}")

        return p.with_name(f"{p.stem}{self.cfg.backup_suffix}{p.suffix}")

    def move_config_to_source(self) -> None:
        """Move a configuration from target to source and create symlink."""
        pass

    def find_new_configs(self) -> None:
        """Find configurations in home that are not in source."""
        pass

    def get_label(
        self, item: str, exists: bool = False, has_backup: bool = False
    ) -> str:
        """
        Generate a display label for a configuration item.

        Args:
            item: Name of the item.
            exists: Whether the item is currently linked.
            has_backup: Whether a backup exists.

        Returns:
            Formatted label string.
        """
        state = f" {self.cfg.link_icon}" if exists else ""
        backup_str = f" {self.cfg.backup_icon}" if has_backup else ""
        return f"{item}{state}{backup_str}"

    def generate_tree(self) -> None:
        """
        Generate the configuration tree by scanning source and target directories.

        Exits if source or target directories do not exist.
        """
        if not self.cfg.source.exists():
            print("Your source is not configured. Pass a config file to continue.")
            import sys

            sys.exit()
        elif not self.cfg.target.exists():
            print("Your home does not exist. Check your config file.")
            import sys

            sys.exit()

        self.scan_source()
        self.scan_target()

        self.reconcile_tree()

    def source_inclusive(self) -> ConfigTree:
        """Get the source-only configuration tree (files only in source)."""
        return self.tree.source_inclusive()

    def target_only(self) -> ConfigTree:
        """Get the target-only configuration tree (files only in target)."""
        return self.tree.target_only()

    def normalize_name(self, item: Path, origin: NodeOrigin) -> str:
        """Normalize the name of an item based on its origin.

        Args:
            item: The path item to normalize.
            origin: The origin (SOURCE or TARGET) of the item.

        Returns:
            The normalized name, with dot prefix for source files.
        """
        if origin != ConfigTree.SOURCE:
            return item.name

        prefix = self.get_dot_prefix(item.name)
        return f"{prefix}{item.name}"

    def scan_directory(
        self,
        root: Path,
        origin: NodeOrigin,
        filter_func: Optional[Callable[[Path], bool]] = None,
    ) -> None:
        """Scan a directory and build the configuration tree.

        Args:
            root: The root directory to scan.
            origin: The origin (SOURCE or TARGET) for the scanned items.
            filter_func: Optional filter function to include/exclude items.
        """
        for item in root.iterdir():
            if filter_func and not filter_func(item):
                continue

            name = self.normalize_name(item, origin)
            node = self.tree.upsert_node(name, item, origin)

            if node.is_dir and (
                origin == ConfigTree.SOURCE or name in self.allowed_dirs
            ):
                if origin == ConfigTree.SOURCE:
                    self.allowed_dirs.add(node.name)
                for sub_item in item.iterdir():
                    child_name = f"{name}/{sub_item.name}"
                    self.tree.upsert_node(child_name, sub_item, origin)

    def scan_source(self) -> None:
        """
        Scan the source directory and populate the configuration tree.

        Only scans root level and one level of subdirectories.
        """
        self.scan_directory(self.cfg.source, ConfigTree.SOURCE)

    def scan_target(self) -> None:
        """
        Scan the target (home) directory and update the configuration tree.

        Only scans root level and one level of subdirectories if in allowed_dirs.
        """
        self.scan_directory(self.cfg.target, ConfigTree.TARGET, self.is_managed_target)

    def is_managed_target(self, item: Path) -> bool:
        """Check if a target item is managed by Doti.

        Args:
            item: The path item to check.

        Returns:
            True if the item starts with a dot or is in allowed_dirs.
        """
        return item.name.startswith(".") or item.name in self.allowed_dirs

    def reconcile_tree(self) -> None:
        """Reconcile the configuration tree by checking symlink status.

        Updates the is_symlink attribute for each shared node based on
        whether the target is actually linked to the source.
        """
        for node in self.tree.shared().values():
            is_linked = self.is_linked_to_src(node)

            node.is_symlink = is_linked
            if not is_linked:
                continue

            if not node.dst_rel_path:
                raise ValueError("[Critical Error] Destination path does not exist.")

            node.has_backup = self.has_backup(node.dst_rel_path)

    def flatten_tree(self, nodes: Dict[str, ConfigNode]) -> List[ConfigNode]:
        """
        Recursively flatten a ConfigNode tree into a list.

        Args:
            nodes: Dictionary of ConfigNodes to flatten.

        Returns:
            Flat list of all ConfigNodes.
        """
        flat_list: List[ConfigNode] = []
        for node in nodes.values():
            flat_list.append(node)
        return flat_list

    def calculate_plan(
        self,
        all_available_nodes: Dict[str, ConfigNode],
        selected_nodes: List[ConfigNode],
    ) -> List[ConfigNode]:
        """
        Calculate the changes needed based on selected nodes.

        Compares current state (symlinks) with desired state (selections)
        to determine what actions to take.

        Args:
            all_available_nodes: All nodes available in source.
            selected_nodes: Nodes selected by user.

        Returns:
            List of nodes with change type set.
        """
        selected_paths = {node.src_rel_path for node in selected_nodes}

        available_nodes = self.flatten_tree(all_available_nodes)

        plan: List[ConfigNode] = []

        for node in available_nodes:
            is_currently_active = node.is_symlink
            is_now_selected = node.src_rel_path in selected_paths

            if is_now_selected != is_currently_active:
                node.change = ChangeType.ADD if is_now_selected else ChangeType.REMOVE
                plan.append(node)

        return plan

    def process_plan(self, nodes: List[ConfigNode]) -> None:
        """
        Execute the planned changes (add/remove symlinks).

        Args:
            nodes: List of nodes with change type set to apply.
        """
        for node in nodes:
            prefix = self.get_dot_prefix(node.src_rel_path)
            src = self.cfg.source / node.src_rel_path
            dst = self.cfg.target / Path(f"{prefix}{node.src_rel_path}")

            if node.change == ChangeType.ADD:
                if node.in_target:
                    self.create_backup(dst)
                self.create_symlink(src, dst)
            elif node.change == ChangeType.REMOVE:
                self.remove_symlink(dst)
                # TODO: Add source backup restore
                # if node.has_backup:
                #     self.restore_backup(dst)

    def calculate_migrate_plan(
        self,
        all_available_nodes: Dict[str, ConfigNode],
        selected_nodes: List[ConfigNode],
    ) -> List[ConfigNode]:
        """Calculate the migration plan based on selected nodes.

        Determines which nodes should be added to the target by comparing
        available nodes against the user's selected nodes.

        Args:
            all_available_nodes: Dictionary of all available configuration nodes.
            selected_nodes: List of nodes selected by the user.

        Returns:
            List of ConfigNodes that should be added to the target.
        """
        selected_paths = {node.dst_rel_path for node in selected_nodes}

        available_nodes = self.flatten_tree(all_available_nodes)

        plan: List[ConfigNode] = []

        for node in available_nodes:
            is_now_selected = node.dst_rel_path in selected_paths

            if is_now_selected:
                node.change = ChangeType.ADD
                plan.append(node)

        return plan

    def process_migrate_plan(self, nodes: List[ConfigNode]) -> None:
        """Process the migration plan by moving files and creating symlinks.

        For each node in the plan:
        - ADD: Move the source file to destination and create a symlink
        - REMOVE: Remove the symlink

        Args:
            nodes: List of ConfigNodes representing the migration plan.

        Raises:
            ValueError: If a node does not have a path set.
        """
        for node in nodes:
            if not node.dst_rel_path:
                raise ValueError("[Critical Error] Node does not have a path.")
            dst_rel = node.src_rel_path or str(node.dst_rel_path).lstrip(".")
            src = self.cfg.target / node.dst_rel_path
            dst = self.cfg.source / dst_rel

            if node.change == ChangeType.ADD:
                if node.in_source:
                    self.create_backup(dst)
                shutil.move(src, dst)
                self.create_symlink(dst, src)
            elif node.change == ChangeType.REMOVE:
                self.remove_symlink(src)
                shutil.move(dst, src)
                if node.has_backup:
                    self.restore_backup(dst)

    def get_dot_prefix(self, name: str | Path) -> str:
        """
        Determine if a dot prefix should be added to a filename.

        Args:
            name: The filename or Path.

        Returns:
            "." if dot should be added, "" otherwise.
        """
        s = name.as_posix() if isinstance(name, Path) else name
        return "." if self.cfg.add_dot and not s.startswith(".") else ""
