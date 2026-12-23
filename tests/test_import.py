import unittest


class ImportTest(unittest.TestCase):
    def test_program_imports(self):
        import TwitchChannelPointsMiner  # noqa: F401
