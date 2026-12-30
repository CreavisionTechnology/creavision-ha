"""The forbidden values are put together here, so this file passes the check itself."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import check_public  # noqa: E402

PRIVATE_IP = ".".join(["192", "168", "1", "20"])
MAC = ":".join(["a4", "cf", "12", "0b", "7e", "91"])
MAIL = "someone" + "@" + "mail.test"


class Problems(unittest.TestCase):
    def test_found(self):
        for text, what in [
            (f"host: {PRIVATE_IP}", "network address"),
            (f"http://{PRIVATE_IP}:8123/", "network address"),
            (".".join(["10", "0", "0", "7"]), "network address"),
            (".".join(["84", "17", "5", "9"]), "network address"),
            (f"mac {MAC}", "hardware address"),
            (MAC.upper().replace(":", "-"), "hardware address"),
            (f"write to {MAIL}", "e-mail address"),
            ("plug-kitchen" + ".local", "name of a machine on a private network"),
            (f"{PRIVATE_IP}_old", "network address"),
            (f"ip_{PRIVATE_IP}", "network address"),
            (f"{PRIVATE_IP}.log", "network address"),
            (":".join(["fd12", "3456", "789a", "", "1"]), "network address"),
            (":".join(["fe80", "", "a6cf", "12ff", "fe0b", "7e91"]) + "%eth0", "network address"),
            ("[" + ":".join(["2a02", "2f0", "1", "", "7"]) + "]:8123", "network address"),
            ("plug-" + MAC.replace(":", ""), "hardware address"),
            (".".join(["a4cf", "120b", "7e91"]), "hardware address"),
            ("nas" + ".home", "name of a machine on a private network"),
            ("nas" + ".home.arpa", "name of a machine on a private network"),
            ("db" + ".internal", "name of a machine on a private network"),
            ("https://wiki" + ".int.example.com/x", "name of a machine on a private network"),
            ("int" + ".example.com", "name of a machine on a private network"),
            ("https://claude.ai" + "/code/session_x", "link to a private project"),
            ("https://claude.ai" + "/share/x", "link to a private project"),
            ("https://github.com/CreavisionTechnology" + "/another", "link to a private repository"),
            ("git@github.com:CreavisionTechnology" + "/another.git", "link to a private repository"),
        ]:
            with self.subTest(what=what, text=text):
                self.assertEqual(check_public.problems(text), [what])

    def test_allowed(self):
        for text in [
            "192.0.2.10 and 203.0.113.4",
            "00:00:5E:00:53:01",
            "me@example.com",
            "http://homeassistant.local:8123",
            "version 2026.12.1",
            "12:30:00",
            "127.0.0.1",
            "255.255.255.0",
            "2001:db8::1",
            "::1 and [::2] and a::before",
            "version 1.2.3.4.5 and v1.2.3.4",
            "00005e005301",
            "202612301447",
            "123e4567-e89b-12d3-a456-426614174000",
            "3d3c42e5aac5ba805825da76410c181273ba90b1",
            "Path.home() and int.from_bytes(data)",
            "${{ matrix.home-assistant }}",
            "https://github.com/CreavisionTechnology/creavision-ha.git",
        ]:
            with self.subTest(text=text):
                self.assertEqual(check_public.problems(text), [])


class Repository(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@example.com", *args],
            cwd=self.dir.name,
            check=True,
            capture_output=True,
        )

    def commit(self, content, message="A change"):
        pathlib.Path(self.dir.name, "a.yaml").write_text(content)
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)

    def run_check(self, *tips):
        return subprocess.run(
            [sys.executable, str(TOOLS / "check_public.py"), *tips], cwd=self.dir.name, text=True, capture_output=True
        )

    def test_clean(self):
        self.commit("host: 192.0.2.10\n")
        self.assertEqual(self.run_check().returncode, 0)

    def test_deleted_value_is_still_in_the_history(self):
        self.commit(f"host: {PRIVATE_IP}\n")
        self.commit("host: 192.0.2.10\n")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("a.yaml: network address", result.stdout)
        self.assertNotIn(PRIVATE_IP, result.stdout)

    def test_a_branch_that_is_not_checked_out(self):
        self.commit("host: 192.0.2.10\n")
        self.git("checkout", "-q", "-b", "other")
        self.commit(f"host: {PRIVATE_IP}\n")
        self.git("checkout", "-q", "-")
        self.assertEqual(self.run_check().returncode, 0)
        self.assertEqual(self.run_check("other").returncode, 1)

    def test_commit_message(self):
        self.commit("a: 1\n", f"Fix the plug at {PRIVATE_IP}")
        self.assertEqual(self.run_check().returncode, 1)

    def test_author_address(self):
        self.commit("a: 1\n")
        for committer, code in (("t@example.com", 1), ("noreply@github.com", 0)):
            with self.subTest(committer=committer):
                subprocess.run(
                    [
                        "git",
                        "-c",
                        "user.name=Test",
                        "-c",
                        f"user.email={committer}",
                        "commit",
                        "-q",
                        "--amend",
                        f"--author=Someone <{MAIL}>",
                        "-m",
                        "A change",
                    ],
                    cwd=self.dir.name,
                    check=True,
                    capture_output=True,
                )
                self.assertEqual(self.run_check().returncode, code)


if __name__ == "__main__":
    unittest.main()
