"""Unit tests for safe object storage key sanitization and local artifact storage."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.storage import ArtifactStorage, StorageError, sanitize_storage_key


class TestStorage(unittest.TestCase):
    def test_sanitize_storage_key_blocks_traversal(self) -> None:
        self.assertEqual(sanitize_storage_key("/vehicles/123/body.stl"), "vehicles/123/body.stl")
        with self.assertRaises(StorageError):
            sanitize_storage_key("../etc/passwd")
        with self.assertRaises(StorageError):
            sanitize_storage_key("vehicles/../../secret.txt")
        with self.assertRaises(StorageError):
            sanitize_storage_key("vehicles/bad;command.stl")

    def test_local_put_get_delete_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = ArtifactStorage()
            storage.backend = "local"
            storage.local_root = Path(tmpdir).resolve()

            key = storage.put_bytes("vehicles/test/model.stl", b"solid test\nendsolid test\n")
            self.assertTrue(storage.exists(key))
            self.assertEqual(storage.get_bytes(key), b"solid test\nendsolid test\n")
            storage.delete(key)
            self.assertFalse(storage.exists(key))


if __name__ == "__main__":
    unittest.main()
