"""The image studio's services, where the answer is pure: what a `.env`
file's text holds."""

from nevrland.backend.app.studio.services import parse_env


class TestParseEnv:
    def test_a_key_and_its_value(self) -> None:
        assert parse_env("A=1\n B = two words \nC=x=y\n") == {
            "A": "1",
            "B": "two words",
            "C": "x=y",
        }

    def test_export_is_passed_over(self) -> None:
        assert parse_env("export A=1\n") == {"A": "1"}

    def test_comments_and_blank_lines(self) -> None:
        text = "# A=1\n\n  # B=2\nC=3 # three\nD=a#b\nE= # none\n"
        assert parse_env(text) == {"C": "3", "D": "a#b", "E": ""}

    def test_matching_quotes_are_removed(self) -> None:
        text = 'A="1 # one"\nB=\'two\'\nC="3" # three\nD=""\n'
        assert parse_env(text) == {"A": "1 # one", "B": "two", "C": "3", "D": ""}

    def test_unmatched_quotes_stay(self) -> None:
        assert parse_env("A=\"1'\nB='\nC=it's\n") == {"A": "\"1'", "B": "'", "C": "it's"}

    def test_a_line_that_is_no_assignment_is_passed_over(self) -> None:
        assert parse_env("A\n=1\nB=2\r\n") == {"B": "2"}
