import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import health_monitor as hm


class MetricTests(unittest.TestCase):
    def test_cpu_guest_ticks_not_counted_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "stat"
            file.write_text("cpu 100 20 30 300 10 5 6 7 100 200\ncpu0 1 2 3 4\n")
            self.assertEqual(hm.read_cpu(file), (478, 310))

    def test_cpu_usage(self):
        self.assertEqual(hm.cpu_usage((100, 60), (200, 85)), 75.0)

    def test_invalid_cpu_counters(self):
        with self.assertRaises(ValueError):
            hm.cpu_usage((200, 100), (100, 90))

    def test_memory_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "meminfo"
            file.write_text("MemTotal: 1000 kB\nMemFree: 100 kB\nMemAvailable: 250 kB\n")
            self.assertEqual(hm.memory_usage(file), 75.0)

    @patch("health_monitor.shutil.disk_usage", return_value=(1000, 900, 100))
    def test_disk_usage(self, mock_usage):
        self.assertEqual(hm.disk_usage("/var"), 90.0)
        mock_usage.assert_called_once_with("/var")

    def test_threshold_boundary(self):
        self.assertEqual(hm.check_threshold("CPU", lambda: 80, 80).status, "WARNING")
        self.assertEqual(hm.check_threshold("CPU", lambda: 79.9, 80).status, "OK")

    def test_missing_metric(self):
        self.assertEqual(hm.check_threshold("CPU", lambda: hm.read_cpu("/missing"), 80).status, "UNKNOWN")


class HttpTests(unittest.TestCase):
    @patch("health_monitor.urlopen")
    def test_successful_http(self, request):
        request.return_value.__enter__.return_value.status = 200
        result = hm.http_check("https://example.com", 2)
        self.assertEqual((result.value, result.status), (200, "OK"))

    @patch("health_monitor.urlopen", side_effect=hm.URLError("fixture"))
    def test_unreachable_http(self, request):
        self.assertEqual(hm.http_check("http://localhost", 1).status, "CRITICAL")


class CliTests(unittest.TestCase):
    def test_json_and_exit_status(self):
        checks = [hm.Check("CPU", "WARNING", 85.0, "%", "fixture")]
        with patch("health_monitor.run_checks", return_value=checks):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = hm.main(["--json"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue())["status"], "WARNING")

    def test_critical_takes_priority(self):
        checks = [
            hm.Check("CPU", "WARNING", 90, "%", "fixture"),
            hm.Check("HTTP", "CRITICAL", 500, "status", "fixture"),
        ]
        self.assertEqual(hm.overall_status(checks), "CRITICAL")

    def test_reject_invalid_threshold(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                hm.build_parser().parse_args(["--cpu", "101"])


if __name__ == "__main__":
    unittest.main()
