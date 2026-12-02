"""Real NotificationService queue construction; Apprise network never invoked."""
import queue
import unittest

from changedetectionio.notification_service import NotificationService


class Watch(dict):
    open_link_override = None

    @property
    def label(self):
        return self.get('title', 'Test watch')

    def extra_notification_token_values(self):
        return {}


class Store:
    def __init__(self, muted=False):
        self.watch = Watch({
            'uuid': 'watch-test', 'url': 'https://example.com/',
            'notification_urls': ['tgram://fake-token/fake-chat'],
            'notification_muted': muted,
        })
        self.data = {'watching': {'watch-test': self.watch},
                     'settings': {'application': {'notification_urls': [],
                                                  'notification_format': 'htmlcolor',
                                                  'active_base_url': 'https://watch.example/'}}}

    def get_all_tags_for_watch(self, uuid):
        return {}


class DeliveryTests(unittest.TestCase):
    def test_verification_uses_telegram_html_and_quick_verify_link(self):
        q = queue.Queue()
        service = NotificationService(Store(), q)
        self.assertTrue(service.send_verification_state_notification('watch-test', 'Cloudflare verification'))
        message = q.get_nowait()
        self.assertEqual(message['notification_format'], 'telegram_html')
        self.assertEqual(message['watch_uuid'], 'watch-test')
        self.assertIn('验证类型：Cloudflare', message['notification_body'])
        self.assertIn('{{base_url}}verify/{{watch_uuid}}', message['notification_body'])
        self.assertNotIn('\\n', message['notification_body'])
        self.assertFalse(q.qsize())

    def test_muted_does_not_enqueue(self):
        q = queue.Queue()
        self.assertFalse(NotificationService(Store(muted=True), q).send_verification_state_notification(
            'watch-test', 'Google verification'))
        self.assertTrue(q.empty())

    def test_recovery_title(self):
        q = queue.Queue()
        self.assertTrue(NotificationService(Store(), q).send_verification_state_notification(
            'watch-test', 'Google verification', recovered=True))
        self.assertIn('人机验证已解除', q.get_nowait()['notification_title'])

    def test_test_notification_uses_only_telegram_and_has_no_health_event(self):
        store = Store()
        store.watch['notification_urls'] = [
            'tgram://fake-token/-100123:38/', 'mailto://example@example.com']
        q = queue.Queue()
        service = NotificationService(store, q)
        self.assertTrue(service.send_verification_state_notification(
            'watch-test', 'Google verification', test=True))
        message = q.get_nowait()
        self.assertEqual(message['notification_urls'], ['tgram://fake-token/-100123:38/'])
        self.assertEqual(message['notification_format'], 'telegram_html')
        self.assertTrue(message['test_notification'])
        self.assertNotIn('verification_event_type', message)
        self.assertIn('测试消息', message['notification_body'])
        self.assertIn('<a href="{{base_url}}verify/{{watch_uuid}}">打开人工验证</a>',
                      message['notification_body'])

    def test_final_notification_rendering_keeps_quick_verify_anchor(self):
        from changedetectionio.notification.handler import process_notification
        store = Store()
        q = queue.Queue()
        NotificationService(store, q).send_verification_state_notification(
            'watch-test', 'Google verification', test=True)
        message = q.get_nowait()
        # null:// captures the fully rendered Apprise payload without sending it.
        message['notification_urls'] = ['null://telegram-format-contract']
        sent = process_notification(message, store)
        self.assertEqual(len(sent), 1)
        self.assertIn('format=html', sent[0]['url'])
        self.assertIn('<a href="https://watch.example/verify/watch-test">打开人工验证</a>',
                      sent[0]['body'])
