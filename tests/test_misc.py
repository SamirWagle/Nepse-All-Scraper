import run_github_actions as rga


def test_safe_dir_replaces_slash():
    assert rga.safe_dir("GBILD86/87") == "GBILD86-87"


def test_safe_dir_leaves_normal_symbols_untouched():
    assert rga.safe_dir("ADBL") == "ADBL"


def test_parse_num_handles_commas():
    assert rga._parse_num("1,234,567.89") == 1234567.89


def test_parse_num_handles_blank_string():
    assert rga._parse_num("") == 0.0


def test_parse_num_returns_none_on_garbage():
    assert rga._parse_num("not-a-number") is None
