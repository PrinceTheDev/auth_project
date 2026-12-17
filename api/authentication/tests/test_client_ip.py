from django.test import RequestFactory, SimpleTestCase, override_settings

from includes.helpers import get_client_ip


class ClientIPTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    @override_settings(TRUSTED_PROXY_COUNT=0)
    def test_ignores_forwarded_header_without_trusted_proxies(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.2",
            HTTP_X_FORWARDED_FOR="1.2.3.4",
        )

        self.assertEqual(get_client_ip(request), "10.0.0.2")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_selects_client_from_one_trusted_proxy(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.2",
            HTTP_X_FORWARDED_FOR="1.2.3.4",
        )

        self.assertEqual(get_client_ip(request), "1.2.3.4")

    @override_settings(TRUSTED_PROXY_COUNT=2)
    def test_selects_nth_address_from_right_and_ignores_spoofed_left_entry(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.2",
            HTTP_X_FORWARDED_FOR="9.9.9.9, 1.2.3.4, 10.0.0.1",
        )

        self.assertEqual(get_client_ip(request), "1.2.3.4")

    @override_settings(TRUSTED_PROXY_COUNT=2)
    def test_falls_back_to_remote_ip_when_header_has_too_few_entries(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.2",
            HTTP_X_FORWARDED_FOR="1.2.3.4",
        )

        self.assertEqual(get_client_ip(request), "10.0.0.2")

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_falls_back_to_remote_ip_when_selected_header_value_is_invalid(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.2",
            HTTP_X_FORWARDED_FOR="not-an-ip",
        )

        self.assertEqual(get_client_ip(request), "10.0.0.2")
