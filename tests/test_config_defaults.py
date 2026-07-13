import unittest

from ai_assistant.core.config_models import UIConfig


class UIConfigDefaultsTest(unittest.TestCase):
    def test_mobile_preview_is_opt_in_and_local_only(self):
        config = UIConfig()

        self.assertFalse(config.mobile_view_enabled)
        self.assertEqual(config.mobile_view_host, "127.0.0.1")
        self.assertEqual(config.mobile_view_port, 8765)
        self.assertEqual(config.mobile_view_token, "")


if __name__ == "__main__":
    unittest.main()
