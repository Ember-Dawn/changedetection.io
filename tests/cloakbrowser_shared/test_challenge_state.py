"""Regression for localized Google Scholar and Cloudflare challenge detection."""
import unittest
from changedetection_cloak_shared.page_readiness import challenge_kind

class ChallengeStateTests(unittest.TestCase):
    def test_scholar_chinese_verification(self):
        self.assertEqual(challenge_kind('请进行人机身份验证', url='https://scholar.google.com.hk/citations?user=abc'), 'Google verification')

    def test_normal_scholar(self):
        self.assertIsNone(challenge_kind('作者的最新论文', url='https://scholar.google.com.hk/citations?user=abc'))

    def test_large_verification_document(self):
        self.assertEqual(challenge_kind('Cloudflare Performing security verification' + 'x'*30000),
                         'Cloudflare verification')

    def test_microcenter_verification(self):
        self.assertEqual(challenge_kind('Cloudflare Performing security verification'),
                         'Cloudflare verification')

    def test_walmart_press_and_hold(self):
        message = ("Robot or human? Activate and hold the button to confirm "
                   "that you're human. Thank You! PRESS & HOLD")
        self.assertEqual(challenge_kind(
            message, url='https://www.walmart.com/ip/NVIDIA-GeForce-RTX-5090/15176552726'
        ), 'Walmart verification')

    def test_walmart_dry_run_html(self):
        markup = ('<html><body><h1>Robot or human?</h1>'
                  '<p>Activate and hold the button to confirm that you&#39;re human.</p>'
                  '<button>PRESS &amp; HOLD</button></body></html>')
        self.assertEqual(challenge_kind(
            markup, url='https://www.walmart.com/blocked?url=/ip/item'
        ), 'Walmart verification')

    def test_walmart_normal_product_not_challenge(self):
        self.assertIsNone(challenge_kind(
            'NVIDIA RTX 5090 $7,499.99 Pickup Not available Delivery Arrives Wed',
            url='https://www.walmart.com/ip/NVIDIA-GeForce-RTX-5090/15176552726'
        ))

    def test_walmart_incomplete_prompt_not_challenge(self):
        self.assertIsNone(challenge_kind(
            'Robot or human? This product is a fun game for humans.',
            url='https://www.walmart.com/ip/game/1234'
        ))

    def test_walmart_phrase_other_site_not_challenge(self):
        self.assertIsNone(challenge_kind(
            'Robot or human? PRESS & HOLD', url='https://example.com/ip/item'
        ))
