import unittest

from src.core.pigeon import validate


class Validate(unittest.TestCase):
    def test_full(self) -> None:
        body = {"id_name": "homie-backup", "display_name": "Homie", "content": {"content": "hi"}, "avatar_url": "http://homie:8000/icon.png"}
        self.assertEqual(validate(body), ("homie-backup", "Homie", {"content": "hi"}, "http://homie:8000/icon.png"))

    def test_minimal(self) -> None:
        n = validate({"id_name": "a", "display_name": "A", "content": {"embeds": []}})
        self.assertIsNone(n.avatar_url)

    def test_invalid(self) -> None:
        ok = {"id_name": "a", "display_name": "A", "content": {"content": "hi"}}
        for body in [
            [],
            {**ok, "id_name": "Homie Backup"},
            {**ok, "id_name": "-a"},
            {**ok, "id_name": "a" * 101},
            {**ok, "display_name": ""},
            {**ok, "display_name": "x" * 81},
            {**ok, "content": "hi"},
            {**ok, "content": {}},
            {**ok, "avatar_url": "file:///etc/passwd"},
        ]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                validate(body)


if __name__ == "__main__":
    unittest.main()
