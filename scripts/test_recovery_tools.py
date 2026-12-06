"""Host-only tests for recovery source isolation and destructive-operation guards."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_recovery as recovery
import recovery_drill as drill


class RecoveryTests(unittest.TestCase):
    def test_backup_rejects_external_and_wrong_service(self):
        for args in [("db", "operiledger", "drill_" + "a" * 32),
                     ("test-db", "test_runner", "restore_" + "a" * 32),
                     ("prod", "admin", "production")]:
            with self.subTest(args=args), patch.object(recovery, "connect_processes") as pipeline:
                with self.assertRaises(ValueError):
                    recovery.backup_archive(*args, Path("unused"), Path("unused"))
                pipeline.assert_not_called()

    def test_backup_uses_only_requested_database_and_encryption(self):
        with tempfile.TemporaryDirectory() as folder:
            key = Path(folder) / "key"
            key.write_bytes(b"k" * 32)
            archive = Path(folder) / "archive"
            name = "drill_" + "a" * 32
            with patch.object(recovery, "connect_processes") as pipeline:
                recovery.backup_archive("test-db", "test_runner", name, key, archive)
                dump, cipher = pipeline.call_args.args
                self.assertEqual(dump[-1], name)
                self.assertIn("pg_dump", dump)
                self.assertIn("encrypt", cipher)
                self.assertTrue(archive.is_file())

    def test_restore_preserves_atomicity(self):
        with tempfile.TemporaryDirectory() as folder:
            key = Path(folder) / "key"
            key.write_bytes(b"k" * 32)
            archive = Path(folder) / "archive"
            archive.write_bytes(b"placeholder")
            with patch.object(recovery.subprocess, "run") as run, patch.object(recovery, "connect_processes") as pipeline:
                name = recovery.restore_archive(key, archive)
                self.assertRegex(name, r"^restore_[a-f0-9]{32}$")
                self.assertIn(name, run.call_args.args[0])
                decrypt, restore = pipeline.call_args.args
                self.assertIn("decrypt", decrypt)
                self.assertIn("--single-transaction", restore)
                self.assertIn("--exit-on-error", restore)
                self.assertEqual(restore[-1], name)

    def test_cleanup_rejects_shared_and_business_databases(self):
        with patch.object(drill.subprocess, "run") as run:
            for name in ("operiledger_local", "operiledger_test", "test_operiledger", "postgres", "restore_bad"):
                with self.assertRaises(ValueError):
                    drill.drop_drill_database(name)
            run.assert_not_called()

    def test_drill_creates_fresh_source_verifies_then_cleans(self):
        dest = "restore_" + "b" * 32
        with patch.object(drill.subprocess, "run") as run, patch.object(drill, "signature", return_value=b"same") as signature, patch.object(drill, "backup_archive") as backup, patch.object(drill, "restore_archive", return_value=dest), patch.object(drill, "drop_drill_database") as drop:
            drill.main()
            source = backup.call_args.args[2]
            self.assertRegex(source, r"^drill_[a-f0-9]{32}$")
            self.assertEqual(backup.call_args.args[:2], ("test-db", "test_runner"))
            self.assertEqual([call.args[0] for call in signature.call_args_list], [source, dest])
            self.assertEqual([call.args[0] for call in drop.call_args_list], [dest, source])
            db_envs = [call.kwargs["env"]["OL_DRILL_DB"] for call in run.call_args_list if "env" in call.kwargs]
            self.assertEqual(db_envs, [source, source, dest])

    def test_different_totals_fail_and_preserve_targets(self):
        with patch.object(drill.subprocess, "run"), patch.object(drill, "signature", side_effect=[b"before", b"after"]), patch.object(drill, "backup_archive"), patch.object(drill, "restore_archive", return_value="restore_" + "c" * 32), patch.object(drill, "drop_drill_database") as drop:
            with self.assertRaisesRegex(RuntimeError, "control totals differ"):
                drill.main()
            drop.assert_not_called()
