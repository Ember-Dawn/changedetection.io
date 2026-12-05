"""Persistence and lifecycle checks for Watch soft deletion."""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

from changedetectionio.store import ChangeDetectionStore
from changedetectionio.queue_handlers import RecheckPriorityQueue
from changedetectionio.queuedWatchMetaData import PrioritizedItem


class WatchRecycleBinTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = ChangeDetectionStore(
            datastore_path=self.temp.name,
            include_default_watches=False,
            version_tag='test',
        )
        self.uuid = self.store.add_watch('https://example.com', extras={})
        self.watch = self.store.data['watching'][self.uuid]
        self.watch['purchase_alert_state'] = {'price_anchor': 12.5, 'stock': 'in_stock'}
        self.watch.commit()
        self.watch.save_history_blob('first snapshot', 100, 'snapshot-100')
        self.watch.save_history_blob('second snapshot', 200, 'snapshot-200')
        self.processor_state = Path(self.watch.data_dir) / 'restock_diff.json'
        self.processor_state.write_text('{"restock_diff":{"price_mode":"below"}}', encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def test_soft_delete_excludes_watch_and_survives_restart_then_restores_all_files(self):
        active_dir = Path(self.watch.data_dir)
        trashed_dir = Path(self.temp.name) / '.trash' / self.uuid

        self.store.soft_delete(self.uuid)
        self.assertNotIn(self.uuid, self.store.data['watching'])
        self.assertFalse(active_dir.exists())
        self.assertTrue((trashed_dir / 'watch.json').is_file())
        self.assertTrue((trashed_dir / 'history.txt').is_file())
        self.assertTrue((trashed_dir / 'restock_diff.json').is_file())

        restarted = ChangeDetectionStore(
            datastore_path=self.temp.name,
            include_default_watches=False,
            version_tag='test',
        )
        self.assertNotIn(self.uuid, restarted.data['watching'])
        trashed = restarted.list_trashed_watches()
        self.assertEqual([self.uuid], [watch['uuid'] for watch in trashed])
        self.assertEqual(2, trashed[0].history_n)
        self.assertEqual('in_stock', trashed[0]['purchase_alert_state']['stock'])

        restored = restarted.restore_watch(self.uuid)
        self.assertIn(self.uuid, restarted.data['watching'])
        self.assertEqual(self.uuid, restored['uuid'])
        self.assertEqual(2, restored.history_n)
        self.assertEqual(12.5, restored['purchase_alert_state']['price_anchor'])
        self.assertEqual('second snapshot', restored.get_history_snapshot('200'))
        self.assertTrue((Path(restored.data_dir) / 'restock_diff.json').is_file())
        self.assertFalse(trashed_dir.exists())

    def test_active_uuid_collision_leaves_trash_recoverable(self):
        self.store.soft_delete(self.uuid)
        active_collision = self.store.rehydrate_entity(self.uuid, {'url': 'https://other.example'})
        self.store.data['watching'][self.uuid] = active_collision
        with self.assertRaises(FileExistsError):
            self.store.restore_watch(self.uuid)
        self.assertTrue((Path(self.temp.name) / '.trash' / self.uuid / 'watch.json').is_file())

    def test_failed_move_keeps_watch_active(self):
        import changedetectionio.store as store_module
        source = Path(self.watch.data_dir)
        original_replace = os.replace

        def fail_move(src, dst):
            if str(src) == str(source):
                raise OSError('simulated rename failure')
            return original_replace(src, dst)

        store_module.os.replace = fail_move
        try:
            with self.assertRaises(OSError):
                self.store.soft_delete(self.uuid)
        finally:
            store_module.os.replace = original_replace
        self.assertIn(self.uuid, self.store.data['watching'])
        self.assertTrue(source.is_dir())

    def test_failed_restore_keeps_trashed_data_recoverable(self):
        self.store.soft_delete(self.uuid)
        trash_dir = Path(self.temp.name) / '.trash' / self.uuid
        import changedetectionio.store as store_module
        original_replace = os.replace

        def fail_restore(src, dst):
            if str(src) == str(trash_dir):
                raise OSError('simulated restore failure')
            return original_replace(src, dst)

        store_module.os.replace = fail_restore
        try:
            with self.assertRaises(OSError):
                self.store.restore_watch(self.uuid)
        finally:
            store_module.os.replace = original_replace
        self.assertNotIn(self.uuid, self.store.data['watching'])
        self.assertTrue((trash_dir / 'watch.json').is_file())

    def test_purge_one_and_empty_bin(self):
        second_uuid = self.store.add_watch('https://second.example', extras={})
        self.store.soft_delete(self.uuid)
        self.store.soft_delete(second_uuid)
        self.store.purge_trashed_watch(self.uuid)
        self.assertEqual([second_uuid], [watch['uuid'] for watch in self.store.list_trashed_watches()])
        self.assertEqual(1, self.store.empty_trash())
        self.assertEqual([], self.store.list_trashed_watches())
        self.assertFalse((Path(self.temp.name) / '.trash' / second_uuid).exists())

    def test_lifecycle_lock_waits_for_active_check_owner(self):
        lock = self.store.watch_lifecycle_lock(self.uuid)
        lock.acquire()
        completed = threading.Event()

        def delete_watch():
            self.store.soft_delete(self.uuid)
            completed.set()

        thread = threading.Thread(target=delete_watch)
        thread.start()
        time.sleep(0.05)
        self.assertFalse(completed.is_set())
        lock.release()
        thread.join(timeout=2)
        self.assertTrue(completed.is_set())

    def test_permanent_delete_all_remains_available_for_cleanup(self):
        self.store.soft_delete(self.uuid)
        self.store.restore_watch(self.uuid)
        self.store.delete('all')
        self.assertEqual({}, self.store.data['watching'])
        self.assertFalse((Path(self.temp.name) / self.uuid).exists())


class RecheckQueueRemovalTests(unittest.TestCase):
    def test_remove_uuid_keeps_remaining_item_and_wakeup_in_sync(self):
        q = RecheckPriorityQueue()
        q.put(PrioritizedItem(priority=1, item={'uuid': 'remove-me'}))
        q.put(PrioritizedItem(priority=5, item={'uuid': 'keep-me'}))
        self.assertEqual(1, q.remove_uuid('remove-me'))
        self.assertEqual(['keep-me'], q.get_queued_uuids())
        self.assertEqual('keep-me', q.get(block=False).item['uuid'])
        self.assertTrue(q.empty())


if __name__ == '__main__':
    unittest.main()
