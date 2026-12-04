from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from prosperity4mcbt.__main__ import (
    ROOT,
    default_data_root,
    default_strategy_path,
    resolve_config_path,
    resolve_output_dir,
)


class Prosperity4McbtCliResolutionTests(unittest.TestCase):
    def test_default_round1_strategy_path_uses_repo_snapshot(self) -> None:
        self.assertEqual(default_strategy_path(1), (ROOT / "strategies" / "round1_two_products.py").resolve())

    def test_default_round1_data_root_uses_repo_round1_data(self) -> None:
        self.assertEqual(default_data_root(1), (ROOT / "data" / "local_round1").resolve())

    def test_resolve_round1_config_path_falls_back_to_repo_root(self) -> None:
        expected = (ROOT / "configs" / "prosperity4.round1.json").resolve()
        original_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as temp_dir:
            os.chdir(temp_dir)
            try:
                resolved = resolve_config_path("configs/prosperity4.round1.json", 1)
            finally:
                os.chdir(original_cwd)
        self.assertEqual(resolved, expected)

    def test_resolve_round3_default_config_path_uses_repo_root(self) -> None:
        expected = (ROOT / "configs" / "prosperity4.round3.json").resolve()
        self.assertEqual(resolve_config_path(None, 3), expected)

    def test_resolve_output_dir_defaults_include_round_suffix(self) -> None:
        output_dir = resolve_output_dir(None, 3)
        self.assertIsNotNone(output_dir)
        assert output_dir is not None
        self.assertTrue(output_dir.name.endswith("_prosperity4mcbt_round3"))


if __name__ == "__main__":
    unittest.main()
